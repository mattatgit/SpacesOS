import 'dart:async';
import 'dart:convert';
import 'dart:io';

import 'package:common/api_route_builder.dart';
import 'package:common/constants.dart';
import 'package:common/model/device.dart';
import 'package:common/model/dto/file_dto.dart';
import 'package:common/model/dto/info_register_dto.dart';
import 'package:common/model/dto/multicast_dto.dart';
import 'package:common/model/dto/prepare_upload_request_dto.dart';
import 'package:dart_mappable/dart_mappable.dart';
import 'package:localsend_app/file_drop/lan/discovery.dart';
import 'package:localsend_app/file_drop/lan/identity.dart';
import 'package:localsend_app/file_drop/lan/text_transfer.dart';
import 'package:localsend_app/file_drop/lan/transfers.dart';
import 'package:localsend_app/file_drop/lan/transport.dart';
import 'package:localsend_app/model/persistence/favorite_device.dart';

const _prefix = '/file-drop/v1';
final _sharePattern = RegExp(r'^[A-Za-z0-9_-]{43}=$');

class Pairing {
  Pairing(this.device, this.offer, this.answer, {required this.initiator});
  final Device device;
  final String offer;
  String? answer;
  final bool initiator;
  bool approved = false;
  bool otherApproved = false;
  final expires = DateTime.now().add(const Duration(minutes: 2));

  String grant(String localId) {
    final ids = [localId, device.fingerprint]..sort();
    return digest(
        jsonEncode(['File Drop agreement 1', ...ids, offer, answer!]));
  }

  String? comparison(String localId) {
    if (answer == null) return null;
    final hash = digest('Compare File Drop ${grant(localId)}');
    return List.generate(4, (i) => hash.substring(i * 4, i * 4 + 4)).join(' ');
  }
}

/// All network and trust state belongs to this object, independent of window visibility.
class LanNode {
  LanNode(this.store, Directory downloads, this.name, {required this.changed})
      : incoming = IncomingFiles(downloads);
  final IdentityStore store;
  final IncomingFiles incoming;
  final String name;
  final void Function() changed;
  String get fingerprint => store.identity.certificateHash;
  final nearby = <String, Device>{};
  final _seen = <String, DateTime>{};
  late HttpServer _server;
  late Discovery _discovery;
  late InfoRegisterDto info;
  Timer? _timer;
  bool _ticking = false;
  bool _closed = false;
  bool online = false;
  bool choosing = false;
  Pairing? pairing;
  File? receipt;
  ReceivedText? receivedText;
  String? message;
  PinnedClient? _sending;
  int get port => _server.port;

  Future<void> start(
      {int tcpPort = fileDropPort, int discoveryPort = fileDropPort}) async {
    MapperContainer.globals.use(const FileDtoMapper());
    final identity = store.identity;
    final context = SecurityContext()
      ..usePrivateKeyBytes(identity.privateKey.codeUnits)
      ..useCertificateChainBytes(identity.certificate.codeUnits);
    _server =
        await HttpServer.bindSecure(InternetAddress.anyIPv4, tcpPort, context);
    _server.idleTimeout = const Duration(seconds: 35);
    _server.listen(_handle, onError: (Object _) {});
    info = InfoRegisterDto(
        alias: name,
        version: protocolVersion,
        deviceModel: fileDropModel,
        deviceType: DeviceType.desktop,
        fingerprint: fingerprint,
        port: port,
        protocol: ProtocolType.https,
        download: false);
    _discovery = Discovery(
        MulticastDto(
            alias: name,
            version: protocolVersion,
            deviceModel: fileDropModel,
            deviceType: DeviceType.desktop,
            fingerprint: fingerprint,
            port: port,
            protocol: ProtocolType.https,
            download: false,
            announcement: true,
            announce: true),
        _discovered,
        discoveryPort);
    _timer =
        Timer.periodic(const Duration(seconds: 3), (_) => unawaited(refresh()));
    unawaited(refresh());
  }

  void _discovered(Device device) {
    final prev = nearby[device.fingerprint];
    if (nearby.length >= 128 && prev == null) return;
    nearby[device.fingerprint] = device;
    _seen[device.fingerprint] = DateTime.now();
    if (prev?.ip != device.ip ||
        prev?.port != device.port ||
        prev?.alias != device.alias) {
      changed();
    }
  }

  Future<void> refresh() async {
    if (_closed || _ticking) return;
    _ticking = true;
    try {
      final now = DateTime.now();
      nearby.removeWhere((id, _) => now.difference(_seen[id]!).inSeconds > 15);
      _seen.removeWhere((id, _) => !nearby.containsKey(id));
      try {
        await _discovery.tick();
      } on SocketException {/* Retry on the next tick. */}
      final p = pairing;
      if (p != null && now.isAfter(p.expires)) {
        cancelPairing();
        message = 'Pairing expired';
      } else if (p != null && !p.initiator && p.approved) {
        await _accept(p);
      }
      final saved = store.agreement;
      if (saved != null && !_closed) await _probe(saved);
    } finally {
      _ticking = false;
      if (!_closed) changed();
    }
  }

