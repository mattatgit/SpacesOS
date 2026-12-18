import 'dart:async';
import 'dart:io';

import 'package:desktop_drop/desktop_drop.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:localsend_app/file_drop/connection.dart';
import 'package:localsend_app/file_drop/lan/node.dart';
import 'package:localsend_app/file_drop/real_connection.dart';
import 'package:localsend_app/file_drop/text_composer.dart';
import 'package:localsend_app/util/native/cross_file_converters.dart';
import 'package:localsend_app/util/native/open_folder.dart';
import 'package:path/path.dart' as path;
import 'package:window_manager/window_manager.dart';

const _surface = Color(0xFFF6F5F2);
const _ink = Color(0xFF242622);
const _muted = Color(0xFF60625B);
const _accent = Color(0xFF48634F);
const _error = Color(0xFF894537);
const _windowRadius = BorderRadius.all(Radius.circular(12));

Future<void> runFileDrop(FileDropConnection connection) async {
  WidgetsFlutterBinding.ensureInitialized();
  await windowManager.ensureInitialized();
  if (Platform.isLinux) await windowManager.setPreventClose(true);
  runApp(
    MaterialApp(
      title: 'Wormhole',
      debugShowCheckedModeBanner: false,
      theme: ThemeData(
        scaffoldBackgroundColor: Colors.transparent,
        colorScheme: ColorScheme.fromSeed(
          seedColor: _accent,
          surface: _surface,
        ),
        fontFamily: Platform.isLinux ? 'Adwaita Sans' : null,
      ),
      home: _FileDropWindow(connection: connection),
    ),
  );
}

class _FileDropWindow extends StatefulWidget {
  const _FileDropWindow({required this.connection});

  final FileDropConnection connection;

  @override
  State<_FileDropWindow> createState() => _FileDropWindowState();
}

class _FileDropWindowState extends State<_FileDropWindow> with WindowListener {
  bool _hovering = false;
  bool _pairing = false;
  int _fileCount = 0;
  double _progress = 0;
  String? _feedback;
  bool _failed = false;
  Timer? _feedbackTimer;

  RealConnection? get _real => widget.connection is RealConnection
      ? widget.connection as RealConnection
      : null;
  String? _seenOffer;
  File? _lastReceipt;
  void _changed() {
    final receipt = _real?.node?.receipt;
    if (receipt != _lastReceipt) {
      _lastReceipt = receipt;
      if (receipt != null && (_real?.retryCount ?? 0) == 0) {
        _feedbackTimer?.cancel();
        _feedback = null;
      }
    }
    final proposal = _real?.node?.pairing;
    if (proposal != null &&
        !proposal.initiator &&
        proposal.offer != _seenOffer) {
      _seenOffer = proposal.offer;
      unawaited(windowManager.show());
    }
  }

  Future<void> _retry() async {
    final real = _real!;
    setState(() {
      _feedback = null;
      _fileCount = real.retryCount;
      _progress = 0;
    });
    try {
      await for (final fraction in real.retry()) {
        if (mounted) setState(() => _progress = fraction.clamp(0.0, 1.0));
      }
      if (mounted) _showFeedback('Sent');
    } catch (_) {
      if (mounted) _showFeedback('Transfer interrupted', failed: true);
    } finally {
      if (mounted) setState(() => _fileCount = 0);
    }
  }

  bool get _canDrop =>
      widget.connection.peer?.isOnline == true && _fileCount == 0;

  @override
  void initState() {
    super.initState();
    widget.connection.addListener(_changed);
    if (Platform.isLinux) windowManager.addListener(this);
  }

  @override
  void onWindowClose() {
    unawaited(windowManager.hide());
  }

  @override
  void dispose() {
    if (Platform.isLinux) windowManager.removeListener(this);
    _feedbackTimer?.cancel();
    widget.connection.removeListener(_changed);
    super.dispose();
  }

  Future<void> _pair() async {
    setState(() {
      _pairing = true;
      _feedback = null;
    });
    try {
      await widget.connection.pair();
    } catch (_) {
      if (mounted) _showFeedback('Pairing is unavailable', failed: true);
    } finally {
      if (mounted) setState(() => _pairing = false);
    }
  }

