# Ridgeline in KWin Home

Open **Spaces → Settings → Screensaver**. Choose **Range**, **Pulse** or **Drift**. The check mark follows the choice. Select **Preview** to start immediately. Select **Off** to disable both preview and automatic playback. The initial choice is Off. A saved choice survives signing out.

Range plays [Range II · Atmosphere 04](../../moyo/docs/ridgeline/atmosphere/). Existing `range` selections take effect on launch without migration. Each live run chooses a fresh seed. Reduce Motion and the protected Range still use seed 2971 at four seconds.

Move the pointer, click, scroll or press a key to return to the previous app. The first F11 dismisses the artwork. A second, separate F11 takes a Home screenshot. At lock, the [protected password screen](LOCK.md) takes over with its own Range II or Drift renderer, or a still for Pulse. With Reduce Motion enabled the player also holds that frame.

## Hot Corners

All four corners start disabled. With a study selected, move the pointer into an enabled corner and stay there for 300 ms to start the same playback as Preview. The target is the outermost 4 × 4 logical pixels. Leaving early, clicking, dragging or opening a menu cancels the visit. After dismissal, leave the corner and return to start again. Off suspends all corners and keeps the saved selection. The two-minute artwork, five-minute lock and one-minute locked display deadlines are unchanged.

### Interface for the upcoming Settings control

Use the existing [Screensaver helper](screensaver.py) from the same Home session as Preview. The current menu stays unchanged. Pass separate arguments and read one line of canonical names in display order. The four names are `top-left`, `top-right`, `bottom-left` and `bottom-right`.

| Arguments | Result |
| --- | --- |
| `corners` | Read the saved set, including while Off. An empty set prints `none`. |
| `corners top-left bottom-right` | Replace the set with these two corners and apply it to this login. |
| `corners none` | Clear the set. |

Disable editing while the study is Off. The helper rejects writes in that state. It saves the full set atomically in the user’s local `SpacesOS/screensaver-corners` configuration file, separate from the artwork choice. Missing or invalid data enables nothing. The supervisor sends only the four selection bits to the compositor, both on login and after edits. The corners use the original approved panel. They register no KDE screen edges and create no shell surfaces.

## Ownership and timing

- The login package contains [the local Moyo player](../../moyo/). At runtime the compositor starts its installed `bin/still --fullscreen --artwork ridgeline --study NAME --fps 30` with NAME restricted to `range`, `pulse` or `drift`. No checkout, network, build, desktop file or background player is needed. The renderer uses the supplied Vulkan defaults.
- The preference is a single choice at `$XDG_CONFIG_HOME/SpacesOS/screensaver` (default config directory `~/.config`). The shell can send choices and preview requests to the supervisor. The compositor receives initial configuration, including the packaged executable and original Home identity, on an inherited private socket. No shell request supplies executable paths, arguments or timing.
- KWin monitors 120 seconds of inactivity independently of KScreenLocker. The plugin requires the original active Home, one internal panel at 150%, display power, no idle inhibitor, an unlocked session and the existing five-minute locker timer. A missing timer, including during legacy inhibition, suppresses playback. A changed output layout or desktop invalidates the binding for that login. The original lock deadline wins even during startup. No synthetic activity, unlock call, grace period or lock inhibitor is added.
- The compositor tracks one child by process identity, excludes its window from switching and hides the shell and pointer while it covers the panel. A wake filter runs before Home capture and app dispatch. It consumes the matching releases and a scroll tail. Focus returns only to a surviving window on the original desktop. Lock, loss of the session, power-off, output change and logout interrupt playback without waiting for the player. KScreenLocker owns concealment and password entry throughout lock and resume.
- A missing binary, launch failure, unavailable driver, early exit or six-second mapping timeout leaves the usual lock path intact. Automated activation waits for another idle cycle. Manual preview remains available. Choose Off to roll back the preference. The plugin and player are confined to the KWin login package.

### Returning from sleep

KWin can report a display refresh even when it retains the panel. Each refresh stops playback and invalidates pending F11 frames. The [shared Home check](homebinding.h) retains approval only for the original logical output and backend, connector, nonempty output ID, geometry, native mode size, transform, 150% scale and sole Home desktop. A change or loss of identity revokes approval for that login. Nothing rebinds by name. Power, session and lock checks still apply on every use. The existing Home guard can lock on a refresh. Unlocking does not launch a queued Preview. The compositor compares its interruption time with the time the Preview request was issued, before either socket queue.

### Sliding into a click

The contact that wakes Ridgeline can begin with one finger resting on the trackpad. KWin can cancel that hold into motion or a click after the player has already gone. A normal finger lift ends the hold. A cancelled hold can continue on its original device. The 500 ms limit still runs from the original wake, including time spent holding still.

For a short slide, the compositor measures the whole path, including the first relative movement. It joins successive movements at most 110 ms apart, up to 32 logical pixels and 500 ms overall. Only the first press or scroll from that device within 220 ms of the last movement can finish the gesture. A consumed press owns its release. A pause, longer travel, a different device or a key breaks the association. These limits are provisional. No global input delay is applied. Lock and session changes clear the gesture.

## Isolated reproduction

Use a machine with the GPU and Wayland test prerequisites from [the login guide](LOGIN.md). The checks create a disposable Home, private session bus and headless Wayland parent. They never authenticate, request host suspend or use the installed display. Keep their output private. Allow at least five minutes each for the clock and performance checks.

