# KWin recovery | console card for #62

**Physical trials paused.** The installed #63 revision `4bddc1a` reached a blue fallback locker and did not recover on console return. Console authentication also remains unverified. Do not deploy, repeat the console switch, test physical lock or sleep, or promote this candidate until Architecture reviews the result and Matt agrees with Install.

## Isolated graphical unlock check

Use the NixOS VM command in [LOGIN.md](LOGIN.md). Only the guest receives console switches and keyboard input. It runs the packaged supervisor, Home guard and shell on virtual DRM with a private bus, a virtual connector in place of the internal panel, and no sleep inhibitor or desktop agents. The VM creates a disposable account and password. It uses the KDE password service with no empty passwords. The test does not change the host or sign in to a text console.

- The primary path resolves the Plasma desktop lock screen, image wallpaper, KPackage plugins, Breeze assets and Qt imports through KWin’s own environment. The login build checks the required files. The test requires a rendered wallpaper and checks for load errors.
- Removing the shell data path in the guest forces the built-in blue fallback. The unpatched 6.8.4 control loses a synchronous response before the pending D-Bus request is recorded. No password rejection reaches PAM and retry stalls. The login patch registers the request before notifying the UI. A separate patch avoids sending SIGUSR1 to an already immediate greeter during startup. A delayed lock can still escalate. The screen-change guard, zero grace, PAM worker and unlock decision are unchanged.
- On each fixed path the driver switches away from a focused unsaved GTK editor and returns to the same VT. It checks panel remapping and blocked repair, requires a PAM rejection, and samples the guest framebuffer for the concealed editor through retry. The correct password must restore the same Home, shell and editor. Inserting a character at the original caret must produce the expected text without a focus click. The stalled control runs last. Frame samples cannot prove privacy on every physical scanout frame.

KDE 6.8.4 reports an unused `onPamTimeoutChanged` connection on the standard screen. The test retries after the rejection delay. Submitting again during that delay is outside the verified sequence.

## Console card for a future agreed trial

**Save or photograph this before any trial.** Read the same short steps offline with `spaces-kwin-recover --guide` on the reviewed build. These commands apply only to the separately installed Spaces · KWin login. The earlier #61 command knows only status and exit. Never use this procedure to restart labwc or the display manager.

1. With Install and the operator present, save work, use power and the internal panel alone, and arrange a second way to read this card. Record the actual graphical ID, user, seat and **VTNr** from `loginctl list-sessions` and `loginctl show-session ID -p Type -p Seat -p VTNr -p State`. The graphical type should be Wayland. Confirm `spaces-kwin-recover --status` says both supervisor running and shell ready.
2. Only when agreed, use Ctrl+Alt+F followed by the number of a known free text console (for example Ctrl+Alt+F4, with Fn if necessary). Log in privately as the same user. Confirm the original ID, type, user, seat and VT number again. **Use Ctrl+Alt+F plus the recorded graphical number to return.** Do not guess a default or use the text console's number.
3. Check the original document, type another character, open the bar, launch from Tools and check the wallpaper. If a native lock appears, use the graphical prompt privately. If anything is missing, go back to the same text console. Run `spaces-kwin-recover --status`. An initial ready result alone on the old build says nothing about current shell health.
4. On the new build only, if the original panel is available and the shell responds, run `spaces-kwin-recover --repair` once. Wait a second and check status. Return to the recorded VT. Repair preserves Quickshell and apps. A lock, unexpected display or changed Home can block it. Do not try to unlock from the console. Stop if uncertain. Sign out of the text console when finished.
5. If stalled, contact Install. With explicit agreement to possible loss of unsaved work, `spaces-kwin-recover --exit` ends only this candidate via its supervisor. If the supervisor is unavailable, use [the scoped fallback](LOGIN.md) with Install. Return to **Spaces OS** explicitly. GNOME and the previous generation remain recovery options. Never kill the monitored shell, stop the display manager or terminate a whole user.

No lock, lid or wake trial until console authentication and return to the same running graphical login have passed and a further trial is agreed.

## Evidence and limits

The incident reported on #59 was on labwc. Its cause remains unknown. In a private virtual KWin probe based on #61, switching between two outputs replaced the Qt screen. After switching back the shell still answered IPC and all three screen references were correct. Their backing windows were invisible and widths were 100 instead of 1280. This demonstrates a KWin failure without attributing the labwc incident to it.

- The supervisor verifies a single active internal DRM connector before startup. The shell follows that connector only. Replacing its Qt object invalidates the old mapping. All panel masks and glass leave with the hidden surfaces. A short settle period precedes one new mapping. A sustained loss on the same object allows one repair after stable operation. There is no continuous poll or reload. The lock remains compositor-owned. A connector check does not authenticate a monitor or prove physical transition-frame privacy.
- Run the packaged check in [LOGIN.md](LOGIN.md). Two virtual outputs exercise repeated loss, an unapproved sole substitute, a new screen object on return, 125% and 150% scaling, two manual repairs, lock retention and denial of manual repair while locked. A stopped shell must report unresponsive even when the supervisor answers. Sign-out returns to a simulated greeter.
- `scripts/spaces-kwin --check-surfaces PRIVATE_DIRECTORY` hides the guest on another parent workspace and returns with the same output. It checks an unsaved Notes editor through three repairs, keyboard input, menu and Tools clicks and exactly one KWin shell window of each expected size. Parent workspace switching does not simulate kernel VT handover.
- Keep #56 and #59 open. Verify real VT return, physical output identity and privacy, late or failed lock confirmation against the actual sleep deadline, and dark Quick Settings detail-page contrast before broader testing. No default promotion or fallback changes.
