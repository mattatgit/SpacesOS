# Password lock in KWin Home

Review for [#70](https://github.com/mattatgit/SpacesOS/issues/70), based on `f2d8f98`. This is an isolated candidate. No system activation, sign-out or hardware trial is part of this review.

## What to expect

- Pick a study in **Spaces → Settings → Screensaver**. After two minutes without input, Moyo alone covers Home. Wake input still belongs to the [existing player](RIDGELINE.md). At five minutes from the original input, KScreenLocker takes over. Manual lock and resume go directly to the protected screen.
- The protected wallpaper starts with an opaque backing and the four-second packaged still. Range and Drift blend to the live renderer over 320 ms. Manual lock uses seed 2971 for [Range II · Atmosphere 04](../../moyo/docs/ridgeline/atmosphere/) and 32 for Drift. Pulse stays on its protected still. At handover from Moyo the lock uses the running seed and an estimate of playing time from first mapping. The unlocked player stops. Its frame clock caps long stalls, so a brief change of pose or landscape while blending from the still remains possible. Off keeps the Spaces image selected at login.
- Click or tap anywhere to reveal the editor, or type straight away. Return submits. Escape clears the entry and restores the portrait while staying locked. An incorrect password clears the field and moves the card once. The password editor makes an assertive accessibility announcement independently of the visual feedback. There is no visible error caption or red outline. The native delay blocks further edits until a fresh secret prompt. Caps Lock has a separate hint.
- Reduce Motion holds the unlocked study at four seconds, removes the crossfade and suppresses the shake. A neutral field edge appears for 450 ms without moving the card. Reduced transparency makes the card opaque. The clock uses the shell's 12/24-hour setting. The battery appears only when an internal battery is reported.

## Boundaries

The [private shell theme](lock/LockScreen.qml) runs in KScreenLocker. KWin still owns input and concealment. The password goes directly from one masked editor to the active native prompt. No password or deferred response is kept in the desktop shell. The compositor publishes a small permission file containing only a fixed study, a seed and a monotonic timestamp in its private runtime configuration. It withdraws that permission on power off, unlock, session loss or output refusal. The greeter owns a separate windowless [Moyo worker](motion/frames.rs), with no display or bus connection. The worker renders into one bounded anonymous memory slot at 1280 pixels wide. Only one frame may be pending. A failure, timeout or missing plugin leaves the still available. The card and editor never wait for the worker. No frame or client from the unlocked desktop crosses this boundary. It obtains the account name and portrait from its existing native account context. Missing artwork leaves a black background. The card samples only the protected wallpaper for blur.

The Escape release exception is keyed to the Spaces card. The built-in fallback ignores the empty prompt notification sent during authenticator reset. It keeps its synchronous answer to the live request. The prompt ordering and immediate-lock patches still apply. GDM, login policy, PAM, recovery, the original idle deadline and the separate corner study are unchanged.

## Reproduce in isolation

Use the [login check prerequisites](LOGIN.md#reproduce-in-isolation). Captures can contain account imagery. Keep them outside the repository and private to the reviewer. The headless checks use a disposable Home and a private Wayland parent. They never submit a password.

```sh
set -eu
umask 077
login=$(nix build --no-link --print-out-paths .#kwin-login)
checks=$(mktemp -d)
for mode in lock-intent lock-range-sleep lock-drift-sleep lock-range lock-pulse lock-drift lock-off lock-reduced lock-missing \
            lock-wake-click lock-wake-key lock-wake-slide \
            lock-wake-dark-click lock-wake-dark-key \
            saver-power saver-activity saver-caret saver-failure saver-deadline
do
    "$login/libexec/check-kwin-login" "--$mode" "$checks/$mode"
done
for mode in saver-lock saver-sleep lock-range-sleep lock-drift-sleep
do
    SPACES_RECORD_UI=1 "$login/libexec/check-kwin-login" "--$mode" "$checks/$mode"
done
```

The card checks use a 2880 × 1920 virtual panel at 150%. The live checks sample worker completions, CPU and resident memory, independently of final display presentation. They compare fixed pixels, reveal, Caps Lock and dismissal, then check that each fresh edit draws one mask. Both live studies also cycle panel power while locked, terminate the recovered renderer and verify input on the fallback. The deadline check waits the full five minutes. Review the short recordings from the last unlocked landscape through the protected card.

### Revealing the field

Shift alone reveals the focused field. A bare Space reveals it and consumes repeats until release. A subsequent Space is literal, even at the start. Direct typing and composed edits stay in the same masked editor. Escape clears and conceals. After a short settling interval, two moves covering 10 logical pixels from an origin reveal the field. Stationary clicks work immediately. A jump over 96 logical pixels starts a new origin.

The isolated intent check samples only synthetic field pixels, including the empty caret on both halves of a blink. The guest authentication checks exercise a capital first character and the automatic return check uses a literal leading space. To exercise preedit, commit, masking and Escape without a display or account, run this from the checkout:

```sh
nix build --no-link --impure --expr 'import ./tests/kwin-lock/compose.nix { pkgs = (builtins.getFlake ("path:" + toString ./.)).inputs.nixpkgs.legacyPackages.x86_64-linux; }'
```

### First action after panel return

Each `lock-wake-*` run locks with Drift and observes the nested output’s power events. After three seconds off, the first three cases turn the panel on automatically. The last two wake it with a separate click or key. A dark-panel action must leave the field hidden. On the first visible trace of the centred hint, send one new action. A click (stationary or after a short slide) must reveal a focused empty field. A first edit must produce one immediate mask. Escape must dismiss it, and fresh input must start again at one mask. The check saves only single-dot and six-dot field details.

A disposable theme copy reports relative times for view visibility, activation, editor focus, prompt readiness, reveal, the start of the field fade and its first frame swap. The parent independently checks the pixels of the settled field. The probe never observes text or key values and does not run in the installed greeter. A virtual frame swap cannot establish when a physical panel is readable.

If SpacesOS Architect releases the pause, the proposed next observation is **one supervised panel cycle only**. Use manual Drift lock and a timed three-second return. Once the protected hint is visible, make one stationary physical click. Report whether the empty field appears, immediately or after a delay. Keep unlock private and stop the trial there. Leave lid, idle timing, Off and virtual-console checks separate.

### Guest authentication

These KVM tests use a disposable guest account, synthetic editor and virtual keyboard. Only the guest receives a temporary password.

```sh
nix build --no-link -L --impure --expr 'import ./tests/kwin-lock { manual = true; spaces = builtins.getFlake ("path:" + toString ./.); }'
nix build --no-link -L --impure --expr 'import ./tests/kwin-lock { resume = true; spaces = builtins.getFlake ("path:" + toString ./.); }'
nix build --no-link -L --impure --expr 'import ./tests/kwin-lock { manual = true; landscape = "range"; spaces = builtins.getFlake ("path:" + toString ./.); }'
nix build --no-link -L --impure --expr 'import ./tests/kwin-lock { firstEdit = "range"; spaces = builtins.getFlake ("path:" + toString ./.); }'
nix build --no-link -L --impure --expr 'import ./tests/kwin-lock { firstEdit = "off"; spaces = builtins.getFlake ("path:" + toString ./.); }'
```

Use `"drift"` in place of `"range"` in both live tests to check the second scene independently. Manual lock covers direct password entry after Escape, rejection, typing during the confirmed worker delay, recovery, movement and settling of the rejection feedback, reduced motion, native fallback and a stock control. The resume test simulates sleep notifications. The Off test sends two distinct edits without a focus click on return from automatic lock.

The original [virtual console test](RECOVERY.md) remains separate. Both the base and the new build authenticated but missed the subsequent editor change after a virtual terminal switch. This is a separate focus investigation. Keep that check open. Guest samples cannot establish physical scanout, battery reporting, touch input, panel power, lid wake or real-account behaviour.
