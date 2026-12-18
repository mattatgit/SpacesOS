import 'dart:async';
import 'dart:io';

import 'package:flutter/services.dart';
import 'package:localsend_app/file_drop/connection.dart';
import 'package:localsend_app/file_drop/lan/identity.dart';
import 'package:localsend_app/file_drop/lan/node.dart';
import 'package:localsend_app/file_drop/lan/text_transfer.dart';
import 'package:localsend_app/file_drop/lan/transfers.dart';
import 'package:localsend_app/model/cross_file.dart';
import 'package:path_provider/path_provider.dart';

class RealConnection extends FileDropConnection {
  LanNode? node;
  String? startupError;
  Future<void>? _starting;
  List<OutgoingFile>? _batch;
  String? _batchGrant;

  Future<void> initialize() =>
      _starting ??= _start().whenComplete(() => _starting = null);

  Future<void> _start() async {
    if (node != null) return;
    try {
      final root = await getApplicationSupportDirectory();
      final store = IdentityStore(Directory('${root.path}/file-drop'))..load();
      final downloads = await getDownloadsDirectory() ??
          Directory('${Platform.environment['HOME']}/Downloads');
      var name = 'Framework';
      if (Platform.isMacOS) {
        name = Platform.localHostname.split('.').first;
        final computerName = await const MethodChannel('file-drop/desktop')
            .invokeMethod<String>('computerName');
        if (computerName != null && computerName.trim().isNotEmpty) {
          name = computerName.trim();
        }
      }
      final service = LanNode(store, downloads, name, changed: notifyListeners);
      await service.start();
      node = service;
      startupError = null;
    } on SocketException {
      startupError = 'Can’t listen on port 53318';
    } catch (error) {
      stderr.writeln('Wormhole startup: $error');
      startupError = 'Couldn’t open Wormhole';
    }
    notifyListeners();
  }

  @override
  PairedComputer? get peer {
    final favorite = node?.store.agreement?.favorite;
    return favorite == null
        ? null
        : PairedComputer(name: favorite.alias, isOnline: node!.online);
  }

  @override
  Future<void> pair() async {
    await initialize();
    node?.choose();
  }

  @override
  ReceivedText? get receivedText => node?.receivedText;

  @override
  Future<void> sendText(String text) => node!.sendText(text);

  int get retryCount =>
      _batchGrant != null && _batchGrant == node?.store.agreement?.grant
          ? _batch?.length ?? 0
          : 0;

  @override
  Stream<double> send(List<CrossFile> files) {
    _batchGrant = node?.store.agreement?.grant;
    _batch =
        files.map((f) => OutgoingFile(File(f.path!), f.name, f.size)).toList();
    return retry();
  }

  Stream<double> retry() {
    if (retryCount == 0) return Stream.error(StateError('Pairing changed'));
    final batch = _batch!;
    late StreamController<double> stream;
    stream = StreamController(onListen: () async {
      try {
        await node!.send(batch, stream.add);
        _batch = null;
      } catch (error, stack) {
        stream.addError(error, stack);
      } finally {
        await stream.close();
      }
    });
    return stream.stream;
  }
}
