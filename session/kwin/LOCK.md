# Password lock in KWin Home

Review for [#70](https://github.com/mattatgit/SpacesOS/issues/70), based on #99 at `230ccc1`. This is an isolated candidate. No system activation, sign-out or hardware trial is part of this review.

## What to expect

- Pick a study in **Spaces → Settings → Screensaver**. After two minutes without input, Moyo alone covers Home. Wake input still belongs to the [existing player](RIDGELINE.md). At five minutes from the original input, KScreenLocker takes over. Manual lock and resume go directly to the protected screen.
- The first protected version shows a **still** from the chosen study. It uses the pinned Moyo native four-second frames, cropped proportionally. The live player stops. A short black handover and a change of phase are possible. There is no frame transfer from the desktop, decoding service, live Vulkan player or new rendering loop inside the locker. Off keeps the Spaces image selected at login.
- Click or tap anywhere to reveal the editor, or type straight away. Return submits. Escape clears the entry and restores the portrait while staying locked. An incorrect password clears the field, shows an accessible error and moves the card once. The native delay blocks further edits until a fresh secret prompt. Caps Lock has a separate hint.
- Reduce Motion holds the unlocked study at four seconds, removes the crossfade and suppresses the shake. The error label and border remain. Reduced transparency makes the card opaque. The clock uses the shell's 12/24-hour setting. The battery appears only when an internal battery is reported.

## Boundaries

The [private shell theme](lock/LockScreen.qml) runs in KScreenLocker. KWin still owns input and concealment. The password goes directly from one masked editor to the active native prompt. No password or deferred response is kept in the desktop shell. The private compositor config contains only the allowlisted study and appearance settings for this presentation. The greeter takes a snapshot on startup. It obtains the account name and portrait from its existing native account context. Missing artwork leaves a black background. The card samples only the protected wallpaper for blur.

The Escape release exception is keyed to the Spaces card. The built-in fallback ignores the empty prompt notification sent during authenticator reset. It keeps its synchronous answer to the live request. The prompt ordering and immediate-lock patches still apply. GDM, login policy, PAM, recovery, the original idle deadline and the separate corner study are unchanged.

## Reproduce in isolation

Use the [login check prerequisites](LOGIN.md#reproduce-in-isolation). Captures can contain account imagery. Keep them outside the repository and private to the reviewer. The headless checks use a disposable Home and a private Wayland parent. They never submit a password.

```sh
set -eu
umask 077
login=$(nix build --no-link --print-out-paths .#kwin-login)
checks=$(mktemp -d)
for mode in lock-range lock-pulse lock-drift lock-off lock-reduced lock-missing \
            saver-power saver-activity saver-caret saver-failure saver-deadline
do
    "$login/libexec/check-kwin-login" "--$mode" "$checks/$mode"
done
for mode in saver-lock saver-sleep
do
    SPACES_RECORD_UI=1 "$login/libexec/check-kwin-login" "--$mode" "$checks/$mode"
done
```

The card checks use a 2880 × 1920 virtual panel at 150%. They compare fixed pixels, reveal, Caps Lock and dismissal, then check that each fresh edit draws one mask. Range also cycles panel power while locked. The deadline check waits the full five minutes. Review the two short recordings from the last unlocked landscape through the protected card.

These KVM tests use a disposable guest account, synthetic editor and virtual keyboard. Only the guest receives a temporary password.

```sh
nix build --no-link -L --impure --expr 'import ./tests/kwin-lock { manual = true; spaces = builtins.getFlake ("path:" + toString ./.); }'
nix build --no-link -L --impure --expr 'import ./tests/kwin-lock { resume = true; spaces = builtins.getFlake ("path:" + toString ./.); }'
nix build --no-link -L --impure --expr 'import ./tests/kwin-lock { firstEdit = "off"; spaces = builtins.getFlake ("path:" + toString ./.); }'
```

Manual lock covers direct password entry after Escape, rejection, typing during the confirmed worker delay, recovery, reduced motion, native fallback and a stock control. The resume test simulates sleep notifications. The Off test sends two distinct edits without a focus click on return from automatic lock.

The original [virtual console test](RECOVERY.md) remains separate. Both the base and the new build authenticated but missed the subsequent editor change after a virtual terminal switch. This is a separate focus investigation. Keep that check open. Guest samples cannot establish physical scanout, battery reporting, touch input, panel power, lid wake or real-account behaviour.
