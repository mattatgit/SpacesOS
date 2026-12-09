import 'dart:io';

/// The regular-file path of LocalSend's receiver. addStream observes disk
/// backpressure and close is awaited before acknowledging the upload.
Future<void> writeLocalFile(
  File file,
  Stream<List<int>> data, {
  required void Function(int) onProgress,
  DateTime? modified,
  DateTime? accessed,
}) async {
  final sink = file.openWrite();
  var count = 0;
  final watch = Stopwatch()..start();
  try {
    await sink.addStream(data.map((chunk) {
      count += chunk.length;
      if (watch.elapsedMilliseconds >= 100) {
        watch.reset();
        onProgress(count);
      }
      return chunk;
    }));
    await sink.flush();
  } finally {
    await sink.close();
  }
  try {
    if (modified != null) await file.setLastModified(modified);
    if (accessed != null) await file.setLastAccessed(accessed);
  } on FileSystemException {
    // Timestamps are optional LocalSend metadata.
  }
  onProgress(count);
}
