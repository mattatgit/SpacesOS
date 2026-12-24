import 'dart:io';

import 'package:localsend_app/file_drop/connection.dart';
import 'package:localsend_app/file_drop/lan/text_transfer.dart';
import 'package:localsend_app/file_drop/window.dart';
import 'package:localsend_app/model/cross_file.dart';

Future<void> main() {
  final scenario = Platform.environment['FILE_DROP_DEMO'];
  final name = Platform.environment['FILE_DROP_PEER_NAME']?.trim();
  return runFileDrop(
    _DemoConnection(
      name: name != null && name.isNotEmpty
          ? name
          : (Platform.isMacOS ? 'Framework' : 'MacBook'),
      paired: scenario != 'unpaired',
      online: scenario != 'offline',
      fail: scenario == 'failure',
    ),
  );
}

class _DemoConnection extends FileDropConnection implements PairedComputer {
  _DemoConnection({
    required this.name,
    required bool paired,
    required this.online,
    required this.fail,
  }) : _paired = paired;

  @override
  final String name;
  final bool online;
  final bool fail;
  bool _paired;

  @override
  PairedComputer? get peer => _paired ? this : null;

  @override
  bool get isOnline => online;

  @override
  Future<void> pair() async {
    await Future<void>.delayed(const Duration(milliseconds: 350));
    _paired = true;
    notifyListeners();
  }

  @override
  ReceivedText? get receivedText => null;

  @override
  Future<void> sendText(String text) async {
    await Future<void>.delayed(const Duration(milliseconds: 350));
    if (!online || fail) throw StateError('Simulated transfer failure');
  }

  @override
  Stream<double> send(List<CrossFile> files) async* {
    for (var percent = 2; percent <= 100; percent += 2) {
      await Future<void>.delayed(const Duration(milliseconds: 80));
      yield percent / 100;
      if (fail && percent == 42) {
        throw StateError('Simulated transfer failure');
      }
    }
  }
}
