import 'dart:io';

import 'package:common/util/network_interfaces.dart';
import 'package:logging/logging.dart';

final _logger = Logger('Multicast');

class MulticastSocket {
  final NetworkInterface interface;
  final RawDatagramSocket socket;

  MulticastSocket(this.interface, this.socket);
}

Future<List<MulticastSocket>> openMulticastSockets({
  List<String>? whitelist,
  List<String>? blacklist,
  required String multicastGroup,
  int? port,
}) async {
  final interfaces = await getNetworkInterfaces(
    whitelist: whitelist,
    blacklist: blacklist,
  );
  final sockets = <MulticastSocket>[];
  for (final interface in interfaces) {
    if (!interface.addresses.any((a) => a.type == InternetAddressType.IPv4))
      continue;
    RawDatagramSocket? socket;
    try {
      socket = await RawDatagramSocket.bind(
        InternetAddress.anyIPv4,
        port ?? 0,
        reusePort: true,
      );
      if (Platform.isLinux || Platform.isMacOS) {
        final address = interface.addresses.firstWhere(
          (a) => a.type == InternetAddressType.IPv4,
        );
        // POSIX IP_MULTICAST_IF. Dart 3.7 has no multicastInterface setter.
        socket.setRawOption(
          RawSocketOption(
            RawSocketOption.levelIPv4,
            Platform.isLinux ? 32 : 9,
            address.rawAddress,
          ),
        );
      }
      socket.multicastLoopback = true;
      socket.joinMulticast(InternetAddress(multicastGroup), interface);
      sockets.add(MulticastSocket(interface, socket));
    } catch (e) {
      socket?.close();
      _logger.warning(
        'Could not bind UDP multicast port (ip: ${interface.addresses.map((a) => a.address).toList()}, group: $multicastGroup, port: $port)',
        e,
      );
    }
  }

  return sockets;
}