  Future<void> _drop(DropDoneDetails event) async {
    setState(() => _hovering = false);
    if (!_canDrop || event.files.isEmpty) return;

    _feedbackTimer?.cancel();
    setState(() {
      _fileCount = event.files.length;
      _progress = 0;
      _feedback = null;
    });

    try {
      final files = await Future.wait(
        event.files.map((file) async {
          if (await FileSystemEntity.type(file.path) !=
              FileSystemEntityType.file) {
            throw FileSystemException('Expected a file', file.path);
          }
          return CrossFileConverters.convertXFile(file);
        }),
      );
      if (!mounted) return;

      await for (final fraction in widget.connection.send(files)) {
        if (!mounted) return;
        setState(() => _progress = fraction.clamp(0.0, 1.0));
      }
      if (mounted) _showFeedback('Sent');
    } on FileSystemException {
      if (mounted) _showFeedback('Couldn’t open files', failed: true);
    } catch (_) {
      if (mounted) {
        _showFeedback(_real == null ? 'Couldn’t send' : 'Transfer interrupted',
            failed: true);
      }
    } finally {
      if (mounted) setState(() => _fileCount = 0);
    }
  }

  void _showFeedback(String message, {bool failed = false}) {
    _feedbackTimer?.cancel();
    setState(() {
      _feedback = message;
      _failed = failed;
    });
    if (failed && (_real?.retryCount ?? 0) > 0) return;
    _feedbackTimer = Timer(Duration(seconds: failed ? 8 : 4), () {
      setState(() => _feedback = null);
    });
  }

