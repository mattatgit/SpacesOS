# Up Next on personal Home

Choose **Spaces → Settings → Add Up Next**. Use the same menu to remove it. The widget only runs in personal KWin Home. It starts with one row. The layout button beside the filter offers a second row, a permanent header, movement, removal and **Widget at rest**. The opacity and icon saturation controls are independent. High contrast and reduced transparency keep the face opaque.

The header sits outside the card area. It appears below at the top edge or when a Clock is immediately above and there is room below. Drag the header to snap to the same 160 px cells and 24 px gaps as Clock. A full row spans six cells (1080 px) and shows four issues. On smaller or crowded desktops the widget fits fewer columns. The saved position and row preference survive temporary constraints.

- Click bare wallpaper and press Tab through any Clocks to focus Up Next. Tab between controls, use Left or Right to page and Ctrl+F or / to search. Escape closes the current interaction.
- With the widget focused, press M, use the arrow keys and press Enter to move. Escape cancels. Delete or Backspace during a move removes the widget.
- A card opens its canonical GitHub URL. Hover or focus the card for Ask and Favourite. The original title remains in the tooltip and accessible name. Ask copies a short request and URL to the clipboard. Its arrow offers five recipients and Copy link. It cannot send the request.
- Backlog means zero comments. All open includes discussions. Saved shows open favourites. Toggle Saved again to return to the previous scope, search, filters and page. A number with or without # is an exact match.

## Data and scope

The optional reader makes anonymous HTTPS GET requests to the public SpacesOS issues endpoint on activation and every ten minutes while visible. Use the SpacesOS button to refresh manually. No sign-in, API tokens, repository writes or issue body storage. Only complete paginated snapshots replace the per-user cache. A failure keeps the last snapshot and reports offline or rate limited. New results wait while a card or menu is being used. Preferences and saved numbers use the existing navigation settings.

Unlike the study, titles come from GitHub with repeated routing prefixes shortened. The category on a card and the suggested recipient use labels and title cues. Unknown recipients open the chooser. Status uses recognised GitHub labels, otherwise Open or No comments. Suggested places uncommented issues first, newest issue number first in each group. The issue mark and actions are native glyphs. Artwork comes from the existing dock catalogue. Paging uses a short slide and supports horizontal wheel input. No simulated desktop, private study assets, manual width setting or new system Settings panel is included.

## Verification

Run from the repository. The first two checks are offline. The last one opts into live public GitHub reads inside two disposable KWin logins. Keep the evidence private. It requires at least one open issue without comments and enough issues to page.

```sh
(cd session && python3 -B -m unittest test_up_next)
nix develop --command env QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software scripts/dock test
login=$(nix build --no-link --print-out-paths .#kwin-login)
evidence=$(mktemp -d)
SPACES_RECORD_UI=1 "$login/libexec/check-kwin-login" --up-next "$evidence/review"
```
