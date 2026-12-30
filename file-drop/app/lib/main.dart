import 'dart:async';

import 'package:localsend_app/file_drop/real_connection.dart';
import 'package:localsend_app/file_drop/window.dart';

Future<void> main() async {
  final connection = RealConnection();
  await runFileDrop(connection);
  unawaited(connection.initialize());
}
