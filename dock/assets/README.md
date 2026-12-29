# Dock artwork

The images in this directory are approved for the public SpacesOS prototype. Keep the complete transparent canvas of each Icons 08 master. It sets the optical size and position within the existing dock slot.

| Asset | Figma node or source |
| --- | --- |
| `bot.png` | `4299:127429`, used by dock layer `4299:127377` |
| `spaces.png` | Icons 08 · Instrument, with terracotta Mars and metal rings (#113) |
| `people.png` | Icons 08 · Astronaut at rest with the gold visor down (#113) |
| `tools.png` | `4299:127436`, used by dock layer `4299:127381` |
| `files.png` | Icons 08 · Paper with a blue rocket drawing (#113) |
| `settings.png` | `4299:127435`, used by dock layer `4299:127383` |
| `manager/apps.png`, `notes.png`, `wormhole.png` | Icons 08 · Forms, notebook and paper plane (#113) |
| `bin-full.png` | Tools 02 · Full Bin (#100) |
| `bin-empty.png` | `4299:127364` |
| `divider.svg`, `divider-compact.svg` | `4299:127378`, `4299:127406` |
| `space-1.png` through `space-6.png` | Thumbnail source layers in Space variants under `2515:8503` |
| `ithos-wallpaper.jpg` | River-city background from `2515:20774` in *Create a Space to open Doc*, used for the Ithos Studio scene and thumbnail |
| `space-create*.svg`, `space-divider.svg` | Create control states and divider in `2515:8503` |
| `chat-back.svg`, `chat-attach.svg` | Back arrow `2515:66586` and attachment glyph `2515:69406` in the personal chat sidebar |
| `menu-spaces.svg`, `menu-sidebar.svg` | Approved white menu mark and Sidebar glyph from menu instance `3569:169864`; the Sidebar instance mirrors the glyph horizontally |

Inter Tight is distributed under the [SIL Open Font License](fonts/OFL.txt).

## Files and Apps

The approved 2027 manager controls in `manager/` include the All Apps illustration, search, Installed, local storage, Bin and both view switcher states. The switcher buttons are native hit targets over the two exported control variants. The application catalogue supplies its own icons at runtime. Local file and folder illustrations use the packaged Adwaita theme. No desktop frames or example content are bundled.

The additional approved Files exports are the 16 px archive-drawer Overview, Recents and Shared controls, the blue folder, and the MP3, PDF and ZIP favourite artwork. The earlier Overview image depicted Shared. Images use local thumbnails. Other types fall back to the local theme. The current Files sidebar uses the marked All files PNG and Bin SVG. The older drive is retained for sample Space locations. Image quick view uses the marked Info SVG in a 32 px button. Its 16 px logical design includes a stroke extending to the 17 px SVG bounds.

## System indicators

The marked Quick Settings, half, full and charging exports use a 24 px box. Discharge clips the full body over a half-opacity base. The separate terminal stays translucent until full. The installed theme supplies sound and the unavailable battery state. See the [shell artwork audit](../../docs/shell-artwork.md).
