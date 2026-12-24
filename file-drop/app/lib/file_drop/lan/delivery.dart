import 'dart:async';

import 'package:localsend_app/file_drop/lan/node.dart';
import 'package:localsend_app/file_drop/lan/transfers.dart';

/// The window may switch recipients at any time. A retry never consults it.
class Delivery {
  Delivery(this.node, this.link);
  final LanNode node;
  final PeerLink link;
  List<OutgoingFile>? _batch;

  void discard() {
    if (link.sending == null) _batch = null;
  }

  int get count => node.active(link) ? _batch?.length ?? 0 : 0;

  Stream<double> start(List<OutgoingFile> files) {
    if (files.isEmpty || _batch != null || !node.active(link)) {
      return Stream.error(StateError('Pending transfer or pairing changed'));
    }
    _batch = List.unmodifiable(files);
    return retry();
  }

  Stream<double> retry() {
    if (count == 0) return Stream.error(StateError('Pairing changed'));
    final batch = _batch!;
    late StreamController<double> stream;
    stream = StreamController(onListen: () async {
      try {
        await node.send(link, batch, stream.add);
        _batch = null;
      } catch (error, stack) {
        stream.addError(error, stack);
      } finally {
        await stream.close();
      }
    });
    return stream.stream;
  }
}
