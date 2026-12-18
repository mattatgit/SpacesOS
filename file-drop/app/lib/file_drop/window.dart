import 'dart:async';
import 'dart:io';

import 'package:desktop_drop/desktop_drop.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:localsend_app/file_drop/connection.dart';
import 'package:localsend_app/file_drop/lan/node.dart';
import 'package:localsend_app/file_drop/real_connection.dart';
import 'package:localsend_app/file_drop/style.dart';
import 'package:localsend_app/file_drop/text_composer.dart';
import 'package:localsend_app/util/native/cross_file_converters.dart';
import 'package:localsend_app/util/native/open_folder.dart';
import 'package:path/path.dart' as path;
import 'package:window_manager/window_manager.dart';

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
        visualDensity: VisualDensity.standard,
        colorScheme: ColorScheme.fromSeed(
          seedColor: ink,
          surface: Colors.white,
        ),
        fontFamily: 'Inter Tight',
        textButtonTheme: TextButtonThemeData(style: actionButtonStyle),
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

  Future<void> _reveal(File receipt) async {
    await openFolder(
      folderPath: receipt.parent.path,
      fileName: path.basename(receipt.path),
    );
    final node = _real?.node;
    if (mounted && node?.receipt == receipt) {
      setState(() => node!.receipt = null);
    }
  }

  Widget _fileStatus(bool online) {
    final receipt = _real?.node?.receipt;
    final sending = _fileCount > 0;
    final retry = !sending && (_real?.retryCount ?? 0) > 0;
    final received = !sending && !retry && receipt != null && _feedback == null;
    final status = sending
        ? 'Sending $_fileCount ${_fileCount == 1 ? 'file' : 'files'} · ${(_progress * 100).round()}%'
        : _feedback ??
            (received ? 'Received ${path.basename(receipt.path)}' : '');
    return Semantics(
      liveRegion: !sending,
      child: Column(
        mainAxisAlignment: MainAxisAlignment.center,
        children: [
          Row(children: [
            Expanded(
              child: Text(
                status,
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
                style: captionStyle.copyWith(
                  color: _feedback != null && _failed ? errorInk : ink,
                ),
              ),
            ),
            if (retry || received)
              TextButton(
                onPressed: retry
                    ? (online ? _retry : null)
                    : () => unawaited(_reveal(receipt!)),
                style: TextButton.styleFrom(
                  padding: const EdgeInsets.only(left: 6),
                  minimumSize: const Size(0, 24),
                  backgroundColor: Colors.transparent,
                  textStyle: captionStyle.copyWith(
                      decoration: TextDecoration.underline),
                ),
                child: Text(retry ? 'Retry' : 'Show in folder'),
              ),
          ]),
          if (sending)
            Padding(
              padding: const EdgeInsets.only(top: 4),
              child: LinearProgressIndicator(
                value: _progress,
                minHeight: 2,
                borderRadius: BorderRadius.circular(2),
                backgroundColor: actionFill,
                color: ink,
              ),
            ),
        ],
      ),
    );
  }

  Widget _content(LanNode? node, PairedComputer? peer) {
    if (node != null && (node.choosing || node.pairing != null)) {
      return _PairingPanel(node);
    }
    if (peer == null) {
      final message = _real?.startupError ?? node?.message ?? _feedback;
      return Column(
        mainAxisAlignment: MainAxisAlignment.center,
        children: [
          const _WormholeIcon(),
          const SizedBox(height: 14),
          TextButton(
            onPressed: _pairing ? null : _pair,
            child: Text(_pairing ? 'Pairing…' : 'Pair a computer'),
          ),
          if (message != null) ...[
            const SizedBox(height: 6),
            Text(message, style: captionStyle.copyWith(color: errorInk)),
          ],
        ],
      );
    }
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        SizedBox(
          height: 48,
          child: Row(children: [
            const SizedBox(width: 1),
            const _WormholeIcon(),
            const SizedBox(width: 15),
            Expanded(
              child: PopupMenuButton<String>(
                enabled: node != null,
                tooltip: 'Device options',
                padding: EdgeInsets.zero,
                onSelected: (_) => unawaited(node!.forget()),
                itemBuilder: (_) => const [
                  PopupMenuItem(
                      value: 'forget',
                      child: Text('Forget device', style: actionStyle)),
                ],
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const SizedBox(height: 6),
                    const Text('Drop a file to send to', style: captionStyle),
                    Text(peer.name,
                        style: nameStyle,
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis),
                  ],
                ),
              ),
            ),
          ]),
        ),
        SizedBox(height: 32, child: _fileStatus(peer.isOnline)),
        TextComposer(
          key: ValueKey(
              node?.store.agreement?.favorite.fingerprint ?? peer.name),
          online: peer.isOnline,
          received: widget.connection.receivedText,
          send: widget.connection.sendText,
        ),
      ],
    );
  }

  @override
  Widget build(BuildContext context) {
    return ListenableBuilder(
      listenable: widget.connection,
      builder: (context, _) {
        final peer = widget.connection.peer;
        final dropping = _hovering && _canDrop;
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
                    color: dropping ? const Color(0xFFF0F8F1) : Colors.white,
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
                  child: Stack(
                    fit: StackFit.expand,
                    children: [
                      GestureDetector(
                        behavior: HitTestBehavior.opaque,
                        onPanStart: (_) =>
                            unawaited(windowManager.startDragging()),
                        child: Padding(
                          padding: const EdgeInsets.fromLTRB(16, 16, 16, 0),
                          child: _content(_real?.node, peer),
                        ),
                      ),
                      Positioned(
                        top: 0,
                        right: 0,
                        child: _CloseControl(online: peer?.isOnline),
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

class _WormholeIcon extends StatelessWidget {
  const _WormholeIcon();

  @override
  Widget build(BuildContext context) {
    return Container(
      width: 32,
      height: 32,
      alignment: Alignment.center,
      padding: const EdgeInsets.only(right: 2),
      decoration: BoxDecoration(
        color: ink,
        borderRadius: BorderRadius.circular(8),
      ),
      child: Image.asset('assets/wormhole/plane.png', width: 16, height: 16),
    );
  }
}

class _CloseControl extends StatefulWidget {
  const _CloseControl({required this.online});
  final bool? online;

  @override
  State<_CloseControl> createState() => _CloseControlState();
}

class _CloseControlState extends State<_CloseControl> {
  bool _hover = false;
  bool _focus = false;

  @override
  Widget build(BuildContext context) {
    final online = widget.online;
    final state = online == true ? 'online' : 'offline';
    final showClose = _hover || _focus || online == null;
    return Semantics(
      label: online == null ? 'Close window' : 'Peer $state. Close window',
      child: MouseRegion(
        onEnter: (_) => setState(() => _hover = true),
        onExit: (_) => setState(() => _hover = false),
        child: TextButton(
          onFocusChange: (focus) => setState(() => _focus = focus),
          onPressed: () {
            setState(() => _hover = false);
            FocusScope.of(context).unfocus();
            unawaited(windowManager.hide());
          },
          style: TextButton.styleFrom(
            fixedSize: const Size.square(24),
            minimumSize: const Size.square(24),
            padding: EdgeInsets.zero,
            backgroundColor: _hover || _focus ? actionFill : Colors.transparent,
            overlayColor: Colors.transparent,
            shape:
                RoundedRectangleBorder(borderRadius: BorderRadius.circular(6)),
          ),
          child: showClose
              ? const Icon(Icons.close_rounded, color: ink, size: 15)
              : Image.asset('assets/wormhole/$state.png', width: 8, height: 8),
        ),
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
    return Padding(
      padding: const EdgeInsets.only(bottom: 16),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            proposal?.device.alias ?? 'Pair a computer',
            maxLines: 1,
            overflow: TextOverflow.ellipsis,
            style: nameStyle.copyWith(fontSize: 17),
          ),
          Expanded(
            child: proposal == null
                ? node.nearby.isEmpty
                    ? const Center(
                        child:
                            Text('Looking for Wormhole…', style: actionStyle))
                    : ListView(
                        padding: const EdgeInsets.symmetric(vertical: 4),
                        children: [
                          for (final device in node.nearby.values)
                            Align(
                              alignment: Alignment.centerLeft,
                              child: TextButton(
                                onPressed: () => unawaited(node.offer(device)),
                                child: Text(device.alias,
                                    maxLines: 1,
                                    overflow: TextOverflow.ellipsis),
                              ),
                            ),
                        ],
                      )
                : Column(
                    mainAxisAlignment: MainAxisAlignment.center,
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        proposal.approved
                            ? 'Waiting for the other computer…'
                            : 'Compare this code on both computers',
                        style: captionStyle.copyWith(color: ink),
                      ),
                      const SizedBox(height: 6),
                      Text(
                        code ?? 'Connecting…',
                        style: const TextStyle(
                            fontSize: 15, color: ink, fontFamily: 'monospace'),
                      ),
                    ],
                  ),
          ),
          Row(children: [
            if (code != null && !proposal!.approved) ...[
              TextButton(
                onPressed: node.approve,
                style: TextButton.styleFrom(
                    backgroundColor: ink, foregroundColor: Colors.white),
                child: const Text('Approve'),
              ),
              const SizedBox(width: 8),
            ],
            TextButton(
                onPressed: node.cancelPairing, child: const Text('Cancel')),
          ]),
        ],
      ),
    );
  }
}
