import 'dart:convert';
import 'dart:io';
import 'dart:typed_data';

import 'package:localsend_app/file_drop/lan/delivery.dart';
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
    check(
        !b.peers.containsKey(a.fingerprint) &&
            !a.peers.containsKey(b.fingerprint),
        'one approval insufficient');
    a.approve();
    await waitFor(
        () =>
            a.peers[b.fingerprint]?.online == true &&
            b.peers[a.fingerprint]?.online == true,
        'mutual approval');
  }

  try {
    var a = await start('a', 'Framework');
    var b = await start('b', 'Test Mac');
    await pair(a, b);
    // Reproduce the exact single-agreement disk format before upgrading A.
    final oldId = a.fingerprint;
    final originalGrant = a.peers[b.fingerprint]!.agreement.grant;
    await stop(a);
    final legacy = File('${a.store.directory.path}/identity.json');
    legacy.writeAsStringSync(jsonEncode({
      'identity': a.store.identity.toJson(),
      'agreement': a.store.agreements.values.single.toJson(),
    }));
    a = await start('a', 'Framework');
    check(
        a.fingerprint == oldId &&
            a.peers[b.fingerprint]!.agreement.grant == originalGrant &&
            jsonDecode(legacy.readAsStringSync())['agreements'].length == 1,
        'legacy migration');
    await waitFor(
        () =>
            a.peers[b.fingerprint]!.online &&
            b.nearby[a.fingerprint]?.port == a.port,
        'upgraded A');
    final handoff = '🌌' * (maxTextCharacters - 10) + '  line\n二\t ';
    await a.sendText(a.peers[b.fingerprint]!, handoff);
    check(b.peers[a.fingerprint]!.receivedText?.text == handoff,
        'full Unicode handoff at limit');
    const reply = '  reply\n\nα 🪐\t ';
    await b.sendText(b.peers[a.fingerprint]!, reply);
    check(
        a.peers[b.fingerprint]!.receivedText?.text == reply, 'text in reverse');
    final first = a.peers[b.fingerprint]!.receivedText;
    await b.sendText(b.peers[a.fingerprint]!, reply);
    check(a.peers[b.fingerprint]!.receivedText != first, 'repeat receipt');
    final receiver = a.peers[b.fingerprint]!.agreement.device;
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
    await rejectText(
        a.peers[b.fingerprint]!.agreement.grant, '${handoff}x', 400);
    await rejectText(a.peers[b.fingerprint]!.agreement.grant, '  \n', 400);
    check(b.peers[a.fingerprint]!.receivedText?.text == handoff,
        'rejected text preserved receipt');
    stdout.writeln(
        'Passed exact long text, reverse and repeated receipts, pairing and size checks');
    final source = File('${root.path}/example.txt')
      ..writeAsStringSync('forward');
    final item = OutgoingFile(source, 'example.txt', source.lengthSync());
    await a.send(a.peers[b.fingerprint]!, [item], (_) {});
    check(b.peers[a.fingerprint]!.receipt!.readAsStringSync() == 'forward',
        'forward transfer');
    final original = b.peers[a.fingerprint]!.receipt!;
    source.writeAsStringSync('reverse');
    await b.send(b.peers[a.fingerprint]!,
        [OutgoingFile(source, 'example.txt', source.lengthSync())], (_) {});
    check(a.peers[b.fingerprint]!.receipt!.readAsStringSync() == 'reverse',
        'reverse transfer');
    await a.send(a.peers[b.fingerprint]!,
        [OutgoingFile(source, 'example.txt', source.lengthSync())], (_) {});
    check(
        b.peers[a.fingerprint]!.receipt!.path != original.path &&
            original.readAsStringSync() == 'forward',
        'collision');
    stdout.writeln(
        'Passed discovery, mutual approval, transfers in both directions and filename collision');
    final identity = b.fingerprint;
    await stop(b);
    await waitFor(() => !a.peers[b.fingerprint]!.online, 'offline');
    final other = await start('another', 'Test Mac');
    await waitFor(
        () => a.nearby.containsKey(other.fingerprint), 'same-name peer');
    check(
        !a.peers[b.fingerprint]!.online &&
            a.peers[b.fingerprint]?.agreement.favorite.fingerprint == identity,
        'peer identity');
    b = await start('b', 'Test Mac');
    await waitFor(
        () =>
            a.peers[b.fingerprint]?.online == true &&
            b.peers[a.fingerprint]?.online == true,
        'restart at different endpoint');
    final c = other;
    await pair(a, c);
    final ab = a.peers[b.fingerprint]!;
    final ac = a.peers[c.fingerprint]!;
    check(ab.online && ac.online && b.peers.length == 1 && c.peers.length == 1,
        'independent approvals');

    // A grant issued for A–C must not authorize a request to B.
    final invalid = PinnedClient(
        ab.agreement.device, c.peers[a.fingerprint]!.agreement.grant);
    try {
      await invalid.call('/file-drop/v1/text', {'text': 'wrong peer'});
      throw StateError('B trusted C');
    } on PeerResponse catch (e) {
      check(e.status == 403, 'no transitive trust');
    } finally {
      invalid.close();
    }

    await Future.wait([
      b.sendText(b.peers[a.fingerprint]!, 'from B'),
      c.sendText(c.peers[a.fingerprint]!, 'from C')
    ]);
    check(
        ab.receivedText?.text == 'from B' && ac.receivedText?.text == 'from C',
        'separate text receipts');
    OutgoingFile example() =>
        OutgoingFile(source, 'together.txt', source.lengthSync());
    await Future.wait([
      b.send(b.peers[a.fingerprint]!, [example()], (_) {}),
      c.send(c.peers[a.fingerprint]!, [example()], (_) {})
    ]);
    check(ab.receipt!.path != ac.receipt!.path, 'separate concurrent receipts');
    await a.send(ac, [example()], (_) {});
    await a.sendText(ac, 'for C');
    check(
        c.peers[oldId]!.receipt!.readAsStringSync() == 'reverse', 'file to C');
    await stop(a);
    a = await start('a', 'Framework');
    await waitFor(
        () => a.peers.length == 2 && a.peers.values.every((p) => p.online),
        'both restored');
    stdout.writeln(
        'Passed atomic upgrade, independent trust and simultaneous deliveries');
    final retry = OutgoingFile(source, 'retry.txt', source.lengthSync());
    source.writeAsStringSync('x');
    var failed = false;
    try {
      await a.send(a.peers[b.fingerprint]!, [retry], (_) {});
    } catch (_) {
      failed = true;
    }
    check(failed && !File('${b.downloads.path}/retry.txt').existsSync(),
        'interrupted send');
    source.writeAsStringSync('reverse');
    await a.send(a.peers[b.fingerprint]!, [retry], (_) {});
    check(b.peers[a.fingerprint]!.receipt!.readAsStringSync() == 'reverse',
        'retry');
    final largeSource = File('${root.path}/large.bin')
      ..writeAsBytesSync(Uint8List(8 * 1024 * 1024));
    final interrupted =
        OutgoingFile(largeSource, 'large.bin', largeSource.lengthSync());
    final toB = a.peers[b.fingerprint]!;
    final toC = a.peers[c.fingerprint]!;
    final queueB = Delivery(a, toB);
    final queueC = Delivery(a, toC);
    var selected = queueB;
    Future<void>? disconnected;
    failed = false;
    try {
      await selected.start([interrupted]).forEach((progress) {
        if (progress > 0 && progress < 1) disconnected ??= stop(b);
      });
    } catch (_) {
      failed = true;
    }
    await disconnected;
    selected = queueC;
    check(selected.count == 0 && queueB.count == 1, 'only B can retry');
    await selected.start([example()]).drain<void>();
    await a.sendText(toC, 'C stays available');
    check(disconnected != null && failed && !interrupted.delivered,
        'receiver stopped mid-stream');
    b = await start('b', 'Test Mac');
    await waitFor(
        () =>
            a.nearby[b.fingerprint]?.port == b.port &&
            b.peers[a.fingerprint]!.online,
        'receiver back');
    await a.refresh();
    await queueB.retry().drain<void>();
    check(queueB.count == 0, 'retry cleared');
    check(
        b.peers[a.fingerprint]!.receipt!.lengthSync() ==
                largeSource.lengthSync() &&
            b.peers[a.fingerprint]!.receipt!.path.endsWith('/large.bin'),
        'interrupted upload retried without partial copy');
    check(
        !File('${c.downloads.path}/large.bin').existsSync() &&
            c.peers[oldId]!.receivedText?.text == 'C stays available',
        'no redirection');
    await a.forget(toC);
    check(!a.active(toC) && a.active(toB) && c.peers.isEmpty,
        'selective revocation');
    await a.sendText(toB, 'still trusted');
    await pair(c, a);
    check(
        !a.active(toC) &&
            a.peers[c.fingerprint]!.agreement.grant != toC.agreement.grant,
        'fresh approval');
    await c.forget(c.peers[oldId]!);
    await stop(b);
    await a.forget(
      a.peers[b.fingerprint]!,
    );
    b = await start('b', 'Test Mac');
    await waitFor(() => b.peers.isEmpty, 'offline revocation');
    await pair(b, a);
    await a.sendText(a.peers[b.fingerprint]!, 'before forgetting');
    final revoked = a.peers[b.fingerprint]!.agreement.grant;
    final oldPeer =
        PinnedClient(a.peers[b.fingerprint]!.agreement.device, revoked);
    await b.forget(
      b.peers[a.fingerprint]!,
    );
    try {
      await oldPeer.call('/file-drop/v1/text', {'text': 'after forgetting'});
      throw StateError('Forgotten peer could send text');
    } on PeerResponse catch (error) {
      check(error.status == 403, 'forgotten text rejected');
    } finally {
      oldPeer.close();
    }
    check(a.peers.isEmpty && b.peers.isEmpty, 'receipts cleared');
    check(a.peers.isEmpty && b.peers.isEmpty, 'online revocation');
    stdout.writeln(
        'Passed offline detection, duplicate name, restart, interruption/retry, revocation and fresh reverse pairing');
  } finally {
    for (final n in active) {
      await n.close();
    }
    await root.delete(recursive: true);
  }
}
