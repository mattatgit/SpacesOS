import 'dart:convert';
import 'dart:io';
import 'dart:math';
import 'dart:typed_data';

import 'package:basic_utils/basic_utils.dart';
import 'package:common/model/device.dart';
import 'package:common/model/stored_security_context.dart';
import 'package:localsend_app/model/persistence/favorite_device.dart';
import 'package:localsend_app/util/security_helper.dart';

final _random = Random.secure();
String secret() => base64Url.encode(List.generate(32, (_) => _random.nextInt(256)));
String digest(String value) => CryptoUtils.getHash(Uint8List.fromList(utf8.encode(value)), algorithmName: 'SHA-256');

class Agreement {
  Agreement(this.favorite, this.grant);
  final FavoriteDevice favorite;
  final String grant;
  Map<String, dynamic> toJson() => {'favorite': favorite.toJson(), 'grant': grant};
  factory Agreement.fromJson(Map<String, dynamic> json) => Agreement(FavoriteDevice.fromJson(json['favorite']), json['grant']);
  Device get device => Device(ip: favorite.ip, version: '2.1', port: favorite.port, https: true,
      fingerprint: favorite.fingerprint, alias: favorite.alias, deviceModel: null, deviceType: DeviceType.desktop, download: false);
}

class IdentityStore {
  IdentityStore(this.directory);
  final Directory directory;
  late StoredSecurityContext identity;
  Agreement? agreement;

  void load() {
    directory.createSync(recursive: true);
    if (Process.runSync(Platform.isMacOS ? '/bin/chmod' : 'chmod', ['700', directory.path]).exitCode != 0) {
      throw FileSystemException('Cannot protect pairing credentials');
    }
    final file = File('${directory.path}/identity.json');
    if (!file.existsSync()) {
      identity = generateSecurityContext();
      save(null);
      return;
    }
    final data = jsonDecode(file.readAsStringSync());
    identity = StoredSecurityContext.fromJson(data['identity']);
    agreement = data['agreement'] == null ? null : Agreement.fromJson(data['agreement']);
  }

  // A crash leaves either the previous complete agreement or the new one.
  void save(Agreement? next) {
    final file = File('${directory.path}/identity.new');
    file.writeAsStringSync(jsonEncode({'identity': identity.toJson(), 'agreement': next?.toJson()}), flush: true);
    file.renameSync('${directory.path}/identity.json');
    agreement = next;
  }
}
