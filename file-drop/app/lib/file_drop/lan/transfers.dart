import 'dart:async';
import 'dart:ffi';
import 'dart:io';

import 'package:common/api_route_builder.dart';
import 'package:common/isolate.dart';
import 'package:common/model/device.dart';
import 'package:common/model/dto/file_dto.dart';
import 'package:common/model/dto/info_register_dto.dart';
import 'package:common/model/dto/prepare_upload_request_dto.dart';
import 'package:common/model/dto/prepare_upload_response_dto.dart';
import 'package:common/model/file_type.dart';
import 'package:ffi/ffi.dart';
import 'package:localsend_app/file_drop/lan/identity.dart';
import 'package:localsend_app/file_drop/lan/transport.dart';
import 'package:localsend_app/util/file_path_helper.dart';
import 'package:localsend_app/util/native/write_local_file.dart';
import 'package:path/path.dart' as p;

class OutgoingFile {
  OutgoingFile(this.file, this.name, this.size);
  final File file;
  final String name;
  final int size;
  final id = secret();
  bool delivered = false;
}

Future<void> sendOne(PinnedClient client, InfoRegisterDto info, Device target,
    OutgoingFile item, void Function(double) progress) async {
  final dto = FileDto(
      id: item.id,
      fileName: item.name,
      size: item.size,
      fileType: FileType.other,
      hash: null,
      preview: null,
      legacy: false,
      metadata: null);
  final response = await client.call(ApiRoute.prepareUpload.v2,
      PrepareUploadRequestDto(info: info, files: {item.id: dto}).toJson());
  if (response['delivered'] != item.id) {
    final session = PrepareUploadResponseDto.fromJson(response);
    await HttpUploadService(client).upload(
        stream: item.file.openRead(),
        contentLength: item.size,
        contentType: dto.lookupMime(),
        target: target,
        remoteSessionId: session.sessionId,
        fileId: item.id,
        token: session.files[item.id]!,
        onSendProgress: progress,
        cancelToken: CustomCancelToken());
  }
  item.delivered = true;
}

class _Ticket {
  _Ticket(this.file);
  final FileDto file;
  final session = secret();
  final token = secret();
  final issued = DateTime.now();
}

/// One authenticated peer, one file per LocalSend session. Retried files retain
/// their id so a lost final reply can be acknowledged without a second copy.
class IncomingFiles {
  IncomingFiles(this.downloads);
  final Directory downloads;
  final _tickets = <String, _Ticket>{};
  final _delivered = <String, File>{};
  final _writing = <String>{};

  Map<String, dynamic> prepare(
      PrepareUploadRequestDto batch, String fingerprint) {
    if (batch.info.fingerprint != fingerprint || batch.files.length != 1) {
      throw PeerResponse(403);
    }
    final entry = batch.files.entries.single;
    final file = entry.value;
    final name = file.fileName;
    if (file.id != entry.key ||
        file.id.length > 128 ||
        file.size < 0 ||
        name.isEmpty ||
        name == '.' ||
        name == '..' ||
        RegExp(r'[/\\\x00-\x1f\x7f]').hasMatch(name) ||
        name.length > 255) {
      throw PeerResponse(400);
    }
    if (_delivered.containsKey(file.id)) return {'delivered': file.id};
    if (_writing.contains(file.id)) throw PeerResponse(409);
    _tickets.removeWhere(
        (_, t) => DateTime.now().difference(t.issued).inMinutes > 1);
    if (_tickets.length > 100) throw PeerResponse(429);
    final ticket = _tickets[file.id] = _Ticket(file);
    return PrepareUploadResponseDto(
        sessionId: ticket.session, files: {file.id: ticket.token}).toJson();
  }

  Future<File> upload(HttpRequest request, bool Function() authorized) async {
    final params = request.uri.queryParameters;
    final id = params['fileId'];
    final ticket = _tickets[id];
    if (ticket == null ||
        params['sessionId'] != ticket.session ||
        params['token'] != ticket.token ||
        DateTime.now().difference(ticket.issued).inMinutes > 1) {
      throw PeerResponse(403);
    }
    if (request.contentLength != ticket.file.size) throw PeerResponse(400);
    _tickets.remove(id);
    _writing.add(ticket.file.id);
    Directory? staging;
    try {
      await downloads.create(recursive: true);
      staging = await downloads.createTemp('.file-drop-');
      final temp = File(p.join(staging.path, 'part'));
      var bytes = 0;
      await writeLocalFile(
          temp,
          request.timeout(const Duration(seconds: 30)).map((chunk) {
            bytes += chunk.length;
            if (!authorized() || bytes > ticket.file.size) {
              throw PeerResponse(403);
            }
            return chunk;
          }),
          onProgress: (_) {},
          modified: ticket.file.metadata?.lastModified);
      if (!authorized() || bytes != ticket.file.size) throw PeerResponse(409);
      // link(2) publishes the completed inode atomically and never replaces an existing entry.
      final saved = _publish(temp, downloads, ticket.file.fileName);
      if (_delivered.length >= 1024) _delivered.remove(_delivered.keys.first);
      _delivered[ticket.file.id] = saved;
      return saved;
    } finally {
      _writing.remove(ticket.file.id);
      if (staging != null) await staging.delete(recursive: true);
    }
  }

  void reset() {
    _tickets.clear();
    _delivered.clear();
  }
}

final _link = DynamicLibrary.process().lookupFunction<
    Int32 Function(Pointer<Utf8>, Pointer<Utf8>),
    int Function(Pointer<Utf8>, Pointer<Utf8>)>('link');

File _publish(File temp, Directory directory, String name) {
  return using((arena) {
    final source = temp.path.toNativeUtf8(allocator: arena);
    for (var count = 1; count < 10000; count++) {
      final target = File(
          p.join(directory.path, count == 1 ? name : name.withCount(count)));
      if (_link(source, target.path.toNativeUtf8(allocator: arena)) == 0) {
        return target;
      }
      if (FileSystemEntity.typeSync(target.path, followLinks: false) ==
          FileSystemEntityType.notFound) {
        throw FileSystemException(
            'Cannot publish completed download', target.path);
      }
    }
    throw FileSystemException('No free download name', name);
  });
}
