import 'package:flutter/material.dart';

const ink = Color(0xFF171717);
const muted = Color(0xFF9EA39E);
const ice = Color(0xFFF8F8F8);
const actionFill = Color(0xFFEBEBEB);
const errorInk = Color(0xFF9B3933);

const captionStyle = TextStyle(
  fontFamily: 'Inter Tight',
  letterSpacing: 0,
  fontVariations: [FontVariation.weight(500)],
  fontSize: 10,
  height: 1.2,
  color: muted,
);
const nameStyle = TextStyle(
  fontFamily: 'Inter Tight',
  letterSpacing: 0,
  fontVariations: [FontVariation.weight(600)],
  fontSize: 20,
  height: 1.4,
  color: ink,
);
const actionStyle = TextStyle(
  fontFamily: 'Inter Tight',
  letterSpacing: 0,
  fontVariations: [FontVariation.weight(500)],
  fontSize: 12,
  height: 1.2,
  color: ink,
);

final actionButtonStyle = TextButton.styleFrom(
  textStyle: actionStyle,
  foregroundColor: ink,
  disabledForegroundColor: muted,
  minimumSize: const Size(56, 32),
  tapTargetSize: MaterialTapTargetSize.shrinkWrap,
  padding: const EdgeInsets.symmetric(horizontal: 10),
  shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(8)),
).copyWith(
  backgroundColor: WidgetStateProperty.resolveWith((states) =>
      states.contains(WidgetState.disabled) ? Colors.transparent : actionFill),
);