```sh
set -eu
umask 077
login=$(nix build --no-link --print-out-paths .#kwin-login)
checks=$(mktemp -d)
for mode in saver-corners saver-corners-menu saver-corners-guards saver-corners-auto \
            saver saver-saved saver-activity saver-caret saver-frames saver-speed saver-power \
            saver-output saver-geometry saver-home saver-refresh saver-sleep \
            saver-failure saver-lock saver-deadline saver-logout capture-refresh
do
    "$login/libexec/check-kwin-login" "--$mode" "$checks/$mode"
done
```

`saver-corners` exercises each corner, combinations, press and drag cancellation, wake and re-entry. A second disposable login inherits only the two preference files. `saver-corners-menu` checks the unchanged corner pixels, first-click Spaces menu and open menu exclusion. `saver-corners-guards` covers inhibition, preference changes during a dwell, lock and protected wake. Allow about six minutes for `saver-corners-auto` to follow Drift through normal idle, automatic lock, display sleep and wake.

`saver-saved` starts with a saved Range preference and checks Preview, idle playback and Escape without reselecting the artwork. The guest alone can shorten idle for repeated input tests, hold the four-second reference frames or request a 94-second benchmark. The deadline check uses the production timers. To inspect the lock transition, set `SPACES_RECORD_UI=1` on the isolated `--saver-lock` check and use a fresh evidence directory.

The headless sleep check simulates sleep notifications and repeats the unchanged output configuration four times behind the native lock. Check the guest trace for both plugins reporting the same panel and Home. The caret check parks over line one of a temporary Notes document with the caret on line two. Check for stationary, before-exit and after-exit presses. For each, the first edit must stay on line two and the next deliberate click must allow an edit on line one. The [F11 checks](SCREENSHOTS.md) interrupt an actual pending encode.

The nested Wayland seat normally supplies absolute positions with zero delta. To check relative trackpad movement, use this separate test build. It first compares a KWin warp into a selected corner with relative motion across the same boundary. Its adapter then feeds fixed gestures through the private KWin input device and confirms whether the child was still running when the press arrived. The adapter is excluded from the login build.

```sh
probe=$(nix build --impure --no-link --print-out-paths --expr 'import ./tests/kwin-wake { spaces = builtins.getFlake ("path:" + toString ./.); }')
"$probe/libexec/check-kwin-login" --saver-caret "$(mktemp -d)/relative"
```

The [cases](../../tests/kwin-wake/gestures.py) exercise an initial delta, continuous slides either side of the old eight-pixel and 220 ms limits, hold cancellation before motion, a normal lift, a pause, retargeting and a path that doubles back. After cancellation at 490 ms, a press at 500 ms belongs to the wake gesture. A press at 501 ms reaches Notes. After a 1,200 ms hold, Notes receives the click with or without a further three pixels of movement.

The test copy of Notes checks that a click arrives as a complete press and release or that neither event arrives. The first edit identifies where the press landed. The probe then moves the caret back to line two so the next deliberate click must move it to line one.

Continue through guest password entry on an x86_64 Linux KVM builder with the separate VM test.

```sh
nix build --no-link -L --impure --expr 'import ./tests/kwin-lock { resume = true; spaces = builtins.getFlake ("path:" + toString ./.); }'
```

The VM has its own one-use account, graphics device and keyboard. Two VM-only plugin builds recognise its virtual connector in place of the internal panel. The installed login has no such exception. The test uses simulated sleep notifications, the packaged KWin and KScreenLocker, guest password authentication and the normal two-minute delay. It also changes the scale to 125% and back to 150% while locked. Both Preview and F11 must still refuse after a second unlock. This does not suspend the Framework or verify its physical panel or trackpad.

## Original review measurements

These figures cover the original Range artwork. See [Atmosphere 04](../../moyo/docs/ridgeline/atmosphere/) for current Range results.

Framework GPU, Mesa RADV, private KWin at 2880 × 1920 and 150%. The three four-second captures matched the [packaged native frames](../../moyo/docs/ridgeline/native/) with zero mean absolute pixel error. Compare with `magick compare -metric MAE` using the full-size images.

Each study ran for 94 seconds at 30 fps. Pairs below give **Spaces / standalone**. The p95 column is the highest reported five-second p95. Resource samples cover 90 seconds of the player only, in percent of one CPU core and graphics engine busy time. They exclude the cost of the compositor and do not measure battery life.

| Study | Highest p95 (ms) | Longest interval (ms) | CPU (%) | GPU (%) |
| --- | ---: | ---: | ---: | ---: |
| Range | 33.90 / 33.89 | 38.50 / 35.06 | 2.67 / 2.53 | 6.69 / 6.81 |
| Pulse | 33.74 / 33.88 | 35.20 / 36.39 | 2.38 / 2.48 | 7.30 / 7.31 |
| Drift | 33.95 / 33.96 | 34.89 / 36.15 | 2.41 / 2.44 | 4.71 / 4.67 |

The longest individual Range interval was 3.44 ms above the standalone run. No sustained slowdown appeared.

## Physical review after approval

No additional host service or PAM change is required. After the usual pinned KWin build is approved for a supervised trial, check one interaction at a time.

1. Confirm Off on a fresh profile. Preview each study and inspect the edges, chrome and pointer on the internal panel.
2. Put the caret on line two and park over line one. Dismiss with a stationary click, then repeat with tiny motion and a press. Type one letter after each wake, then click line one deliberately and type again. Try scrolling and F11 on separate cycles. Check for unintended edits and screenshots.
3. Leave one cycle untouched until password lock, then check authentication and focus on return. Repeat with manual lock, blanking, lid sleep and resume. Watch for any desktop frame before authentication. After unlocking, preview Drift, dismiss it and wait for a new idle cycle. F11 must wake without a file. A second F11 must create exactly one image.
4. Confirm the selection after a fresh login. Return to Off and verify normal lock. Keep the existing recovery and fallback logins available.
