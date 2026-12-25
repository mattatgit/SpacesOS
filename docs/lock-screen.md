# Locking the everyday Spaces desktop

Press **Super+L** or choose **Spaces → Settings → Lock Screen**. Type your login password and press **Return** or click the arrow. **Tab** and **Shift+Tab** switch focus between the field and arrow. **Escape** clears the field and leaves the desktop locked. The focused field has a blinking caret, steady with reduced motion. A small symbol inside the field indicates Caps Lock. A wrong password clears the field and shakes it once for 260 ms. Type again immediately to retry. With `SPACES_REDUCED_MOTION=1`, the outline briefly changes colour instead. The desktop keeps its active keyboard layout. If authentication is unavailable, wait a moment and try again.

## Preview and checks

From the repository root, run `nix run .#lock-preview` in GNOME or a development shell. Open the six PNGs in the new `lock-preview.*` directory. The samples show the resting field, checking, the first leftward movement, a service error, reduced motion and Caps Lock. They use the same drawing code as the locker, a fictional account and fixed time at 1920 × 1200 with 150% scaling. This command does no authentication, accepts no input and never connects to the compositor. The nested desktop does not run the lock service.

Run `nix build --no-link -L .#lockCheck` for a separate headless labwc check. The painter check reuses a Cairo context at 100%, 150% and 200% and compares twelve draws, empty-field Tab focus, typing, clearing, a minute change and each shake position. The Nix build supplies a disposable GTK text buffer, two virtual outputs, a temporary pam_matrix database via libpam-wrapper and an isolated bus. It exercises consecutive rejections, typing during the shake, reduced motion, service failure, pointer submission, focus restoration, output re-enabling, abandoned locks, timeout controls and an accelerated idle trigger. Only the test uses synthetic authentication. Its power command records a request and its sleep watcher is a stand-in.

## Physical check with the desktop owner

1. Save other work and choose a convenient time for a fresh **Spaces OS** login. Confirm the selected revision in About Spaces. Use a disposable document at 150% and leave a few words unsaved.
2. Lock with **Super+L**. Verify the current wallpaper, date, account and masked input. Check that no line appears after a clock change or when tabbing to the arrow with an empty field. Try Caps Lock, Escape and one incorrect attempt. Only the field and arrow should move together. Enter the correct password privately and click the arrow. Type again to check the original Space, focus and unsaved text.
3. Repeat from Settings and unlock with Return. Check an external display attached during lock. Check the idle timeout and a logind lock request.
4. Choose Sleep and check the first frame on wake. Repeat with lid sleep if enabled. Verify that no application, notification or desktop content appears before successful authentication. A real password, logind, hardware scan-out and sleep cannot be verified by the headless test.

## Local controls for #33

Run these commands in the real Spaces login. Values are decimal seconds. Success prints the accepted value or `locked`. A rejected request exits nonzero.

| Command | Result |
| --- | --- |
| `spaces-control idle-timeout` | Current inactivity limit, initially 600 seconds |
| `spaces-control idle-timeout 900` | Set 60–3600 seconds, persisted in the SpacesOS configuration directory. Use 600 to restore the default |
| `spaces-control idle-state` | Current timeout, setting revision and seconds left in the display request |
| `spaces-control keep-awake cancel` | End a temporary display request |
| `spaces-control lock` | Lock now and wait for compositor acknowledgement |
| `spaces-control keep-awake 300` | Request display power on for 1–14400 seconds, once immediately and then every 15 seconds |

Keep-awake uses the output power protocol and expires on the boot clock, including time asleep. It does not simulate input or inhibit suspend or idle detection. Locking cancels it and a locked desktop rejects it. A timeout change only replaces the inactivity timer. The independent logind watcher stays connected. The private per-display socket has no credential or unlock operation.

## Implementation and recovery

The login uses the pinned swaylock with a Spaces face and the existing NixOS `swaylock` PAM service. The Wayland session lock belongs to labwc. Its opaque backing covers each output immediately, including while the locker starts or recovers. Only successful PAM authentication releases the lock. The upstream signal unlock is disabled. Quickshell and Arlo never receive the password. Locking does not restart applications.

The build blurs and dims the two approved wallpaper assets. Only the saved Home or Ithos selection can choose an image. Missing assets and unknown IDs use solid charcoal. For a solid background create an empty file named `reduce-transparency` alongside `navigation.ini` in the SpacesOS configuration directory, or set `SPACES_REDUCED_TRANSPARENCY=1` before login. The avatar uses the local AccountsService icon when readable. A neutral silhouette covers missing images. The resting layout ends at the password field. The locker does not query the network or battery.

The manual Sleep command requires lock acknowledgement before requesting suspend. The logind lock and before-sleep hooks use the same request under swayidle's delay inhibitor, subject to logind's delay limit. A failed watcher locks before replacement. A disconnected locker leaves opaque compositor surfaces and the supervisor tries a replacement. Repeated rendering failure falls back to the original ring with the same PAM check. If no secure locker can start, the session ends. This last resort can lose unsaved work.

For recovery, select GNOME at the next login and use `spaces-everyday rollback`, then `spaces-everyday status` to verify the next selection. See [installation and recovery](daily-session.md#install-update-and-recover). No new PAM policy or GDM entry is needed on the integrated host.

## Standalone KWin

The candidate in #36 and #37 starts KWin with `--no-lockscreen`. Its pinned KWin 6.8.4 uses KScreenLocker and a private greeter connection in `WaylandServer::initScreenLocker`. It does not expose labwc's ext-session-lock path. Reuse the wallpaper assets, typography, layout and feedback states in a KScreenLocker greeter once that integration is available. Verify its own PAM, output protection, crash handling and sleep path before considering a login switch. The candidate remains separate.
