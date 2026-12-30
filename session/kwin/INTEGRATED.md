# Integrated KWin review · #68 and #70–73

This branch starts at the approved #69 revision `be3a9c5`. Use the **PR head** for the whole candidate. The five implementation commits can be reverted individually. The previous system generation and its KWin input remain the rollback path.

| Issue | Commit | Review |
| --- | --- | --- |
| #68 | `d736ccc` | In Home, download an ordinary HTML attachment in Firefox with Files closed. Check the first Recent tile on the shelf and in the manager. Select it once. Repeat with the same name, then cancel a third download. |
| #70 | `ebcb9c6` | The private greeter uses the saved Home or Ithos choice at login and already blurred, dimmed art. Unknown selections, failed image loads and reduced transparency give charcoal. The native password prompt and emergency fallback remain in charge. |
| #71 | `191fcb6` | The login menu offers Log out, Restart and Shut down. Try **Cancel** and Escape only during a visual review. The initial keyboard target is Cancel. Tab changes target. A held key cannot confirm by repeating. |
| #72 | `191e9ee` | Toggle Arlo slowly and quickly, dismiss with an outside click and Escape, then type in the same editor. Check the top and bottom of the display throughout. |
| #73 | `51b3404` | Approach and dwell at the top left several times. Expect no glow or overview. The Spaces mark opens on the first click. |

## Boundaries

The browser decides whether a link is a download or a request for a chooser. The shell observes completed Firefox and Chromium-style sibling renames in the configured personal Downloads directory. It does not intercept portals, alter profiles or scan history. A readable, nonempty regular file must be inside the supported Home tree. A custom destination outside that tree, browser prompts, explicit Save As, direct writes with no completion event and downloads while the shell is offline need separate handling. Only standard Firefox was exercised end to end. Signed-in ChatGPT and the installed desktop wrapper remain application checks.

My Devices **Save** requests a free name, uses the existing atomic no-overwrite writer and records the successful result. Receiving alone does nothing. **Save as…** keeps the chooser. Validate the live service separately. Inkpad needs a client change for first save, inline naming, rename and safe unsaved edits. Wormhole, screenshots and exports should supply explicit completion events. Desktop contents stay on disk.

The confirmation has no timer. A deliberate action rechecks the supervised, unlocked Home. Power requests check logind permission and inhibitors before asking windows to close and again before dispatch. Ordinary windows receive a polite close request. An existing dialog, uncloseable window or client still open after the short grace period stops the request. Save or finish with the app, then start a fresh request. A refusal can leave other apps already closed. There is no delayed retry or forced exit. Log out uses the supervisor marker. Power requests use interactive logind authorization. No power action is available in a nested session.

## Reproduce without deploying

Use a clean checkout with Nix flakes, Firefox and the [KWin test prerequisites](LOGIN.md). The tests use disposable outputs, accounts and data. Keep all evidence private.

```sh
login=$(nix build --no-link --print-out-paths .#kwin-login)
test "$(cat "$login/spaces-revision")" = "$(git rev-parse HEAD)"
"$login/libexec/check-kwin-login"
"$login/libexec/check-kwin-login" --downloads
evidence=$(mktemp -d)
for check in confirmations corner arlo-panel dock shell surfaces display icons; do
  scripts/spaces-kwin "--check-$check" "$evidence/$check" || exit 1
done
QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software QT_SCALE_FACTOR=1.5 scripts/dock test
nix build --no-link --impure --expr 'import ./tests/kwin-lock { spaces = builtins.getFlake ("git+file:" + toString ./.); }'
```

The download test uses a loopback attachment link, private MIME registration and a disposable copy of the QML with view probes. It exercises the tile activation handler and checks the HTML rendered in Firefox. The confirmation fixture substitutes a counter for dispatch. The separate supervisor test verifies a real GTK close refusal and clean guest logout. Logind actions are tested with doubles only.

## Local Install

After review and coordination, pin **only the existing KWin input** to the exact candidate SHA. Verify the package identity and build the generation without activation first. Keep #69, the recovery generation, labwc and GNOME available. There is no new host module, browser policy or recovery setup. Coordinate activation and the next login separately. Never use a sample power confirmation as an installation check.
