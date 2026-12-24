import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:localsend_app/file_drop/lan/text_transfer.dart';
import 'package:localsend_app/file_drop/lan/transport.dart';
import 'package:localsend_app/file_drop/style.dart';
import 'package:window_manager/window_manager.dart';

class TextComposer extends StatefulWidget {
  const TextComposer({
    super.key,
    required this.online,
    this.active = true,
    required this.received,
    required this.send,
  });

  final bool online;
  final bool active;
  final ReceivedText? received;
  final Future<void> Function(String text) send;

  @override
  State<TextComposer> createState() => _TextComposerState();
}

class _TextComposerState extends State<TextComposer> with WindowListener {
  final _editor = TextEditingController();
  final _focus = FocusNode();
  bool _copied = false;
  bool _dismissed = false;
  bool _showPastedPreview = false;
  bool _busy = false;
  bool _sent = false;
  String? _error;
  int _revision = 0;
  Timer? _restoreDraft;

  ReceivedText? get _preview => _dismissed ? null : widget.received;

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
  void didUpdateWidget(TextComposer oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (widget.active && !oldWidget.active) {
      WidgetsBinding.instance.addPostFrameCallback((_) => onWindowFocus());
    }
    // Two receipts may contain identical text. Every delivery needs its own Copy action.
    if (!identical(widget.received, oldWidget.received)) {
      _restoreDraft?.cancel();
      _copied = false;
      _dismissed = false;
      _sent = false;
      _error = null;
    }
  }

  @override
  void onWindowFocus() {
    if (mounted && widget.active && ModalRoute.of(context)?.isCurrent == true) {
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
      _dismissed = text.isNotEmpty || _copied;
    });
  }

  Future<void> _act() async {
    if (!widget.active || !_canAct) return;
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
          _copied = true;
          _restoreDraft?.cancel();
          if (_editor.text.isNotEmpty) {
            _restoreDraft = Timer(const Duration(seconds: 1), () {
              if (mounted && _preview == preview) {
                setState(() => _dismissed = true);
              }
            });
          }
        }
      } else {
        await widget.send(_editor.text);
        if (mounted && revision == _revision) {
          _editor.clear();
          _showPastedPreview = false;
          _dismissed = _copied;
          _sent = true;
        }
      }
    } catch (error) {
      if (mounted && revision == _revision && preview == _preview) {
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
    if (event is KeyDownEvent &&
        _showPastedPreview &&
        key != LogicalKeyboardKey.enter &&
        key != LogicalKeyboardKey.numpadEnter) {
      _showEditor();
    }
    if ((key != LogicalKeyboardKey.enter &&
            key != LogicalKeyboardKey.numpadEnter) ||
        HardwareKeyboard.instance.isShiftPressed ||
        !_editor.value.composing.isCollapsed) {
      return KeyEventResult.ignored;
    }
    if (event is KeyDownEvent) unawaited(_act());
    return KeyEventResult.handled;
  }

  void _showEditor() {
    if (_showPastedPreview) setState(() => _showPastedPreview = false);
  }

  Widget _buildInput(ReceivedText? preview) {
    const style = TextStyle(
      fontFamily: 'Inter',
      letterSpacing: 0,
      fontWeight: FontWeight.w500,
      fontSize: 10,
      height: 1.2,
      color: ink,
    );
    final snippet = preview?.text ?? (_showPastedPreview ? _editor.text : null);
    return Focus(
      canRequestFocus: false,
      onKeyEvent: _key,
      child: Stack(
        alignment: Alignment.centerLeft,
        children: [
          // Keep the multiline editor and its selection alive under the one-line preview.
          Opacity(
            opacity: snippet == null ? 1 : 0,
            child: TextField(
              focusNode: _focus,
              controller: _editor,
              onChanged: _edit,
              onTap: _showEditor,
              inputFormatters: [
                TextInputFormatter.withFunction((previous, next) {
                  final replaced = previous.selection.isValid
                      ? previous.selection.end - previous.selection.start
                      : 0;
                  _showPastedPreview = next.composing.isCollapsed &&
                      next.text.length - previous.text.length + replaced > 1;
                  return next;
                }),
              ],
              minLines: 1,
              maxLines: 2,
              keyboardType: TextInputType.multiline,
              textInputAction: TextInputAction.newline,
              cursorColor: ink,
              cursorWidth: 1,
              style: style,
              decoration: const InputDecoration(
                isCollapsed: true,
                border: InputBorder.none,
                hintText: 'Paste text here to send',
                hintStyle: TextStyle(color: muted),
              ),
            ),
          ),
          if (snippet != null)
            Positioned.fill(
              child: IgnorePointer(
                child: Align(
                  alignment: Alignment.centerLeft,
                  child: Semantics(
                    liveRegion: true,
                    child: Text(
                      _snippet(snippet),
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
        ? (_copied ? 'Copied' : 'Copy')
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
        Container(
          height: 48,
          decoration: BoxDecoration(
            color: ice,
            borderRadius: BorderRadius.circular(12),
          ),
          padding: const EdgeInsets.fromLTRB(15, 8, 8, 8),
          child: Row(children: [
            Expanded(child: _buildInput(preview)),
            const SizedBox(width: 7),
            TextButton(
              onPressed: _canAct ? _act : null,
              style: TextButton.styleFrom(
                fixedSize: const Size(56, 32),
                padding: const EdgeInsets.symmetric(horizontal: 3),
              ),
              child: Semantics(
                liveRegion: true,
                child: FittedBox(fit: BoxFit.scaleDown, child: Text(label)),
              ),
            ),
          ]),
        ),
        if (error != null)
          SizedBox(
            height: 16,
            child: Semantics(
              liveRegion: true,
              child: FittedBox(
                fit: BoxFit.scaleDown,
                alignment: Alignment.centerLeft,
                child:
                    Text(error, style: captionStyle.copyWith(color: errorInk)),
              ),
            ),
          ),
      ],
    );
  }
}
