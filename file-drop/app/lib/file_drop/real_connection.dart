import 'dart:async';
import 'dart:io';

import 'package:flutter/services.dart';
import 'package:localsend_app/file_drop/connection.dart';
import 'package:localsend_app/file_drop/lan/delivery.dart';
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
  final computers = <PeerLink, Destination>{};
  @override
  Destination? peer;
  bool selecting = false;

  void select(Destination target) {
    if (computers[target.link] != target) return;
    peer = target;
    selecting = false;
    target.unread = false;
    notifyListeners();
  }

  void showDevices() {
    selecting = true;
    notifyListeners();
  }

  void _sync() {
    final service = node;
    if (service == null) return;
    computers.removeWhere((link, _) => !service.active(link));
    for (final link in service.peers.values) {
      final target =
          computers.putIfAbsent(link, () => Destination(service, link));
      target.observe();
    }
    if (peer != null && !computers.containsKey(peer!.link)) {
      peer = null;
      selecting = computers.isNotEmpty;
    }
    if (computers.isEmpty) selecting = false;
    if (peer == null && !selecting) {
      if (computers.length == 1) {
        peer = computers.values.single;
      } else {
        selecting = computers.isNotEmpty;
      }
    }
    if (!selecting && !service.choosing && service.pairing == null) {
      peer?.unread = false;
    }
    notifyListeners();
  }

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
      final service = LanNode(store, downloads, name, changed: _sync);
      await service.start();
      node = service;
      _sync();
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
  Future<void> pair() async {
    await initialize();
    node?.choose();
  }
}

class Destination implements PairedComputer {
  Destination(this.node, this.link) : delivery = Delivery(node, link);
  final LanNode node;
  final PeerLink link;
  final Delivery delivery;
  bool unread = false;
  Object? _lastText;
  File? _lastFile;

  void observe() {
    if (_lastText != receivedText || _lastFile != link.receipt) {
      if (_lastText != receivedText && receivedText != null ||
          _lastFile != link.receipt && link.receipt != null) {
        unread = true;
      }
      _lastText = receivedText;
      _lastFile = link.receipt;
    }
  }

  @override
  String get name =>
      node.peers.values.where((p) => p.name == link.name).length > 1
          ? '${link.id.substring(0, 6)} · ${link.name}'
          : link.name;
  @override
  bool get isOnline => link.online && node.active(link);
  @override
  ReceivedText? get receivedText => link.receivedText;
  @override
  Future<void> sendText(String text) => node.sendText(link, text);

  int get retryCount => delivery.count;
  Stream<double> retry() => delivery.retry();

  @override
  Stream<double> send(List<CrossFile> files) => delivery.start(
      files.map((f) => OutgoingFile(File(f.path!), f.name, f.size)).toList());
}
