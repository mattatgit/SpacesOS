# KWin Home review · #88 and #87

Use the PR head above #85 (`7423977`) for a disposable review. No session selection, host change, profile switch or recovery change is required. #62 remains paused. #80 wording, History and Sidebar work is separate.

## Independent changes

| Commit | Scope |
| --- | --- |
| `89c28c1` | Neutral Tab focus on both buttons. Cancel still receives initial focus. |
| `a7520f2` | Change the system menu page within the original popup grab. Both routes use the same Settings actions. |
| `2fa4bcb` | Shared read-only Home observation and catalogue matching for marks and actions. |
| `b3046e6` | Project running marks and temporary entries. Wormhole retains its receiver lifetime. |
| `67c3c91` | Per-app menus, pin editing, activation and normal close. |
| `7b2ba29` | Optional KWin shadow plugin, candidate wiring and visual study. |

Revert the window grouping follow-up before reverting the original window commands. Keep the observer while either marks or window actions are needed. The access and Home checks exercise the integrated experience.

## Window identity and commands

The foreground label cannot describe open windows behind another app. The observer now follows startup, add, remove and identity changes on one approved output and one original Home desktop. It ignores captions. Minimise keeps membership. A catalogue ID or unique class maps a window to a tile. Conflicts are omitted. Only installed entries can become pins.

Pin edits use the existing catalogue revision and Undo. A mark never selects a target. The menu and the compositor run the same window resolver against the catalogue IDs and class aliases. A short-lived script groups a fresh list of Home windows and checks the original window ID, PID, activity and raw identities again. It refuses a changed target or blocked group. A conflicting alias or an unidentified window in the same process also prevents Quit. Bring to Front prefers a visible, uppermost eligible window and can restore a minimised one. Quit requests a normal close of a single closeable window. It never retries, kills a process or answers a prompt. Multiple windows omit Quit. Blocked groups, receiver-only state and Studio's shell UI have no generic window commands. Existing app-owned presentation stays in place for ChatGPT and Wormhole.

## Shadow study

Breeze supplies the heavy decoration shadow to KWin. A bare toplevel can have none. At the other extreme a GTK client may include its own border and shadow in an oversized buffer. The version-pinned plugin replaces the compositor shadow only on eligible xdg toplevels. It adds no input surface. The window item carries eight cached image slices, with an empty centre and corner cutouts derived from the decoration. The outer layer has a 13 logical pixel Gaussian sigma and a 4 pixel drop. The contact layer uses 3.8 and 1.5. Active and inactive opacity multipliers are 1 and 0.76. The comparison uses a uniform 0.88. The active treatment keeps a quieter rear window visible when the front window overlaps it.

The scene graph carries moves and opacity. Size changes stretch the straight sections. There is no frame timer or wallpaper readback. Maximised, fullscreen and tiled frames suppress the added shadow. Layer surfaces, menus, lock UI and the session cards keep their own treatments. Where the client already paints outside its frame, preserve that buffer unmodified. Exact parity there needs a toolkit option to delegate the shadow, or cooperation from the client to stop drawing it. Arbitrary translucent silhouettes inside a client buffer cannot be inferred from geometry.

## Private reproduction

Run on a graphics-capable test machine with the repository's Nix settings. Each command creates its own isolated Home and virtual display at 150%. Never attach these captures to a public review.

```sh
login=$(nix build --no-link --print-out-paths .#kwin-login)
test "$(cat "$login/spaces-revision")" = "$(git rev-parse HEAD)" || exit 1
evidence=$(mktemp -d)
for check in home access tools wormhole ui look shadow-before shadow-uniform shadows; do
  "$login/libexec/check-kwin-login" "--$check" "$evidence/$check" || exit 1
done
SPACES_RECORD_UI=1 "$login/libexec/check-kwin-login" --tools "$evidence/recorded"
node session/kwin/test_home.js
QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software QT_SCALE_FACTOR=1.5 scripts/dock test
```

The confirmation check replaces power dispatch in a disposable copy. The Home check uses test entries, a real Console and browser, and a Notes instance that refuses the first close. The recorded drag check verifies the guest cursor location before one press. A jump in the parent display can leave the guest pointer at the old drag endpoint. A run where it never arrives is a failed input check.