  @override
  Widget build(BuildContext context) {
    return ListenableBuilder(
      listenable: widget.connection,
      builder: (context, _) {
        final peer = widget.connection.peer;
        final offline = peer?.isOnline == false;
        final dropping = _hovering && _canDrop;
        final sending = _fileCount > 0;
        final node = _real?.node;
        final receipt = node?.receipt;
        final retry = !sending && (_real?.retryCount ?? 0) > 0;
        final showReceipt =
            !sending && !retry && receipt != null && _feedback == null;
        final status = offline
            ? '${peer!.name} offline'
            : sending
                ? 'Sending $_fileCount ${_fileCount == 1 ? 'file' : 'files'} · ${(_progress * 100).round()}%'
                : _feedback ??
                    (showReceipt
                        ? 'Received ${path.basename(receipt.path)}'
                        : 'Drop files here');
        final statusColor = offline || (_feedback != null && _failed)
            ? _error
            : dropping || sending || _feedback == 'Sent'
                ? _accent
                : _muted;

        return CallbackShortcuts(
          bindings: {
            if (Platform.isLinux)
              const SingleActivator(LogicalKeyboardKey.keyQ, control: true):
                  () => unawaited(windowManager.destroy()),
          },
          child: Focus(
            autofocus: true,
            child: Scaffold(
              body: DropTarget(
                onDragEntered: (_) => setState(() => _hovering = _canDrop),
                onDragExited: (_) => setState(() => _hovering = false),
                onDragDone: _drop,
                child: AnimatedContainer(
                  duration: const Duration(milliseconds: 140),
                  curve: Curves.easeOut,
                  clipBehavior: Clip.antiAlias,
                  decoration: BoxDecoration(
                    color: dropping ? const Color(0xFFEEF2EA) : _surface,
                    borderRadius: _windowRadius,
                  ),
                  foregroundDecoration: BoxDecoration(
                    border: Border.all(
                      color: dropping
                          ? const Color(0xFF8DA690)
                          : Colors.transparent,
                    ),
                    borderRadius: _windowRadius,
                  ),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      const _WindowControls(),
                      Expanded(
                        child: Padding(
                          padding: EdgeInsets.fromLTRB(30,
                              peer == null ? 16 : 3, 30, peer == null ? 15 : 8),
                          child: node != null &&
                                  (node.choosing || node.pairing != null)
                              ? _PairingPanel(node)
                              : Column(
                                  crossAxisAlignment: CrossAxisAlignment.start,
                                  mainAxisAlignment: MainAxisAlignment.center,
                                  children: [
                                    Container(
                                      width: peer == null ? 42 : 36,
                                      height: peer == null ? 42 : 36,
                                      decoration: BoxDecoration(
                                        color: dropping
                                            ? const Color(0xFFDFE9DA)
                                            : const Color(0xFFEDECE7),
                                        borderRadius: BorderRadius.circular(12),
                                      ),
                                      alignment: Alignment.center,
                                      child: Icon(
                                        peer == null
                                            ? Icons.link_rounded
                                            : Icons.arrow_upward_rounded,
                                        size: 23,
                                        color: dropping ? _accent : _ink,
                                      ),
                                    ),
                                    SizedBox(height: peer == null ? 17 : 7),
                                    if (peer == null) ...[
                                      FilledButton(
                                        onPressed: _pairing ? null : _pair,
                                        style: FilledButton.styleFrom(
                                          backgroundColor: _ink,
                                          foregroundColor: _surface,
                                          padding: const EdgeInsets.symmetric(
                                            horizontal: 15,
                                          ),
                                          shape: RoundedRectangleBorder(
                                            borderRadius:
                                                BorderRadius.circular(9),
                                          ),
                                        ),
                                        child: Text(
                                          _pairing
                                              ? 'Pairing…'
                                              : 'Pair a computer',
                                        ),
                                      ),
                                      const SizedBox(height: 6),
                                      SizedBox(
                                        height: 21,
                                        child: Text(
                                          _real?.startupError ??
                                              node?.message ??
                                              _feedback ??
                                              '',
                                          style: const TextStyle(
                                            color: _error,
                                            fontSize: 14,
                                          ),
                                        ),
                                      ),
                                    ] else ...[
                                      PopupMenuButton<String>(
                                        enabled: node != null,
                                        tooltip: 'Device options',
                                        padding: EdgeInsets.zero,
                                        onSelected: (_) =>
                                            unawaited(node!.forget()),
                                        itemBuilder: (_) => [
                                          const PopupMenuItem(
                                              value: 'forget',
                                              child: Text('Forget device'))
                                        ],
                                        child: Text(peer.name,
                                            maxLines: 1,
                                            overflow: TextOverflow.ellipsis,
                                            style: const TextStyle(
                                              color: _ink,
                                              fontSize: 37,
                                              fontWeight: FontWeight.w600,
                                              letterSpacing: -1.4,
                                              height: 1.13,
                                            )),
                                      ),
                                      const SizedBox(height: 3),
                                      Semantics(
                                        liveRegion: !sending,
                                        child: Row(children: [
                                          Flexible(
                                              child: Text(
                                            status,
                                            maxLines: 1,
                                            overflow: TextOverflow.ellipsis,
                                            style: TextStyle(
                                              color: statusColor,
                                              fontSize: 14,
                                              height: 1.4,
                                              fontFeatures: const [
                                                FontFeature.tabularFigures(),
                                              ],
                                            ),
                                          )),
                                          if (retry || showReceipt)
                                            Padding(
                                                padding: const EdgeInsets.only(
                                                    left: 8),
                                                child: InkWell(
                                                  onTap: retry
                                                      ? (offline
                                                          ? null
                                                          : _retry)
                                                      : () async {
                                                          await openFolder(
                                                              folderPath:
                                                                  receipt!
                                                                      .parent
                                                                      .path,
                                                              fileName:
                                                                  path.basename(
                                                                      receipt
                                                                          .path));
                                                          if (mounted &&
                                                              node!.receipt ==
                                                                  receipt) {
                                                            setState(() =>
                                                                node.receipt =
                                                                    null);
                                                          }
                                                        },
                                                  child: Text(
                                                      retry
                                                          ? 'Retry'
                                                          : 'Show in folder',
                                                      style: TextStyle(
                                                          fontSize: 14,
                                                          color:
                                                              retry && offline
                                                                  ? _muted
                                                                  : _accent,
                                                          decoration:
                                                              TextDecoration
                                                                  .underline)),
                                                )),
                                        ]),
                                      ),
                                    ],
                                    SizedBox(height: peer == null ? 14 : 3),
                                    SizedBox(
                                      height: 3,
                                      child: sending && !offline
                                          ? LinearProgressIndicator(
                                              value: _progress,
                                              borderRadius:
                                                  BorderRadius.circular(
                                                3,
                                              ),
                                              backgroundColor: const Color(
                                                0xFFE4E7DF,
                                              ),
                                              color: _accent,
                                            )
                                          : null,
                                    ),
                                    if (peer != null) ...[
                                      const SizedBox(height: 7),
                                      TextComposer(
                                        key: ValueKey(node?.store.agreement
                                                ?.favorite.fingerprint ??
                                            peer.name),
                                        online: peer.isOnline,
                                        received:
                                            widget.connection.receivedText,
                                        send: widget.connection.sendText,
                                      ),
                                    ],
                                  ],
                                ),
                        ),
                      ),
                    ],
                  ),
                ),
              ),
            ),
          ),
        );
      },
    );
  }
}

