import 'package:flutter/foundation.dart';
import 'package:localsend_app/file_drop/lan/text_transfer.dart';
import 'package:localsend_app/model/cross_file.dart';

/// One approved destination. Send methods never look up the window selection.
abstract interface class PairedComputer {
  String get name;
  bool get isOnline;
  ReceivedText? get receivedText;
  Future<void> sendText(String text);
  Stream<double> send(List<CrossFile> files);
}

abstract class FileDropConnection extends ChangeNotifier {
  PairedComputer? get peer;
  Future<void> pair();
}
