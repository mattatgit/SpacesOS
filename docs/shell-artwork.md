# Everyday shell artwork review

Review scope covers the 2027 UI page, its marked exports and the Design System UI elements and buttons. These names identify the design surfaces without publishing source frames. Preserve the supplied padding and native focus and pressed feedback. Missing states need Design review.

| Surface and icon | Current source | Reference and remaining need |
| --- | --- | --- |
| Bar sliders | Marked Quick-settings-icon SVG, 24 × 24, two tracks | Menu bar apps → Top nav bar. Retain the 32 × 48 target and native active fill. |
| Battery body, terminal, bolt | Battery half, full and charging SVGs. Partial fill uses the 20 × 12 body. | Battery set. The charging stroke is darkened for contrast on white. Need an unavailable export to replace the Adwaita question mark. |
| Sound | Adwaita mute, low, medium and high | The Design System volume exports in the talk widget do not cover the bar states. Need matching level, mute and unavailable variants. |
| Spaces mark, privacy, sidebar and menus | Approved white mark and sidebar glyph, native coloured dot, Qt menu checks and submenu arrows, native dotted divider | Top nav bar and menus. Confirm current optical weight and arrow states. Decorative prototype items omitted. |
| Wi-Fi, secure network and Bluetooth | Adwaita five signal strengths, lock, Bluetooth, keyboard, mouse, headset, headphones and speaker | Design System Settings and Quick Settings include default, hover and detail layouts. Need isolated signal, off, secured and device state exports. |
| Sound output, Display and switches | Theme speaker, native numeric sliders, tracks and toggles. Text back and external arrows. | Quick Settings. Need device-specific outputs, back and external glyphs. Distinguish a pending profile from a selected output. |
| Fold, Fullscreen, Restore and Close | Approved light and dark Window controls exports with native frame hit areas. Restore uses the four return corners. | General Components → Window controls. Review the temporary top-edge Restore treatment and disabled return. Client headers remain app-owned. |
| Files categories and Apps | Current All files, Bin, Overview, Recents, Shared, Favourite, search, view switcher, Installed and All Apps exports. Space roots reuse drive art. | Files sidebar and Apps Installed. Need Spaces and individual location artwork. Keep installed app identities. |
| File types | Folder, MP3, PDF and ZIP exports, thumbnails and system MIME fallback | File Favourite. Need plain text, Markdown, video, other common document types and generic fallback. |
| Preview and file navigation | Current Info, Favourite, plus, minus and expand exports. Unicode previous, next, up, close, clear and external arrows. | Image quick view → Copy & Share Links, Slider and Back arrow button. The arrow and x layers lack standalone export settings. Need matching normal, hover and disabled states. |
| Sidebar and Arlo | Existing chat back and attachment exports, text plus/minus for collapse, Arlo portrait and text commands | Sidebar and dock. Confirm collapse and history affordances. Keep zoom art specific to zoom. |
| Dock and sub-docks | Approved raster illustrations and Space thumbnails, divider and create SVGs, native running dots and return strip | Dock + app icons. Review return, insert and running states. Inkpad retains the agreed menu-mark placeholder. |
| System dialogs, notifications and lock | Qt menus, platform dialogs and mako use theme or sender artwork. Lock submit and Caps Lock are drawn in Cairo. | Confirm dialog severity and notification fallback symbols. Need reviewed lock glyphs before changing the authenticated surface. |

Review the bar at 150% with empty, low, half, partial, near-full, full, charging and missing readings. Keep the percentage in the accessibility label. The private sheet contains simulated data only. Do not publish device names, personal files or source frames.