  Device _destination(Agreement a) =>
      nearby[a.favorite.fingerprint] ?? a.device;

  Future<Map<String, dynamic>> _call(Device device, String route,
      {String? grant, Map<String, dynamic>? body}) async {
    final client = PinnedClient(device, grant);
    try {
      return await client.call('$_prefix/$route', body);
    } finally {
      client.close();
    }
  }

  Future<void> _probe(Agreement saved) async {
    final target = _destination(saved);
    try {
      final result = await _call(target, 'status', grant: saved.grant);
      if (store.agreement != saved || _closed) return;
      online = result['ready'] == true;
      if (online &&
          (target.ip != saved.favorite.ip ||
              target.port != saved.favorite.port)) {
        store.save(Agreement(
            saved.favorite.copyWith(ip: target.ip, port: target.port),
            saved.grant));
      }
    } on PeerResponse catch (e) {
      if (store.agreement != saved || _closed) return;
      online = false;
      if (e.status == 410) {
        _clear();
        message = 'The other computer forgot this pairing';
      }
    } on Exception {
      if (store.agreement == saved) online = false;
    }
  }

  void choose() {
    if (store.agreement != null || pairing != null) return;
    choosing = true;
    message = null;
    changed();
    unawaited(refresh());
  }

  Future<void> offer(Device target) async {
    if (store.agreement != null || pairing != null) return;
    choosing = false;
    final p = pairing = Pairing(target, secret(), null, initiator: true);
    changed();
    try {
      final result = await _call(target, 'offer',
          body: {'info': info.toJson(), 'offer': p.offer});
      if (pairing != p) return;
      final answer = result['answer'];
      if (answer is! String || !_sharePattern.hasMatch(answer)) {
        throw const FormatException();
      }
      p.answer = answer;
    } catch (_) {
      if (pairing == p) {
        pairing = null;
        message = 'Couldn’t start pairing';
      }
    }
    changed();
  }

  void approve() {
    final p = pairing;
    if (p == null || p.answer == null || DateTime.now().isAfter(p.expires)) {
      return;
    }
    p.approved = true;
    changed();
    if (!p.initiator) unawaited(_accept(p));
  }

  Future<void> _accept(Pairing p) async {
    final grant = p.grant(fingerprint);
    try {
      final result = await _call(p.device, 'accept', grant: grant, body: {});
      if (pairing == p && p.approved && result['paired'] == true) _commit(p);
    } on PeerResponse catch (e) {
      if (pairing == p && e.status == 410) {
        cancelPairing();
        message = 'Pairing ended';
      }
    } on Exception {
      /* The approved receiver retries after transient disconnects. */
    }
    changed();
  }

  void _commit(Pairing p) {
    if (_closed ||
        pairing != p ||
        !p.approved ||
        DateTime.now().isAfter(p.expires)) {
      throw PeerResponse(410);
    }
    store.save(Agreement(
        FavoriteDevice.fromValues(
            fingerprint: p.device.fingerprint,
            ip: p.device.ip,
            port: p.device.port,
            alias: p.device.alias),
        p.grant(fingerprint)));
    pairing = null;
    choosing = false;
    message = null;
    online = true;
    changed();
  }

  void cancelPairing() {
    final p = pairing;
    pairing = null;
    choosing = false;
    changed();
    if (p != null && p.answer != null) {
      unawaited(
          _call(p.device, 'dismiss', grant: p.grant(fingerprint), body: {})
              .then<void>((_) {}, onError: (Object _) {}));
    }
  }

  void _clear() {
    store.save(null);
    _sending?.close();
    online = false;
    pairing = null;
    choosing = false;
    receipt = null;
    receivedText = null;
    incoming.reset();
    changed();
  }

  Future<void> forget() async {
    final old = store.agreement;
    if (old == null) return;
    _clear();
    try {
      await _call(_destination(old), 'forget', grant: old.grant, body: {});
    } on Exception {
      /* Offline peers learn about revocation from their next pinned probe. */
    }
  }

  Future<void> _handle(HttpRequest request) async {
    var status = 200;
    Map<String, dynamic> reply = {};
    try {
      reply = await _route(request);
    } on PeerResponse catch (error) {
      status = error.status;
    } on FormatException {
      status = 400;
    } on TypeError {
      status = 400;
    } catch (_) {
      status = 500;
    }
    try {
      request.response
        ..statusCode = status
        ..headers.contentType = ContentType.json
        ..write(jsonEncode(reply));
      await request.response.close();
    } on Exception {/* The client may already have left the network. */}
  }

