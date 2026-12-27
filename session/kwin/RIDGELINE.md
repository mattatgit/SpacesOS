# Ridgeline in KWin Home

Open **Spaces → Settings → Screensaver**. Choose **Range**, **Pulse** or **Drift**. The check mark follows the choice. Select **Preview** to start immediately. Select **Off** to disable both preview and automatic playback. The initial choice is Off. A saved choice survives signing out.

Move the pointer, click, scroll or press a key to return to the previous app. The first F11 dismisses the artwork. A second, separate F11 takes a Home screenshot. Once locked, use the normal password screen.

## Ownership and timing

- The login package contains [Moyo at 7b3eef2](https://github.com/mattatgit/Moyo/tree/7b3eef2e8a4dff322f90549d9bdfc73c16000f5a). At runtime the compositor starts its installed `bin/still --fullscreen --artwork ridgeline --study NAME --fps 30` with NAME restricted to `range`, `pulse` or `drift`. No checkout, network, build, desktop file or background player is needed. The renderer uses the supplied Vulkan defaults.
- The preference is a single choice at `$XDG_CONFIG_HOME/SpacesOS/screensaver` (default config directory `~/.config`). The shell can send choices and preview requests to the supervisor. The compositor receives initial configuration, including the packaged executable and original Home identity, on an inherited private socket. No shell request supplies executable paths, arguments or timing.
- KWin monitors 120 seconds of inactivity independently of KScreenLocker. The plugin requires the original active Home, one internal panel at 150%, display power, no idle inhibitor, an unlocked session and the existing five-minute locker timer. A missing timer, including during legacy inhibition, suppresses playback. A changed output layout or desktop invalidates the binding for that login. The original lock deadline wins even during startup. No synthetic activity, unlock call, grace period or lock inhibitor is added.
- The compositor tracks one child by process identity, excludes its window from switching and hides the shell and pointer while it covers the panel. A wake filter runs before Home capture and app dispatch. It consumes the matching releases and a scroll tail. Focus returns only to a surviving window on the original desktop. Lock, loss of the session, power-off, output change and logout interrupt playback without waiting for the player. KScreenLocker owns concealment and password entry throughout lock and resume.
- A missing binary, launch failure, unavailable driver, early exit or six-second mapping timeout leaves the usual lock path intact. Automated activation waits for another idle cycle. Manual preview remains available. Choose Off to roll back the preference. The plugin and player are confined to the KWin login package.

## Isolated reproduction

Use a machine with the GPU and Wayland test prerequisites from [the login guide](LOGIN.md). The checks create a disposable Home, private session bus and headless Wayland parent. They never authenticate, request host suspend or use the installed display. Keep their output private. Allow at least five minutes each for the clock and performance checks.

```sh
set -eu
umask 077
login=$(nix build --no-link --print-out-paths .#kwin-login)
checks=$(mktemp -d)
for mode in saver saver-activity saver-frames saver-speed saver-power saver-output \
            saver-sleep saver-failure saver-lock saver-deadline saver-logout
do
    "$login/libexec/check-kwin-login" "--$mode" "$checks/$mode"
done
```

The guest alone can shorten idle for repeated input tests, hold the four-second reference frames or request a 94-second benchmark. The deadline check uses the production timers. To inspect the lock transition, set `SPACES_RECORD_UI=1` on the isolated `--saver-lock` check and use a fresh evidence directory.

## Review measurements

Framework GPU, Mesa RADV, private KWin at 2880 × 1920 and 150%. The three four-second captures matched the [pinned native frames](https://github.com/mattatgit/Moyo/tree/7b3eef2e8a4dff322f90549d9bdfc73c16000f5a/docs/ridgeline/native) with zero mean absolute pixel error. Compare with `magick compare -metric MAE` using the full-size images.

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
2. Start with a document focused. Try physical touchpad movement, a click, scrolling and F11 on separate idle cycles. Check the document and screenshot folder after each dismissal.
3. Leave one cycle untouched until password lock, then check actual authentication and focus on return. Repeat with manual lock, panel blanking, lid sleep and resume. Watch for any desktop frame before authentication.
4. Confirm the selection after a fresh login. Return to Off and verify normal lock. Keep the existing recovery and fallback logins available.
