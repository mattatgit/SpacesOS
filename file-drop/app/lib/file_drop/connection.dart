import 'package:flutter/foundation.dart';
import 'package:localsend_app/model/cross_file.dart';

class PairedComputer {
  const PairedComputer({required this.name, required this.isOnline});

  final String name;
  final bool isOnline;
}

/// Owned by the application, including when the desktop window is hidden.
/// Notify listeners when pairing or reachability changes.
abstract class FileDropConnection extends ChangeNotifier {
  PairedComputer? get peer;

  Future<void> pair();

  /// Emits progress from 0 to 1. Completes only after successful delivery.
  Stream<double> send(List<CrossFile> files);
}

