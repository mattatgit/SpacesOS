# KWin requests "grabbing" for interactive title moves. Preserve every
# resize glyph, hotspot and scale from Adwaita and override just that shape.
{ pkgs }:
pkgs.runCommand "spaces-kwin-cursors" {} ''
  base=${pkgs.adwaita-icon-theme}/share/icons/Adwaita
  mkdir -p $out/Adwaita/cursors
  ln -s "$base/index.theme" $out/Adwaita/index.theme
  for shape in "$base"/cursors/*; do
    name=''${shape##*/}
    case "$name" in grabbing|closedhand) shape=$base/cursors/left_ptr ;; esac
    ln -s "$shape" "$out/Adwaita/cursors/$name"
  done
''
