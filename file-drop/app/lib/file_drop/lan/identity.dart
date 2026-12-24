import 'dart:convert';
import 'dart:ffi';
import 'dart:io';
import 'dart:math';
import 'dart:typed_data';

import 'package:basic_utils/basic_utils.dart';
import 'package:common/model/device.dart';
import 'package:common/model/stored_security_context.dart';
import 'package:ffi/ffi.dart';
import 'package:localsend_app/model/persistence/favorite_device.dart';
import 'package:localsend_app/util/security_helper.dart';

final _random = Random.secure();
String secret() =>
    base64Url.encode(List.generate(32, (_) => _random.nextInt(256)));
String digest(String value) =>
    CryptoUtils.getHash(Uint8List.fromList(utf8.encode(value)),
        algorithmName: 'SHA-256');

class Agreement {
  Agreement(this.favorite, this.grant);
  final FavoriteDevice favorite;
  final String grant;
  Map<String, dynamic> toJson() =>
      {'favorite': favorite.toJson(), 'grant': grant};
  factory Agreement.fromJson(Map<String, dynamic> json) =>
      Agreement(FavoriteDevice.fromJson(json['favorite']), json['grant']);
  Device get device => Device(
      ip: favorite.ip,
      version: '2.1',
      port: favorite.port,
      https: true,
      fingerprint: favorite.fingerprint,
      alias: favorite.alias,
      deviceModel: null,
      deviceType: DeviceType.desktop,
      download: false);
}

final _chmod = DynamicLibrary.process().lookupFunction<
    Int32 Function(Pointer<Utf8>, Uint32),
    int Function(Pointer<Utf8>, int)>('chmod');

class IdentityStore {
  IdentityStore(this.directory);
  final Directory directory;
  late StoredSecurityContext identity;
  Map<String, Agreement> agreements = const {};

  void load() {
    directory.createSync(recursive: true);
    if (using((arena) =>
            _chmod(directory.path.toNativeUtf8(allocator: arena), 0x1c0)) !=
        0) {
      throw FileSystemException('Cannot protect pairing credentials');
    }
    final file = File('${directory.path}/identity.json');
    if (!file.existsSync()) {
      identity = generateSecurityContext();
      _save({});
      return;
    }
    final data = jsonDecode(file.readAsStringSync());
    identity = StoredSecurityContext.fromJson(data['identity']);
    final legacy = !data.containsKey('agreements');
    final records = legacy
        ? [if (data['agreement'] != null) data['agreement']]
        : data['agreements'] as List;
    final loaded = <String, Agreement>{};
    for (final record in records) {
      final agreement = Agreement.fromJson(record);
      loaded[agreement.favorite.fingerprint] = agreement;
    }
    if (legacy) {
      _save(loaded);
    } else {
      agreements = Map.unmodifiable(loaded);
    }
  }

  void put(Agreement next) =>
      _save({...agreements, next.favorite.fingerprint: next});
  void remove(String id) => _save({...agreements}..remove(id));

  // Publish the complete set before changing the live authorization state.
  void _save(Map<String, Agreement> next) {
    final file = File('${directory.path}/identity.new');
    file.writeAsStringSync(
        jsonEncode({
          'identity': identity.toJson(),
          'agreements': next.values.map((a) => a.toJson()).toList(),
        }),
        flush: true);
    file.renameSync('${directory.path}/identity.json');
    agreements = Map.unmodifiable(next);
  }
}
