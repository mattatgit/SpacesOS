import 'dart:async';
import 'dart:convert';
import 'dart:io';

import 'package:common/isolate.dart';
import 'package:common/model/device.dart';
import 'package:localsend_app/util/security_helper.dart';

class PeerResponse implements Exception {
  PeerResponse(this.status);
  final int status;
  @override
  String toString() => 'Peer returned HTTP $status';
}

Future<Map<String, dynamic>> readObject(Stream<List<int>> stream) async {
  final bytes = <int>[];
  await for (final chunk in stream.timeout(const Duration(seconds: 10))) {
    if (bytes.length + chunk.length > 1024 * 1024) {
      throw const FormatException('Request too large');
    }
    bytes.addAll(chunk);
  }
  return jsonDecode(utf8.decode(bytes)) as Map<String, dynamic>;
}

/// LocalSend's upload service uses this client for all file bytes. Validate the
/// actual TLS socket before handing it to HTTP, including system-trusted certs.
class PinnedClient implements CustomHttpClient {
  PinnedClient(this.device, [this.grant]) {
    _http.findProxy = (_) => 'DIRECT';
    _http.connectionTimeout = const Duration(seconds: 4);
    _http.connectionFactory = (uri, _, __) async {
      if (uri.scheme != 'https' ||
          uri.host != device.ip ||
          uri.port != device.port) {
        throw StateError('Unexpected destination');
      }
      bool matches(X509Certificate c) =>
          calculateHashOfCertificate(c.pem) == device.fingerprint;
      final tcp = await SecureSocket.startConnect(uri.host, uri.port,
          context: SecurityContext(withTrustedRoots: false),
          onBadCertificate: matches);
      return ConnectionTask.fromSocket(tcp.socket.then((socket) {
        if (socket.peerCertificate == null ||
            !matches(socket.peerCertificate!)) {
          socket.destroy();
          throw const HandshakeException('Paired certificate changed');
        }
        return socket;
      }), tcp.cancel);
    };
  }
  final Device device;
  final String? grant;
  final _http = HttpClient();
  void close() => _http.close(force: true);

  Future<HttpClientRequest> _open(String method, Uri uri) async {
    final request = await _http.openUrl(method, uri);
    request.followRedirects = false;
    if (grant != null) {
      request.headers.set(HttpHeaders.authorizationHeader, 'Bearer $grant');
    }
    return request;
  }

  Future<Map<String, dynamic>> call(String path,
      [Map<String, dynamic>? data]) async {
    final uri =
        Uri(scheme: 'https', host: device.ip, port: device.port, path: path);
    final request = await _open(data == null ? 'GET' : 'POST', uri);
    if (data != null) {
      request.headers.contentType = ContentType.json;
      request.add(utf8.encode(jsonEncode(data)));
    }
    final response = await request.close().timeout(const Duration(seconds: 5));
    if (response.statusCode != 200) throw PeerResponse(response.statusCode);
    return readObject(response);
  }

  @override
  Future<void> postStream(
      {required String uri,
      required Map<String, String> query,
      required Map<String, String> headers,
      required Stream<List<int>> stream,
      required void Function(double) onSendProgress,
      required CustomCancelToken cancelToken}) async {
    final request =
        await _open('POST', Uri.parse(uri).replace(queryParameters: query));
    headers.forEach(request.headers.set);
    cancelToken.setCancel(() => request.abort());
    final length = request.contentLength;
    var sent = 0;
    Timer? deadline;
    void arm() {
      deadline?.cancel();
      deadline = Timer(const Duration(seconds: 30), () => close());
    }

    arm();
    try {
      await request.addStream(stream.map((bytes) {
        sent += bytes.length;
        arm();
        if (length > 0) onSendProgress(sent / length);
        return bytes;
      }));
      final reply = await request.close();
      if (reply.statusCode != 200) throw PeerResponse(reply.statusCode);
      await readObject(reply);
    } finally {
      deadline?.cancel();
    }
  }

  @override
  Future<String> get(
          {required String uri, required Map<String, String> query}) async =>
      jsonEncode(await call(Uri.parse(uri).path));
  @override
  Future<String> post(
          {required String uri,
          Map<String, String> query = const {},
          required Map<String, dynamic> json}) async =>
      jsonEncode(await call(Uri.parse(uri).path, json));
}
