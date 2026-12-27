# Window resize cursors · study 01

Four original 24 × 24 SVG exports for an isolated Spaces KWin trial. Keep the original canvas, paths, white outline, masks and shadow. No optical adjustments in this pass. The ordinary pointer stays Adwaita.

| File | Trigger | Cursor names |
| --- | --- | --- |
| Horizontal.svg | Left and right | `ew-resize`, `w-resize`, `e-resize` |
| Vertical.svg | Top and bottom | `ns-resize`, `n-resize`, `s-resize` |
| Angle Left.svg | Top left and bottom right | `nwse-resize`, `nw-resize`, `se-resize` |
| Angle Right.svg | Top right and bottom left | `nesw-resize`, `ne-resize`, `sw-resize` |

Render each SVG directly at each output size. Use a centred hotspot in the full canvas. For 24, 30, 36 and 48 px the hotspot coordinates are (12,12), (15,15), (18,18) and (24,24). Check the legacy side, corner and double-arrow aliases too. Preserve the existing handling of move, grabbing and splitter cursors.

Compare ordinary pointer → resize → drag → release on a floating Notes window over light and dark surfaces. Check that the edge remains under the hotspot. Judge the outline and fine diagonal strokes at normal size before zooming in. Test target geometry separately so changes in feel can be attributed to the artwork.
