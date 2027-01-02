# Settings in KWin Home

Open **Settings** from the dock or the Spaces menu. The window chooses a single column on narrow screens. The two views share one selector. Use the arrow keys with a view focused, or Ctrl+F to search. Escape clears the search and returns to the previous position. Drag a section heading to Overview or press Shift+O on a focused heading. Drag its Overview card to the Bin or press Delete to remove just that placement.

- The Settings appearance and Overview layout are personal window preferences. Auto follows the shell. A solid surface is used without the compositor effect or with reduced transparency.
- Displays reports the approved panel and its scale. Brightness, volume, output, radio power and connected devices use the same controls as Quick Settings. Other networks and device management open that panel. Display configuration stays with #125.
- Trackpad reads and changes the shared next-login preference. Clock, dock size and Reduce motion use the existing desktop preferences. Profile and About are informational.
- Screensaver previews the selected artwork. Open **Hot Corners and display sleep** in All settings for the full choices. Lock screen shares its timers. If a save has yet to take effect, the warning and Retry reflect the active deadlines.

Settings starts reading devices as soon as you open it. It waits up to 160 ms for Overview readings before showing the window. If a device takes longer, its switch keeps its place and appears at the confirmed position when ready. Only a change requested on the switch itself can animate it. Reopening checks the device again, without saving hardware state to disk.

## Isolated verification

Run from the repository, with a disposable Wayland parent and no personal profile. The first check uses simulated controls and injected timer delivery failures. The second opens every section, checks reduced motion, keyboard navigation, fullscreen and Fold. The third holds back only simulated audio for 600 ms. It samples the visible Overview with Wi-Fi ready, sound pending and its slot reserved, then checks the confirmed thumb in that same position. It covers cold and cached reads, a deliberate Wi-Fi toggle, a rejected click and a separate external change. The recordings and captures are for private review only.

```sh
login=$(nix build --no-link --print-out-paths .#kwin-login)
evidence=$(mktemp -d)
SPACES_RECORD_UI=1 "$login/libexec/check-kwin-login" --settings "$evidence/flow"
"$login/libexec/check-kwin-login" --settings-cards "$evidence/cards"
"$login/libexec/check-kwin-login" --settings-switches "$evidence/switches"
```