  Future<Map<String, dynamic>> _route(HttpRequest request) async {
    final path = request.uri.path;
    final header = request.headers.value(HttpHeaders.authorizationHeader);
    final saved = store.agreement;
    bool authorized() =>
        !_closed &&
        saved != null &&
        saved.grant == store.agreement?.grant &&
        header == 'Bearer ${saved.grant}';
    if (request.method == 'GET' && path == '$_prefix/status') {
      if (authorized()) return {'ready': true};
      final p = pairing;
      if (p?.approved == true && header == 'Bearer ${p!.grant(fingerprint)}') {
        return {'ready': false};
      }
      throw PeerResponse(410);
    }
    if (request.method != 'POST') throw PeerResponse(405);
    if (path == '$_prefix/offer') {
      final body = await readObject(request);
      final share = body['offer'];
      final peer = InfoRegisterDto.fromJson(body['info']).toDevice(
          request.connectionInfo!.remoteAddress.address, fileDropPort, true);
      if (share is! String ||
          !_sharePattern.hasMatch(share) ||
          !peer.https ||
          peer.fingerprint == fingerprint ||
          !RegExp(r'^[A-F0-9]{64}$').hasMatch(peer.fingerprint) ||
          peer.port <= 0 ||
          peer.port > 65535 ||
          peer.alias.isEmpty ||
          peer.alias.length > 128 ||
          peer.deviceModel != fileDropModel) {
        throw PeerResponse(400);
      }
      if (store.agreement != null) throw PeerResponse(409);
      final previous = pairing;
      if (previous != null) {
        if (!previous.initiator &&
            previous.offer == share &&
            previous.device.fingerprint == peer.fingerprint) {
          return {'answer': previous.answer};
        }
        // If both screens initiate together, the lower fingerprint initiates.
        if (!previous.initiator ||
            previous.approved ||
            previous.device.fingerprint != peer.fingerprint ||
            fingerprint.compareTo(peer.fingerprint) < 0) {
          throw PeerResponse(409);
        }
      }
      final p = pairing = Pairing(peer, share, secret(), initiator: false);
      choosing = false;
      message = null;
      changed();
      return {'answer': p.answer};
    }
    if (path == '$_prefix/accept') {
      if (authorized()) {
        return {'paired': true}; // Last reply may have been lost.
      }
      final p = pairing;
      if (p != null && p.initiator && p.answer == null) {
        return {'paired': false};
      }
      if (p == null ||
          !p.initiator ||
          p.answer == null ||
          header != 'Bearer ${p.grant(fingerprint)}') {
        throw PeerResponse(410);
      }
      p.otherApproved = true;
      if (p.approved) _commit(p);
      return {'paired': p.approved};
    }
    if (path == '$_prefix/dismiss') {
      final p = pairing;
      if (p != null &&
          p.answer != null &&
          header == 'Bearer ${p.grant(fingerprint)}') {
        pairing = null;
        changed();
      }
      return {};
    }
    if (!authorized()) throw PeerResponse(403);
    if (path == '$_prefix/forget') {
      _clear();
      return {};
    }
    if (path == '$_prefix/text') {
      final text = (await readObject(request))['text'];
      if (!authorized()) throw PeerResponse(403);
      if (text is! String || !isSendableText(text)) throw PeerResponse(400);
      receivedText = ReceivedText(text);
      changed();
      return {'received': true};
    }
    if (path == ApiRoute.prepareUpload.v2) {
      final dto = PrepareUploadRequestDto.fromJson(await readObject(request));
      if (!authorized()) throw PeerResponse(403);
      return incoming.prepare(dto, saved!.favorite.fingerprint);
    }
    if (path == ApiRoute.upload.v2) {
      final file = await incoming.upload(request, authorized);
      if (authorized()) {
        receipt = file;
        changed();
      }
      return {};
    }
    throw PeerResponse(404);
  }

  Future<void> sendText(String text) async {
    final saved = store.agreement;
    if (!online || saved == null) throw StateError('Peer unavailable');
    if (!isSendableText(text)) throw const FormatException('Invalid text');
    final response = await _call(_destination(saved), 'text',
        grant: saved.grant, body: {'text': text});
    if (response['received'] != true || store.agreement?.grant != saved.grant) {
      throw StateError('Delivery unconfirmed');
    }
  }

  Future<void> send(
      List<OutgoingFile> files, void Function(double) progress) async {
    final saved = store.agreement;
    if (saved == null || !online || _sending != null) {
      throw StateError('Peer unavailable');
    }
    final target = _destination(saved);
    final client = _sending = PinnedClient(target, saved.grant);
    final total = files.fold<int>(0, (n, f) => n + f.size);
    var done = 0;
    try {
      for (final file in files) {
        if (store.agreement?.grant != saved.grant) {
          throw StateError('Pairing changed');
        }
        if (!file.delivered) {
          await sendOne(client, info, target, file, (part) {
            if (total > 0) progress((done + file.size * part) / total);
          });
        }
        done += file.size;
      }
      progress(1);
    } finally {
      client.close();
      _sending = null;
    }
  }

  Future<void> close() async {
    _closed = true;
    _timer?.cancel();
    _sending?.close();
    _discovery.close();
    await _server.close(force: true);
  }
}
