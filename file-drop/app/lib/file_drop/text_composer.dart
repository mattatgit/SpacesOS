import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:localsend_app/file_drop/lan/text_transfer.dart';
import 'package:localsend_app/file_drop/lan/transport.dart';
import 'package:window_manager/window_manager.dart';

class TextComposer extends StatefulWidget {
  const TextComposer({
    super.key,
    required this.online,
    required this.received,
    required this.send,
  });

  final bool online;
  final ReceivedText? received;
  final Future<void> Function(String text) send;

  @override
  State<TextComposer> createState() => _TextComposerState();
}

class _TextComposerState extends State<TextComposer> with WindowListener {
  final _editor = TextEditingController();
  final _focus = FocusNode();
  ReceivedText? _copied;
  ReceivedText? _dismissed;
  bool _busy = false;
  bool _sent = false;
  String? _error;
  int _revision = 0;
  Timer? _restoreDraft;

  ReceivedText? get _preview =>
      widget.received != _dismissed ? widget.received : null;

  bool get _canAct =>
      !_busy &&
      (_preview != null || (widget.online && isSendableText(_editor.text)));

  @override
  void initState() {
    super.initState();
    windowManager.addListener(this);
    WidgetsBinding.instance.addPostFrameCallback((_) => onWindowFocus());
  }

  @override
  void onWindowFocus() {
    if (mounted && ModalRoute.of(context)?.isCurrent == true) {
      _focus.requestFocus();
    }
  }

  @override
  void dispose() {
    windowManager.removeListener(this);
    _restoreDraft?.cancel();
    _editor.dispose();
    _focus.dispose();
    super.dispose();
  }

  void _edit(String text) {
    setState(() {
      _revision++;
      _sent = false;
      _error = null;
      _dismissed = text.isEmpty ? _copied : widget.received;
    });
  }

  Future<void> _act() async {
    if (!_canAct) return;
    final preview = _preview;
    final revision = _revision;
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      if (preview != null) {
        await Clipboard.setData(ClipboardData(text: preview.text));
        if (mounted && widget.received == preview) {
          _copied = preview;
          _restoreDraft?.cancel();
          if (_editor.text.isNotEmpty) {
            _restoreDraft = Timer(const Duration(seconds: 1), () {
              if (mounted && _preview == preview) {
                setState(() => _dismissed = preview);
              }
            });
          }
        }
      } else {
        await widget.send(_editor.text);
        if (mounted && revision == _revision) {
          _editor.clear();
          _dismissed = _copied;
          _sent = true;
        }
      }
    } catch (error) {
      if (mounted && revision == _revision) {
        _error = preview != null
            ? 'Couldn’t copy. Try again.'
            : error is PeerResponse && error.status == 404
                ? 'Update Wormhole on the other computer.'
                : 'Delivery unconfirmed. Send again to retry.';
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  KeyEventResult _key(FocusNode _, KeyEvent event) {
    final key = event.logicalKey;
    if ((key != LogicalKeyboardKey.enter &&
            key != LogicalKeyboardKey.numpadEnter) ||
        HardwareKeyboard.instance.isShiftPressed ||
        !_editor.value.composing.isCollapsed) {
      return KeyEventResult.ignored;
    }
    if (event is KeyDownEvent) unawaited(_act());
    return KeyEventResult.handled;
  }

  Widget _buildInput(ReceivedText? preview) {
    const style =
        TextStyle(fontSize: 14, height: 1.25, color: Color(0xFF242622));
    final textField = TextField(
      focusNode: _focus,
      controller: _editor,
      onChanged: _edit,
      minLines: 1,
      maxLines: 2,
      keyboardType: TextInputType.multiline,
      textInputAction: TextInputAction.newline,
      style: style,
      decoration: const InputDecoration(
        isCollapsed: true,
        border: InputBorder.none,
        hintText: 'Paste text here',
        hintStyle: TextStyle(color: Color(0xFF686C64)),
      ),
    );
    return Focus(
      canRequestFocus: false,
      onKeyEvent: _key,
      child: Stack(
        alignment: Alignment.centerLeft,
        children: [
          // Retain the draft, focus and selection underneath the receipt.
          Opacity(opacity: preview == null ? 1 : 0, child: textField),
          if (preview != null)
            Positioned.fill(
              child: IgnorePointer(
                child: Align(
                  alignment: Alignment.centerLeft,
                  child: Semantics(
                    liveRegion: true,
                    child: Text(
                      _snippet(preview.text),
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                      style: style,
                    ),
                  ),
                ),
              ),
            ),
        ],
      ),
    );
  }

  String _snippet(String text) {
    final trimmed = text.trimLeft();
    final prefix = trimmed.characters.take(120).toString();
    final line = prefix.replaceAll(RegExp(r'\s+'), ' ').trimRight();
    return prefix.length < trimmed.length ? '$line…' : line;
  }

  @override
  Widget build(BuildContext context) {
    final preview = _preview;
    final label = preview != null
        ? (preview == _copied ? 'Copied' : 'Copy')
        : _busy
            ? 'Sending…'
            : _sent
                ? 'Sent'
                : 'Send';
    final error = preview == null && exceedsTextLimit(_editor.text)
        ? 'Text exceeds the 100,000-character limit.'
        : _error;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      mainAxisSize: MainAxisSize.min,
      children: [
        ListenableBuilder(
          listenable: _focus,
          builder: (context, child) => DecoratedBox(
            decoration: BoxDecoration(
              color: const Color(0xFFFAFAFA),
              borderRadius: BorderRadius.circular(12),
              border: Border.all(
                  color: _focus.hasFocus
                      ? const Color(0xFFBDC7B6)
                      : const Color(0xFFE4E4DF)),
            ),
            child: child,
          ),
          child: Padding(
            padding: const EdgeInsets.fromLTRB(13, 6, 7, 6),
            child: Row(
              children: [
                Expanded(child: _buildInput(preview)),
                const SizedBox(width: 8),
                FilledButton(
                  onPressed: _canAct ? _act : null,
                  style: FilledButton.styleFrom(
                    backgroundColor: const Color(0xFF32372F),
                    foregroundColor: Colors.white,
                    disabledBackgroundColor: const Color(0xFFEBECE8),
                    disabledForegroundColor: const Color(0xFF6C7068),
                    minimumSize: const Size(58, 32),
                    padding: const EdgeInsets.symmetric(horizontal: 12),
                    tapTargetSize: MaterialTapTargetSize.shrinkWrap,
                    shape: RoundedRectangleBorder(
                        borderRadius: BorderRadius.circular(7)),
                  ),
                  child: Semantics(liveRegion: true, child: Text(label)),
                ),
              ],
            ),
          ),
        ),
        if (error != null)
          Semantics(
              liveRegion: true,
              child: Text(error,
                  style:
                      const TextStyle(fontSize: 12, color: Color(0xFF894537)))),
      ],
    );
  }
}
