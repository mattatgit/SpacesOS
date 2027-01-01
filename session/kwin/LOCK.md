# Password lock in KWin Home

Review for [#70](https://github.com/mattatgit/SpacesOS/issues/70), based on `0a57924` with Range II `366614e` and Drift `0647cf8`. This is an isolated candidate. No system activation, sign-out or hardware trial is part of this review.

## What to expect

- Pick a study in **Spaces → Settings → Screensaver**. After two minutes without input, Moyo alone covers Home. Wake input still belongs to the [existing player](RIDGELINE.md). At five minutes from the original input, KScreenLocker takes over. Manual lock and resume go directly to the protected screen.
- Once KScreenLocker confirms a lock, the approved internal panel turns off after another 60 seconds of inactivity. This applies to manual lock too. The computer and jobs continue running. Wake with a key or click. The wake gesture stays out of the password field. The next deliberate edit works immediately. Leaving the screen locked starts another interval.
- Range II or Drift fades in over Home once, over 600 ms with a sinusoidal ease in and out. Preview and idle share the same path. Any lock immediately conceals the desktop, even during entry. Reduced motion goes straight to the still.
- At handover from either moving landscape the protected renderer continues the selected landscape without an entrance animation. A fresh manual lock uses seed 2971 for Range II or 32 for Drift and starts at the four-second [reference](../../moyo/docs/ridgeline/atmosphere/). A long stall in the unlocked player can still produce a difference in phase because the player caps time steps. Pulse retains its protected still. Off keeps the Spaces image selected at login.
- Click or tap anywhere to reveal the editor, or type straight away. Return submits. Escape clears the entry and restores the portrait while staying locked. An incorrect password clears the field and moves the card once. The password editor makes an assertive accessibility announcement independently of the visual feedback. There is no visible error caption or red outline. The native delay blocks further edits until a fresh secret prompt. Caps Lock has a separate hint.
- Reduce Motion holds the unlocked study at four seconds, removes the crossfade and suppresses the shake. A neutral field edge appears for 450 ms without moving the card. Reduced transparency makes the card opaque. The clock uses the shell's 12/24-hour setting. The battery appears only when an internal battery is reported.

## Boundaries

The [private shell theme](lock/LockScreen.qml) runs in KScreenLocker. KWin still owns input and concealment. The password goes directly from one masked editor to the active native prompt. No password or deferred response is kept in the desktop shell. A private file describes the study, seed and monotonic start time. Only an active compositor-held Linux file lock on that inode grants permission. Closing the descriptor withdraws it even when the directory cannot be written. The greeter checks before requests and again at completion. Unlock clears the handover even if the original player has already exited.

The [frame pump](motion/framepump.h) uses an independent windowless Moyo process with no display or bus connection, one bounded anonymous slot 1280 pixels wide and one request outstanding. While the study is visible KWin prepares artwork at 10 fps for unexpected locks and 30 fps approaching the idle deadline. It only displays these independently generated images after locking. It never copies a desktop surface or accepts frames from the unlocked player. The initial decoration has no input and is removed at the first greeter window. For up to 1.2 seconds the compositor also publishes the latest protected frame through an asynchronous atomic replacement in the private runtime directory. The greeter requires the same live grant, matching parameters and a frame no older than 200 ms. It replaces that image with its own renderer's output as soon as ready. A missing or late image falls back to the opaque backing or packaged still. Neither authentication nor concealment depends on a worker completing.

The card obtains the account name and portrait from its existing native account context. Missing artwork leaves a black background. The card samples only the protected wallpaper for blur.

The Escape release exception is keyed to the Spaces card. The built-in fallback ignores the empty prompt notification sent during authenticator reset. It keeps its synchronous answer to the live request. The prompt ordering and immediate-lock patches still apply. GDM, login policy, PAM, recovery, the original idle deadline and the separate corner study are unchanged.

## Locked display sleep

[LockedPanel](saver/lockedpanel.h) runs in the KWin login plugin. Its single policy input is a duration, currently supplied as `60s` at construction in [Saver](saver/saver.cpp). A future Settings control can supply this value independently of both unlocked deadlines. No artwork setting, greeter theme, shell timer or worker is required for the deadline.

The interval starts on the compositor’s confirmed lock edge. Input resets it, while painting, clock updates and simulated idle notifications do not. At expiry, the plugin checks the original panel and Home, session, lock, display power capability and inhibitors. An inhibitor defers sleep for another interval. Unlock, suspend, inactive session, output change and loss of the configuration channel cancel pending work. Revalidation can arm a new interval only on a matching, awake, securely locked Home. The timer never requests wake or system suspend.

KWin applies its own display power transition, including the brief native turn-off delay. Its DPMS input filter consumes the waking press. The plugin pairs the press with repeats and release to keep them out of the editor without blocking the next key. The existing power guard withdraws the artwork grant and retires rendering. After wake, a fresh grant is necessary for motion. Off, Pulse, Reduce Motion and fallback stills use the same timer. The independent display recovery work is excluded.

## Reproduce in isolation

Use the [login check prerequisites](LOGIN.md#reproduce-in-isolation). Captures can contain account imagery. Keep them outside the repository and private to the reviewer. The headless checks use a disposable Home and a private Wayland parent. They never submit a password.

```sh
set -eu
umask 077
login=$(nix build --no-link --print-out-paths .#kwin-login)
checks=$(mktemp -d)
for mode in lock-intent lock-range-fade lock-drift-fade lock-range-sleep lock-drift-sleep lock-range lock-pulse lock-drift lock-off lock-reduced lock-missing \
            lock-wake-click lock-wake-key lock-wake-slide \
            lock-wake-dark-click lock-wake-dark-key \
            saver-power saver-activity saver-caret saver-failure saver-deadline
do
    "$login/libexec/check-kwin-login" "--$mode" "$checks/$mode"
done
for mode in lock-range-sleep lock-drift-sleep saver-lock saver-sleep
do
    SPACES_RECORD_UI=1 "$login/libexec/check-kwin-login" "--$mode" "$checks/$mode-video"
done
```

For the full automatic comparison run the following separately, with a new output directory. The harness records Preview, the two-minute idle entrance and the five-minute automatic lock. It stops before any prompt input. Never use a recording flag with a real account.

```sh
"$login/libexec/check-kwin-login" --lock-range-auto "$checks/range-auto"
python3 tests/kwin-lock/transition.py "$checks/range-auto/automatic.mkv" "$checks/lock-range-sleep-video/preview.mkv"
```

Repeat with `drift` in place of `range` for the other study. The offline check uses FFmpeg and Pillow. At 30 fps it samples 45 frames either side of the clock. It counts missing lines, large shifts of the upper ridge and near-repeats outside the card. Compression and capture pacing limit these observations. Check the clips alongside the counts. The fade check exercises wake into Notes and a lock during partial opacity. The live card check blocks directory writes across panel off with a still-readable old grant. The automatic guest now manually relocks after its two exact edits and verifies the reset seed and clock before a second unlock.

The card checks use a 2880 × 1920 virtual panel at 150%. The live checks sample worker completions, CPU and resident memory, independently of final display presentation. They compare fixed pixels, reveal, Caps Lock and dismissal, then check that each fresh edit draws one mask. Each live study cycles panel power while locked. The deadline check waits the full five minutes. Review the short recordings from the last unlocked landscape through the protected card.

### Revealing the field

Shift alone reveals the focused field. A bare Space reveals it and consumes repeats until release. A subsequent Space is literal, even at the start. Direct typing and composed edits stay in the same masked editor. Escape clears and conceals. After a short settling interval, two moves covering 10 logical pixels from an origin reveal the field. Stationary clicks work immediately. A jump over 96 logical pixels starts a new origin.

The isolated intent check samples only synthetic field pixels, including the empty caret on both halves of a blink. The guest authentication checks exercise a capital first character and the automatic return check uses a literal leading space. To exercise preedit, commit, masking and Escape without a display or account, run this from the checkout:

```sh
nix build --no-link --impure --expr 'import ./tests/kwin-lock/compose.nix { pkgs = (builtins.getFlake ("path:" + toString ./.)).inputs.nixpkgs.legacyPackages.x86_64-linux; }'
```

### First action after panel return

Each `lock-wake-*` run locks with Drift and observes the nested output’s power events. After three seconds off, the first three cases turn the panel on automatically. The last two wake it with a separate click or key. A dark-panel action must leave the field hidden. On the first visible trace of the centred hint, send one new action. A click (stationary or after a short slide) must reveal a focused empty field. A first edit must produce one immediate mask. Escape must dismiss it, and fresh input must start again at one mask. The check saves only single-dot and six-dot field details.

A disposable theme copy reports relative times for view visibility, activation, editor focus, prompt readiness, reveal, the start of the field fade and its first frame swap. The parent independently checks the pixels of the settled field. The probe never observes text or key values and does not run in the installed greeter. A virtual frame swap cannot establish when a physical panel is readable.

### Timed display checks

Run with the private login harness above. Each test observes KWin’s output power events without issuing display power commands. Allow up to three minutes per case.

```sh
for case in range drift pulse off reduced missing failed inhibited changed
do
    "$login/libexec/check-kwin-login" "--lock-panel-$case" "$checks/timed-$case"
done
```

Range uses a held key and then a click over two cycles. Off leaves the first wake untouched to verify automatic re-arming. Drift types four seconds before the original deadline and checks that the existing single mask survives wake unchanged. The other cases check fallback, renderer failure, inhibition and output revocation. The greeter sees only disposable input. No physical trial is part of this review.

### Guest authentication

These KVM tests use a disposable guest account, synthetic editor and virtual keyboard. Only the guest receives a temporary password.

```sh
nix build --no-link -L --impure --expr 'import ./tests/kwin-lock { manual = true; spaces = builtins.getFlake ("path:" + toString ./.); }'
nix build --no-link -L --impure --expr 'import ./tests/kwin-lock { resume = true; spaces = builtins.getFlake ("path:" + toString ./.); }'
nix build --no-link -L --impure --expr 'import ./tests/kwin-lock { manual = true; landscape = "range"; spaces = builtins.getFlake ("path:" + toString ./.); }'
nix build --no-link -L --impure --expr 'import ./tests/kwin-lock { firstEdit = "range"; spaces = builtins.getFlake ("path:" + toString ./.); }'
nix build --no-link -L --impure --expr 'import ./tests/kwin-lock { firstEdit = "off"; spaces = builtins.getFlake ("path:" + toString ./.); }'
```

For the full two-minute artwork, five-minute lock and 60-second panel sequence, run the following separately. The first command observes virtual display power and the guest kernel’s scanout state, then exercises guest authentication, both edits at the original caret, manual relock and a second unlock. Substitute `range` for the other moving study. The second command unlocks before expiry and waits beyond the old deadline with the synthetic editor focused.

```sh
nix build --no-link -L --impure --expr 'import ./tests/kwin-lock { firstEdit = "drift"; panelSleep = true; spaces = builtins.getFlake ("path:" + toString ./.); }'
nix build --no-link -L --impure --expr 'import ./tests/kwin-lock { firstEdit = "cancel"; spaces = builtins.getFlake ("path:" + toString ./.); }'
```

Manual lock covers direct password entry after Escape, rejection, typing during the confirmed worker delay, recovery, movement and settling of the rejection feedback, reduced motion, native fallback and a stock control. The resume test simulates sleep notifications. Repeat the two Range checks with `drift` to exercise the Drift worker. The Off test sends two distinct edits without a focus click on return from automatic lock.

The original [virtual console test](RECOVERY.md) remains separate. Both the base and the new build authenticated but missed the subsequent editor change after a virtual terminal switch. This is a separate focus investigation. Keep that check open. Guest samples cannot establish physical scanout, battery reporting, touch input, panel power, lid wake or real-account behaviour.