class _WindowControls extends StatelessWidget {
  const _WindowControls();

  @override
  Widget build(BuildContext context) {
    const closeInset = 8.0;
    const closeSize = Size.square(32);

    return Padding(
      padding: const EdgeInsets.fromLTRB(16, closeInset, closeInset, 0),
      child: Row(
        children: [
          Expanded(
            child: GestureDetector(
              behavior: HitTestBehavior.translucent,
              onPanStart: (_) => unawaited(windowManager.startDragging()),
              child: SizedBox(
                height: closeSize.height,
                child: Platform.isLinux
                    ? const Align(
                        alignment: Alignment.centerLeft,
                        child: Text(
                          'Wormhole',
                          style: TextStyle(
                            color: _muted,
                            fontSize: 12,
                            fontWeight: FontWeight.w500,
                          ),
                        ),
                      )
                    : null,
              ),
            ),
          ),
          IconButton(
            tooltip: 'Close window',
            onPressed: () => unawaited(windowManager.hide()),
            icon: const Icon(Icons.close_rounded, size: 17, color: _muted),
            style: IconButton.styleFrom(
              fixedSize: closeSize,
              minimumSize: closeSize,
              padding: EdgeInsets.zero,
              tapTargetSize: MaterialTapTargetSize.shrinkWrap,
              shape: const RoundedRectangleBorder(
                borderRadius: BorderRadius.all(Radius.circular(6)),
              ),
            ),
          ),
        ],
      ),
    );
  }
}

class _PairingPanel extends StatelessWidget {
  const _PairingPanel(this.node);
  final LanNode node;
  @override
  Widget build(BuildContext context) {
    final proposal = node.pairing;
    final code = proposal?.comparison(node.fingerprint);
    return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      Text(proposal?.device.alias ?? 'Pair a computer',
          maxLines: 1,
          overflow: TextOverflow.ellipsis,
          style: const TextStyle(fontSize: 22, fontWeight: FontWeight.w600)),
      const SizedBox(height: 6),
      Expanded(
          child: proposal == null
              ? node.nearby.isEmpty
                  ? const Text('Looking for Wormhole on your network…')
                  : ListView(children: [
                      for (final device in node.nearby.values)
                        Align(
                            alignment: Alignment.centerLeft,
                            child: TextButton(
                                onPressed: () => unawaited(node.offer(device)),
                                child: Text(device.alias))),
                    ])
              : Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  mainAxisAlignment: MainAxisAlignment.center,
                  children: [
                      Text(proposal.approved
                          ? 'Waiting for the other computer…'
                          : 'Compare this code on both computers'),
                      const SizedBox(height: 4),
                      Text(code ?? 'Connecting…',
                          style: const TextStyle(
                              fontSize: 20, fontFamily: 'monospace')),
                    ])),
      Row(children: [
        if (code != null && !proposal!.approved)
          FilledButton(onPressed: node.approve, child: const Text('Approve')),
        TextButton(onPressed: node.cancelPairing, child: const Text('Cancel')),
      ]),
    ]);
  }
}
