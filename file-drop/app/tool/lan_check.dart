import 'dart:io';
import 'dart:typed_data';

import 'package:localsend_app/file_drop/lan/identity.dart';
import 'package:localsend_app/file_drop/lan/node.dart';
import 'package:localsend_app/file_drop/lan/text_transfer.dart';
import 'package:localsend_app/file_drop/lan/transfers.dart';
import 'package:localsend_app/file_drop/lan/transport.dart';
import 'package:logging/logging.dart';

void check(bool ok, String message) {
  if (!ok) throw StateError(message);
}

Future<void> waitFor(bool Function() ready, String what) async {
  final clock = Stopwatch()..start();
  while (!ready()) {
    if (clock.elapsed.inSeconds > 20) {
      throw StateError('Timeout waiting for $what');
    }
    await Future<void>.delayed(const Duration(milliseconds: 100));
  }
}

Future<void> main() async {
  Logger.root.onRecord.listen((r) {
    if (r.level >= Level.WARNING) stderr.writeln('${r.message} ${r.error}');
  });
  final root = await Directory.systemTemp.createTemp('file-drop-integration-');
  final active = <LanNode>[];
  final udp = await RawDatagramSocket.bind(InternetAddress.loopbackIPv4, 0);
  final discoveryPort = udp.port;
  udp.close();
  Future<LanNode> start(String id, String alias) async {
    final store = IdentityStore(Directory('${root.path}/$id/identity'))..load();
    final n = LanNode(store, Directory('${root.path}/$id/Downloads'), alias,
        changed: () {});
    await n.start(tcpPort: 0, discoveryPort: discoveryPort);
    active.add(n);
    return n;
  }

  Future<void> stop(LanNode node) async {
    active.remove(node);
    await node.close();
  }

  Future<void> pair(LanNode a, LanNode b) async {
    await waitFor(() => a.nearby[b.fingerprint]?.port == b.port, 'multicast');
    await a.offer(a.nearby[b.fingerprint]!);
    final code = a.pairing?.comparison(a.fingerprint);
    check(code != null && code == b.pairing?.comparison(b.fingerprint),
        'comparison code');
    b.approve();
    await b.refresh();
    check(b.store.agreement == null && a.store.agreement == null,
        'one approval insufficient');
    a.approve();
    await waitFor(() => a.online && b.online, 'mutual approval');
  }

  try {
    final a = await start('a', 'Framework');
    var b = await start('b', 'Test Mac');
    await pair(a, b);
    final handoff = '🌌' * (maxTextCharacters - 10) + '  line\n二\t ';
    await a.sendText(handoff);
    check(b.receivedText?.text == handoff, 'full Unicode handoff at limit');
    const reply = '  reply\n\nα 🪐\t ';
    await b.sendText(reply);
    check(a.receivedText?.text == reply, 'text in reverse');
    final first = a.receivedText;
    await b.sendText(reply);
    check(a.receivedText != first, 'repeat receipt');
    final receiver = a.nearby[b.fingerprint]!;
    Future<void> rejectText(String? grant, String body, int status) async {
      final client = PinnedClient(receiver, grant);
      try {
        await client.call('/file-drop/v1/text', {'text': body});
        throw StateError('Unexpected text acceptance');
      } on PeerResponse catch (error) {
        check(error.status == status, 'expected rejection');
      } finally {
        client.close();
      }
    }

    await rejectText(null, 'unpaired', 403);
    await rejectText(a.store.agreement!.grant, '${handoff}x', 400);
    await rejectText(a.store.agreement!.grant, '  \n', 400);
    check(b.receivedText?.text == handoff, 'rejected text preserved receipt');
    stdout.writeln(
        'Passed exact long text, reverse and repeated receipts, pairing and size checks');
    final source = File('${root.path}/example.txt')
      ..writeAsStringSync('forward');
    final item = OutgoingFile(source, 'example.txt', source.lengthSync());
    await a.send([item], (_) {});
    check(b.receipt!.readAsStringSync() == 'forward', 'forward transfer');
    final original = b.receipt!;
    source.writeAsStringSync('reverse');
    await b.send(
        [OutgoingFile(source, 'example.txt', source.lengthSync())], (_) {});
    check(a.receipt!.readAsStringSync() == 'reverse', 'reverse transfer');
    await a.send(
        [OutgoingFile(source, 'example.txt', source.lengthSync())], (_) {});
    check(
        b.receipt!.path != original.path &&
            original.readAsStringSync() == 'forward',
        'collision');
    stdout.writeln(
        'Passed discovery, mutual approval, transfers in both directions and filename collision');
    final identity = b.fingerprint;
    await stop(b);
    await waitFor(() => !a.online, 'offline');
    final other = await start('another', 'Test Mac');
    await waitFor(
        () => a.nearby.containsKey(other.fingerprint), 'same-name peer');
    check(!a.online && a.store.agreement?.favorite.fingerprint == identity,
        'peer identity');
    b = await start('b', 'Test Mac');
    await waitFor(() => a.online && b.online, 'restart at different endpoint');
    final retry = OutgoingFile(source, 'retry.txt', source.lengthSync());
    source.writeAsStringSync('x');
    var failed = false;
    try {
      await a.send([retry], (_) {});
    } catch (_) {
      failed = true;
    }
    check(
        failed && !File('${b.incoming.downloads.path}/retry.txt').existsSync(),
        'interrupted send');
    source.writeAsStringSync('reverse');
    await a.send([retry], (_) {});
    check(b.receipt!.readAsStringSync() == 'reverse', 'retry');
    final largeSource = File('${root.path}/large.bin')
      ..writeAsBytesSync(Uint8List(8 * 1024 * 1024));
    final interrupted =
        OutgoingFile(largeSource, 'large.bin', largeSource.lengthSync());
    Future<void>? disconnected;
    failed = false;
    try {
      await a.send([interrupted], (progress) {
        if (progress > 0 && progress < 1) disconnected ??= stop(b);
      });
    } catch (_) {
      failed = true;
    }
    await disconnected;
    check(disconnected != null && failed && !interrupted.delivered,
        'receiver stopped mid-stream');
    b = await start('b', 'Test Mac');
    await waitFor(() => a.nearby[b.fingerprint]?.port == b.port && b.online,
        'receiver back');
    await a.refresh();
    await a.send([interrupted], (_) {});
    check(
        b.receipt!.lengthSync() == largeSource.lengthSync() &&
            b.receipt!.path.endsWith('/large.bin'),
        'interrupted upload retried without partial copy');
    await stop(b);
    await a.forget();
    b = await start('b', 'Test Mac');
    await waitFor(() => b.store.agreement == null, 'offline revocation');
    await pair(b, a);
    await a.sendText('before forgetting');
    final revoked = a.store.agreement!.grant;
    final oldPeer = PinnedClient(a.nearby[b.fingerprint]!, revoked);
    await b.forget();
    try {
      await oldPeer.call('/file-drop/v1/text', {'text': 'after forgetting'});
      throw StateError('Forgotten peer could send text');
    } on PeerResponse catch (error) {
      check(error.status == 403, 'forgotten text rejected');
    } finally {
      oldPeer.close();
    }
    check(a.receivedText == null && b.receivedText == null, 'receipts cleared');
    check(a.store.agreement == null && b.store.agreement == null,
        'online revocation');
    stdout.writeln(
        'Passed offline detection, duplicate name, restart, interruption/retry, revocation and fresh reverse pairing');
  } finally {
    for (final n in active) {
      await n.close();
    }
    await root.delete(recursive: true);
  }
}
