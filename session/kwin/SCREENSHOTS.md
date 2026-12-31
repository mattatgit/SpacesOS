# F11 on Home · #79

**Isolated review candidate based on #80.** This changes the #59 compositor boundary. It requires review by SpacesOS Architect before any installation. The GNOME and labwc sessions, recovery build, default selection and separate preview shortcut are unchanged.

Press plain F11 once to save the visible Home display at native resolution. The active app, open menus, dock and popovers stay in place. The pointer is omitted. The saved PNG appears first in both Recent views. Open the tile or drag it into a report. The shortcut never sends the file or changes the clipboard. There is no picker. A single passive slot in the #77 notification stack shows save or failure feedback. It uses the same card styling and Home visibility rules. It takes no input, cannot evict a notification and vanishes on loss of context. The separate output surface keeps only this feedback out of subsequent frames.

## What authorises a frame

1. Only the independent KWin package discovers the new native plugin. The login supervisor passes one private socket endpoint to its compositor alone. After confirming the Home ID, panel, native lock authority and shell readiness it sends one configuration packet and shuts down its write half. There is no capture command in this protocol. A failed handshake leaves the feature unavailable.
2. A KWin input filter accepts a plain F11 press from a libinput keyboard on the approved internal display. It consumes the press before application shortcuts, suppresses repeats until release and checks the active session, screen lock, Home identity, single output, power and scale. The test launcher alone supplies a nested Wayland seat and synthetic WL-0 output. A user environment variable cannot select the guest path in a real login.
3. That press reads the scene once in the compositor. The build takes the single-output renderer and offscreen layer from the pinned KWin source, retaining window capture exclusions and omitting this shell's on-screen save notice. It compiles no screenshot D-Bus adaptor, area picker or window capture service. The existing guard still refuses the stock screenshot, screencast and EIS plugins. Screenshot, ScreenCast, RemoteDesktop and InputCapture portals stay disabled.
4. A single worker encodes to an unnamed private inode. Up to three frames may be outstanding. No queued work can request a later frame. Lock, session inactivity, power or any display refresh invalidates unfinished work. A refresh can retain permission for a **new** press only on the same approved panel, geometry, scale and Home. Changes or lost identity revoke the binding until a fresh login. The compositor rechecks the same context and directory before linking the complete PNG under a timestamp and random suffix. The link cannot replace an existing file.
5. The supervisor receives only a basename or failure. Files consumes private completion receipts, validates the local PNG and deduplicates by file identity using the #68 catalogue. No prior images or Pictures history are scanned. The shell receives the result after publication.

The target is the configured personal Pictures directory under Home, falling back to Pictures when unset. A Desktop pointing at Home means Desktop is disabled. An actual Desktop directory, hidden paths, links, outside-Home destinations and filesystems without anonymous temporary files or hard links are unsupported. Save errors leave no partially named PNG. There is no claim of isolation from arbitrary code already running as the same Unix user. In particular this does not change which processes can read saved files or administer KWin under the existing session policy.

## Reproduce without deployment

Use the [KWin test prerequisites](LOGIN.md) and Firefox. These commands create private buses, homes, output and synthetic input. They require neither real keystrokes nor credentials. Keep the output private.

```sh
login=$(nix build --no-link --print-out-paths .#kwin-login)
test "$(cat "$login/spaces-revision")" = "$(git rev-parse HEAD)"
evidence=$(mktemp -d)
SPACES_RECORD_UI=1 "$login/libexec/check-kwin-login" --screenshots "$evidence/flow"
"$login/libexec/check-kwin-login" --receipts "$evidence/receipts"
for boundary in lock home output refresh; do
  "$login/libexec/check-kwin-login" "--capture-$boundary" "$evidence/$boundary" || exit 1
done
```

The test compares saved menu and notice pixels, checks native dimensions, PNG permissions, distinct names, unchanged clipboard and newest-first Recent entries. It queries KWin for the focused Firefox process and fullscreen state across a held press. A separate GTK test window receives the real file URI. Failure tests deny an application request and make the synthetic folder unwritable. The receipt check disables Desktop and injects one rename failure. The following press must save one PNG, appear once in each Recent view and coexist with a real notification. Each interruption test observes an unfinished anonymous inode in its own guest compositor, changes one boundary and checks that neither that job nor another press publishes a file.

Physical keyboard and DRM output behaviour, real unlock, suspend and hardware hotplug remain outside this isolated review. The tests do not establish transition-frame confidentiality on physical displays.
