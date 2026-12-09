import 'dart:async';
import 'dart:convert';
import 'dart:io';

import 'package:common/constants.dart';
import 'package:common/model/device.dart';
import 'package:common/model/dto/multicast_dto.dart';
import 'package:common/util/multicast_sockets.dart';

const fileDropPort = 53318;
const fileDropModel = 'File Drop/1';

/// Uses LocalSend's multicast sockets and v2 announcement format. Addresses
/// are hints; only a pinned TLS probe can mark a paired computer reachable.
class Discovery {
  Discovery(this.advert, this.onDevice, this.port);
  final MulticastDto advert;
  final void Function(Device) onDevice;
  final int port;
  List<MulticastSocket> _sockets = [];
  String? _interfaces;
  bool _closed = false;
  DateTime? _lastTick;

  Future<void> tick() async {
    final now = DateTime.now();
    final addresses =
        await NetworkInterface.list(type: InternetAddressType.IPv4);
    final signature = (addresses
            .expand((n) => n.addresses.map((a) => '${n.index}/${a.address}'))
            .toList()
          ..sort())
        .join(',');
    final woke = _lastTick != null && now.difference(_lastTick!).inSeconds > 12;
    _lastTick = now;
    if (_closed) return;
    if (signature != _interfaces || woke || _sockets.isEmpty) {
      for (final item in _sockets) {
        item.socket.close();
      }
      _interfaces = signature;
      _sockets = await openMulticastSockets(
          multicastGroup: defaultMulticastGroup, port: port);
      if (_closed) {
        close();
        return;
      }
      for (final binding in _sockets) {
        binding.socket.listen((event) {
          if (event != RawSocketEvent.read) return;
          final packet = binding.socket.receive();
          if (packet == null || packet.data.length > 4096) return;
          try {
            final dto =
                MulticastDto.fromJson(jsonDecode(utf8.decode(packet.data)));
            if (dto.deviceModel == fileDropModel &&
                dto.protocol == ProtocolType.https &&
                dto.fingerprint != advert.fingerprint &&
                RegExp(r'^[a-fA-F0-9]{64}$').hasMatch(dto.fingerprint) &&
                dto.port != null &&
                dto.port! > 0 &&
                dto.port! <= 65535 &&
                dto.alias.length <= 128) {
              onDevice(dto.toDevice(packet.address.address, port, true));
            }
          } on Object {/* Ignore unrelated announcements. */}
        }, onError: (Object _) {
          _interfaces = null;
        });
      }
    }
    final data = utf8.encode(jsonEncode(advert.toJson()));
    for (final item in _sockets) {
      try {
        item.socket.send(data, InternetAddress(defaultMulticastGroup), port);
      } on SocketException {
        _interfaces = null;
      }
    }
  }

  void close() {
    _closed = true;
    for (final item in _sockets) {
      item.socket.close();
    }
    _sockets = [];
  }
}
