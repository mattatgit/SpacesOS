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
  RealConnection? get _real => widget.connection is RealConnection
      ? widget.connection as RealConnection
      : null;
  String? _seenOffer;
  void _changed() {
    final proposal = _real?.node?.pairing;
    if (proposal != null &&
        !proposal.initiator &&
        proposal.offer != _seenOffer) {
      _seenOffer = proposal.offer;
      unawaited(windowManager.show());
    }
  }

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

    widget.connection.removeListener(_changed);
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => ListenableBuilder(
      listenable: widget.connection,
      builder: (context, _) {
        final real = _real;
        final node = real?.node;
        final pairing = node != null && (node.choosing || node.pairing != null);
        final choosing = !pairing && real?.selecting == true;
        final current = widget.connection.peer;
        final Iterable<PairedComputer> targets = real == null
            ? [if (current != null) current]
            : real.computers.values;
        return CallbackShortcuts(
          bindings: {
            if (Platform.isLinux)
              const SingleActivator(LogicalKeyboardKey.keyQ, control: true):
                  () => unawaited(windowManager.destroy()),
          },
          child: Scaffold(
              body: Stack(fit: StackFit.expand, children: [
            // Each approval owns a stable subtree, including its editor, feedback
            // and in-flight drop. Hidden destinations cannot take keyboard or file input.
            for (final target in targets)
              _Pane(
                  key: ObjectKey(target),
                  connection: widget.connection,
                  target: target,
                  active: !pairing && !choosing && target == current),
            if (pairing || choosing || targets.isEmpty)
              _Pane(connection: widget.connection, active: true),
          ])),
        );
      });
}

class _Pane extends StatefulWidget {
  const _Pane(
      {super.key, required this.connection, this.target, required this.active});
  final FileDropConnection connection;
  final PairedComputer? target;
  final bool active;
  @override
  State<_Pane> createState() => _PaneState();
}

class _PaneState extends State<_Pane> {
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
  Destination? get _target =>
      widget.target is Destination ? widget.target as Destination : null;
  File? _lastReceipt;

  @override
  void didUpdateWidget(_Pane oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (!widget.active) _hovering = false;
    final receipt = _target?.link.receipt;
    if (receipt != _lastReceipt) {
      _lastReceipt = receipt;
      if (receipt != null && _target?.retryCount == 0) {
        _feedbackTimer?.cancel();
        _feedback = null;
      }
    }
  }

  @override
  void dispose() {
    _feedbackTimer?.cancel();
    super.dispose();
  }

  Future<void> _retry() async {
    final real = _target!;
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
      widget.active &&
      widget.target?.isOnline == true &&
      _fileCount == 0 &&
      (_target?.retryCount ?? 0) == 0;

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

      await for (final fraction in widget.target!.send(files)) {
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
    if (failed && (_target?.retryCount ?? 0) > 0) return;
    _feedbackTimer = Timer(Duration(seconds: failed ? 8 : 4), () {
      setState(() => _feedback = null);
    });
  }

  Future<void> _reveal(File receipt) async {
    await openFolder(
      folderPath: receipt.parent.path,
      fileName: path.basename(receipt.path),
    );
    final node = _target?.link;
    if (mounted && node?.receipt == receipt) {
      setState(() => node!.receipt = null);
    }
  }

  Widget _fileStatus(bool online) {
    final receipt = _target?.link.receipt;
    final unread = _real?.computers.values
        .where((d) => d.unread && d != _target)
        .firstOrNull;
    final sending = _fileCount > 0;
    final retry = !sending && (_target?.retryCount ?? 0) > 0;
    if (!sending && !retry && unread != null) {
      return InkWell(
          onTap: _real!.showDevices,
          child: Align(
              alignment: Alignment.centerLeft,
              child: Text('Received from ${unread.name}  ›',
                  style: actionStyle, overflow: TextOverflow.ellipsis)));
    }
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
            if (retry)
              InkWell(
                  onTap: () => setState(() {
                        _target!.delivery.discard();
                        _feedback = null;
                      }),
                  child: const Padding(
                      padding: EdgeInsets.symmetric(horizontal: 4, vertical: 5),
                      child: Text('Dismiss', style: captionStyle))),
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
    if (peer == null &&
        node != null &&
        (node.choosing || node.pairing != null)) {
      return _PairingPanel(node);
    }
    if (peer == null && _real?.selecting == true) return _Devices(_real!);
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
              child: InkWell(
                onTap: _real?.showDevices,
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const SizedBox(height: 6),
                    Text(
                        (_real?.computers.length ?? 0) > 1
                            ? 'Send to  ·  ${peer.isOnline ? "Online" : "Offline"}  ▾'
                            : 'Drop a file to send to  ▾',
                        style: captionStyle.copyWith(
                            color: const Color(0xff676767))),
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
          active: widget.active,
          online: peer.isOnline,
          received: peer.receivedText,
          send: peer.sendText,
        ),
      ],
    );
  }

  @override
  Widget build(BuildContext context) {
    final peer = widget.target;
    final dropping = _hovering && _canDrop;
    return Offstage(
        offstage: !widget.active,
        child: ExcludeFocus(
            excluding: !widget.active,
            child: DropTarget(
              enable: widget.active && peer != null,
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
                    color:
                        dropping ? const Color(0xFF8DA690) : Colors.transparent,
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
            )));
  }
}

class _Devices extends StatelessWidget {
  const _Devices(this.connection);
  final RealConnection connection;

  @override
  Widget build(BuildContext context) {
    final current = connection.peer;
    return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
      Text('Send to', style: actionStyle),
      Expanded(
          child: ListView(padding: EdgeInsets.zero, children: [
        for (final target in connection.computers.values)
          InkWell(
              onTap: () => connection.select(target),
              child: SizedBox(
                  height: 30,
                  child: Row(children: [
                    Icon(target == current ? Icons.check : Icons.computer,
                        size: 13),
                    const SizedBox(width: 5),
                    Expanded(
                        child: Text(target.name,
                            style: actionStyle,
                            maxLines: 1,
                            overflow: TextOverflow.ellipsis)),
                    if (target.unread)
                      const Icon(Icons.mark_email_unread_outlined, size: 14),
                    if (target.retryCount > 0 && target.link.sending == null)
                      const Icon(Icons.sync_problem, size: 14),
                    Text(target.isOnline ? ' Online' : ' Offline',
                        style: captionStyle.copyWith(
                            color: target.isOnline
                                ? const Color(0xff267343)
                                : errorInk)),
                  ]))),
      ])),
      _action('Pair another computer', () => unawaited(connection.pair())),
      if (current != null)
        _action('Forget device · ${current.name}',
            () => unawaited(current.node.forget(current.link))),
      const SizedBox(height: 6),
    ]);
  }

  Widget _action(String label, VoidCallback onTap) => InkWell(
      onTap: onTap,
      child: SizedBox(
          height: 26,
          child: Align(
              alignment: Alignment.centerLeft,
              child: Text(label,
                  style: actionStyle,
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis))));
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
                ? node.available.isEmpty
                    ? const Center(
                        child:
                            Text('Looking for Wormhole…', style: actionStyle))
                    : ListView(
                        padding: const EdgeInsets.symmetric(vertical: 4),
                        children: [
                          for (final device in node.available)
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
