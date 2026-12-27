# Private KWin overlay. Authoring dimensions and hotspots refer to the full
# canvas, including the shadow. Preserve Adwaita row/column splitter shapes.
{ pkgs }:
pkgs.runCommand "spaces-kwin-cursors" {
  nativeBuildInputs = [ pkgs.librsvg pkgs.xcursorgen ];
} ''
  base=${pkgs.adwaita-icon-theme}/share/icons/Adwaita
  art=${../../design/cursors/resize-01}
  dest=$out/Adwaita/cursors
  mkdir -p "$dest"
  ln -s "$base/index.theme" $out/Adwaita/index.theme

  resizeCursor() {
    local svg=$1 name=$2 size centre alias
    shift 2
    for size in 24 30 36 48; do
      centre=$((size / 2))
      rsvg-convert -w "$size" -h "$size" "$art/$svg.svg" -o "$size.png"
      echo "$size $centre $centre $size.png"
    done > sizes
    xcursorgen sizes "$dest/$name"
    for alias in "$@"; do
      ln -s "$name" "$dest/$alias"
    done
  }

  resizeCursor Horizontal ew-resize w-resize e-resize left_side right_side \
    sb_h_double_arrow h_double_arrow size_hor
  resizeCursor Vertical ns-resize n-resize s-resize top_side bottom_side \
    sb_v_double_arrow v_double_arrow size_ver
  resizeCursor 'Angle Left' nwse-resize nw-resize se-resize top_left_corner \
    bottom_right_corner bd_double_arrow size_fdiag
  resizeCursor 'Angle Right' nesw-resize ne-resize sw-resize top_right_corner \
    bottom_left_corner fd_double_arrow size_bdiag

  for shape in "$base"/cursors/*; do
    name=''${shape##*/}
    if [ -e "$dest/$name" ]; then continue; fi
    # Keep the existing arrow during interactive title moves.
    case "$name" in grabbing|closedhand) shape=$base/cursors/left_ptr ;; esac
    ln -s "$shape" "$dest/$name"
  done
''
