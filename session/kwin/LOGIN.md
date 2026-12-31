# Spaces · KWin | review for #59 and #62

**#62 hardware trials paused.** The [integrated dock](ICONS.md) builds on #63 at `61d0ea1`. That revision passed a supervised console login, observed concealment, unlock and same-session return. Immediate typing, caret and desktop controls remain unverified on hardware. The [recovery checks](RECOVERY.md) below are for isolated review only. Wait for a fresh review by SpacesOS Architect and Matt’s agreement with Install before any deployment or physical trial. The regular Spaces OS login, GNOME, the everyday profile and recovery generation, Development VM and [nested candidate](README.md) remain available. This branch never runs everyday finish. Default promotion needs a later decision.

## Architecture and Design

The shared corrections are in #60 on #57. KWin builds on #58 with those corrections merged. The KWin effects, materials, controlled Notes and login preparation are separate from the everyday review.

- Pointer entry selects Apps. Arrow keys move the name cue, while stable slots and a retained identity survive catalogue refresh. The nested check verifies the focus target before and after Right, dispatch through Return, a distinct activated Notes window and actual typing on four launches.
- The bridge's 35 ms job captures the original desktop and window objects. New focus, changed topology, wallpaper clicks and newer actions cancel it. The timer test fires the callback even after cancellation. An intervening dialog, popup, unrelated window or changed destination must win. Transient surfaces return keyboard input to the existing editor.
- The scale effect also animated managed layer surfaces. With this effect on, the right edge of Quick Settings moved from 604 to 631 in the half-logical-width sample. The shelf moved from 622 to 631. With it off, the first visible and final bounds were identical at 150%. In logical units the controls began at (1032, 64) and measured 232 × 264. Files began at (856, 64) and measured 408 × 508. The second controls fade is off under KWin. Normal moves and edge resizes remain native. The change also removes the default app-opening zoom.
- [Lighter](MATERIALS.md) sets dock opacity to 14% and dark/light bars to 59% and 60%. The thin edge is unchanged. Compare the text on the light and dark extremes and on a moving colour field. Quick Settings and Files use their own editable surfaces, rounded blur regions and solid fallback fills. The Arlo row gaps stay clear. Review contrast at physical brightness and check the light shelf at small sizes.
- Pango resolved a Notes text run to Inter Tight. The private cursor theme retains the arrow for grabbing and supplies four double-headed resize shapes. The folded header loses the extra bottom edge. Pointer clicks no longer focus the Fold button and Tab can still reach it.
- Everyday checks covered a delayed control, Escape, grid gaps and outer margins, a file drag released outside its tile and whole-image fit with 24 px margins. Automatic routes recheck cancellation after reads. Manual writes share the single queue with the automatic route. #35 and #56 retain wider Files and design work.

## Display corner comparison (#98)

The ordinary login stays square. Only the isolated comparison loads the optional `spacescorners` KWin plugin. Each output corner is a small antialiased black image on KWin’s overlay, below the pointer. It has no surface, input, exclusive zone, animation or polling loop. The four images are rebuilt on output geometry and scale changes. A second output disables them. Fullscreen clients and lock hide them. F11 excludes them from the offscreen view. Disable or unload the plugin for physically rounded displays.

The comparison places a native 16 px Notes frame four logical pixels from the bottom and left edges. These positions belong to the fixture alone. Compare the square and 20 px captures in the same light and dark scenes. At 150% the radii are 24 and 30 physical pixels with a six-pixel gap. The synthetic count checks the Sidebar button. The 150% run also checks pointer travel, resize, active focus, two top-edge clicks, screenshot shape, app and MP4 fullscreen, Ridgeline wake, idle damage and lock. The 100% and 125% runs check geometry only.

The virtual output has no physical scanout plane. Visible overlay images may require composition. The compositor skips hidden items when considering fullscreen scanout. Confirm direct scanout, power use and the physical panel edges separately before any default decision. This study does not change login setup or recovery.

## Login boundary

The opt-in module adds a separately named GDM entry, an emergency command, the password PAM service for KDE and a dedicated portal policy. The KWin login uses the nested candidate’s locked KDE revision with [login-only locker fixes](locker.nix) and private Plasma lock-screen resources. No Plasma desktop starts. Only the compositor receives the private KWin configuration. Real applications use their normal profiles. The shell uses the real catalogue, Files, Arlo service, hardware controls and user data. No demo adapter, fixture flags, fake replies, candidate IPC, disposable home cleanup or client-side lock are used by the installed login.

- **Startup and exit.** Require a local active Wayland user login, no other graphical session for this user, and one enabled display. Check KWin and ScreenSaver bus ownership against the spawned process, the original desktop UUID, capture plugins, output scale and responsive shell. Readiness includes Home, catalogue, Arlo, bar, dock and material data. The supervisor watches the required processes and lock authority independently. A failure exits to the display manager. Emergency exit can lose unsaved work.
- **Lock.** The [Spaces identity card](LOCK.md) runs inside the native KScreenLocker password interface. Immediate authentication, no unlock grace, a five-minute idle timeout and lock on resume are configured. KWin handles logind lock requests. A separate sleep delay inhibitor requests and checks lock before releasing, checks again on resume and handles the lid signal. Sleep from the menu requires confirmed lock. The production password service disallows empty passwords. Keep authentication private. The hardware checks below are required.
- **Apps.** Real Home is the only supported destination. The shell does not create a shared desktop or reuse the study broker. Before launch, recheck the current compositor PID, desktop count, desktop UUID and lock state. Revalidate the catalogue generation and desktop file. ChatGPT uses the installed command and original profile. A running single-instance app manages its own activation. Existing windows, helpers, dialogs and documents retain native ownership, headers and placement. The shell never adopts them for Quit or menu actions by name, title or app ID. There is no inferred per-document activation or running mark. The Home Notes trial below has its own verified menu. Cross-Space real apps, generic Fold and a general menu bridge remain unavailable. On topology change the guard requests a lock. Loss of the original destination blocks launches without moving or closing documents. Do not force a new Space to claim them.
- **Services and privacy.** Use the authenticated user bus and existing keyring, update the activation environment for the new display, start the policy agent and let Quickshell own the desktop notification service. The private Home shelf and its closed view share one set of cards. With focus in the Sidebar, press F6 for the newest notification, Tab to its actions and Space to invoke one. Chat and Files share a 36 px, 100 ms ease-out slide and fade. Reduce Motion switches both immediately. Closing the Sidebar keeps drafts and transfers in memory. Mako stays with labwc. Keep the GTK file picker. Disable screen sharing, screenshot, input capture and remote desktop portals for SpacesKWin. Refuse a loaded screenshot, screencast or EIS plugin. The [F11 capture path](SCREENSHOTS.md) uses a separate compositor input filter with no application capture method. Disposable tests capture only synthetic content. Clipboard contents can travel between Home applications. This is not application sandboxing. No physical external display, hotplug or transition-frame confidentiality guarantee has been established. Keep physical trials paused. The [display recovery checkpoint](RECOVERY.md#external-display-recovery-125) keeps unknown outputs off and restores the verified laptop display. The independent screen-change lock and personal surface guards remain in force.
- **Input.** Request 150% and verify it before Home. Clickfinger uses a physical one-finger click anywhere and a physical two-finger secondary click. The existing Trackpad setting controls tapping at the next sign-in. KWin supplies the window behaviour. Test keyboard shortcuts, pointer return and physical device behaviour.

## Ridgeline screensavers (#97)

Open **Spaces → Settings → Screensaver**, choose **Range**, **Pulse** or **Drift**, then choose **Preview**. **Off** is the default. Artwork starts after two idle minutes. The password lock stays at five minutes from the last activity. See [the trial guide](RIDGELINE.md) for the wake behaviour, isolated checks and performance comparison.

### First edit after automatic lock

These two [guest checks](../../tests/kwin-lock/test_edit.py) use the normal five-minute timer, a virtual display at 150% and a disposable password. The first keeps the same unsaved editor window open through Drift and then Off in one login. The other starts with Off in a fresh login. Allow about eleven and six minutes respectively on a KVM builder.

```sh
nix build --no-link -L --impure --expr 'import ./tests/kwin-lock { firstEdit = "drift-off"; spaces = builtins.getFlake ("path:" + toString ./.); }'
nix build --no-link -L --impure --expr 'import ./tests/kwin-lock { firstEdit = "off"; spaces = builtins.getFlake ("path:" + toString ./.); }'
```

The guest checks KWin’s active window identity once on unlock. Independently, the driver looks for the editor’s colour in memory after guest authentication succeeds. It sends the first edit once on the first matching frame, without waiting for a focus report or adding a delay. The editor checks focus, the exact edit and the saved caret position. A different second edit checks continued typing. Only state and pass/fail are reported. A guest cannot establish the timing of a physical keyboard or the first frame on the laptop panel.

## Home Notes trial (#95)

Open **Apps → Notes**, or pin it using the usual Tools controls. Write straight into the blank window. The first non-empty line becomes its title. **File → New Note** (Ctrl+N) opens another window. Use Edit for undo, redo, clipboard commands and Select All. Ctrl+W and the window close control both flush the last edit. The #94 Fold and fullscreen controls still belong to the window.

Notes saves after a half-second pause. An untouched window leaves no document. **Files → Locations → Notes** and **Sidebar → Recents** reopen the original. The line below the title helps distinguish notes with the same heading. Changing the heading preserves the reference. The underlying files are ordinary UTF-8 text in Home’s Notes folder with an independent UUID in each filename. Moving or renaming those files outside Spaces breaks that association. Other documents keep their existing handlers. The trial does not install a desktop entry, change default pins or register a text handler.

If a save fails, **Keep Editing** leaves the buffer open with an Unsaved title. Restore access and choose **File → Save Now** (Ctrl+S), or retry on close. **Save a Copy** switches the draft to a separate destination. If that save fails, **Retry Copy**, Keep Editing, autosave, Save Now and close all keep targeting the copy. After a confirmed external change the choices are Keep Editing and Save a Copy. Matching titles and excerpts get a number and modification time in Files and Recents. Numbers distinguish versions in the current collection, oldest first. This is a small local writing app. Undo history is held in memory and there is no sync, version history or crash recovery for text still in memory.

The notebook represents the application in Apps and Tools. Individual notes retain the ruled page.

Only a checked KWin Home launch selects persistent writing. The menu follows the active, unblocked editor and its process-verified bus connection. Only the document ID crosses the save receipt channel. Files writes Recents and reads titles and excerpts from the current files. The control studies and Materials Studio samples continue to open disposable buffers.

### Tools 02

Main and Tools share their icon boxes, handles, glass and Bin. Five middle apps match Main at every supported height. Only the middle span changes with the pin count, with compression when the screen is too narrow. No sample order is installed.

A private PNG at `$XDG_DATA_HOME/SpacesOS/icons/<desktop-id>.png` takes precedence for that app. The default data root is `~/.local/share`. Use the catalogue ID without `.desktop`, preserving case. Reopen the shell to pick up artwork changes. Removing the file restores the bundled, installed or generic icon. Keep personal overrides outside the repository.

A launch dot stays with its app and Space until the normal running signal arrives. It grants no window actions. Repeated clicks leave the pulse alone. Failure, cancellation or 15 seconds without a match clears it. Reduced motion uses a still dot and an immediate bar.

## World clock and Home tiles (#107, #105)

Click the menu bar time. The first row follows the device. Use **+** to search for cities. A pinned city always uses its own timezone, even if the device changes zones. Select a row to reorder or remove a favourite, or to add, move or remove its Home clock. Removing a favourite leaves its tile on Home. The personal list lives outside the per-Space layout.

Drag the slider up to twelve hours either side of now. Release to hold the preview. Day labels are relative to today's device date. The bar and tiles stay live. **Now**, Home or closing the popover resets the preview. The slider snaps to quarter hours. Use Left or Right for one minute, or Shift with either arrow for fifteen minutes.

Drag a row out of the menu onto a free cell or move a tile by dragging its face. Dropping on an occupied cell, dropping back in the menu or pressing Escape cancels the draft. Dragging a city again moves its single tile. Hover over a city clock or select it with the keyboard to see its name below the full-size dial. The sun and moon use 06:00 and 18:00 in the city's zone as simple day and night cues.

With World clock open, use A to search, Up and Down to select, M for row actions, or Return to start placement. With the wallpaper focused, Tab cycles through all placed clocks, including cities removed from the menu. Use arrows to position the clock, Return to place, Escape to cancel or Backspace to remove the tile. The original device clock keeps its existing saved position.

Home starts clear. Visibility and the preferred row and column are saved under the Space ID. The 160 px tile uses a 24 px gutter and stays between the bar and dock. A smaller work area constrains the displayed cell without overwriting the preference. The Sidebar and other transient controls do not change the grid. Only KWin Home offers this interaction.

Each face and pointer target use separate tile-sized surfaces below applications. The target stays at the original cell during drag. A single Wayland listener reports display power. The observer reports only covered shell tile origins. It checks full window opacity and enclosure per tile. The KWin scripting interface cannot identify transparent pixels inside an otherwise opaque client. Ticking stops independently under cover and collectively on display-off or lock.

The native Qt time reader resolves each instant using the packaged timezone database. Search covers representative IANA locations plus a small list of additional cities. All data is local. There is no member list or location lookup.

The light tile uses the small widget material. Compare it with the trial dark tint at 68%, the two solid fallbacks and the corner radius scaled from 20 units on the 154-unit study. Materials Studio keeps its own sample.

### Reproduce the clock check

Run these commands in the review checkout. The World clock check starts with a synthetic existing device clock, previews a fixed New Year's Eve instant in the popover and relaunches with only its disposable preferences. It never changes the system clock. The local clock regression uses four separate virtual runs. Omit `SPACES_RECORD_UI=1` for stills only.

```sh
login=$(nix build --no-link --print-out-paths .#kwin-login)
review=$(mktemp -d)
SPACES_RECORD_UI=1 "$login/libexec/check-kwin-login" --world "$review"
SPACES_RECORD_UI=1 "$login/libexec/check-kwin-login" --clock "$review"
```

Compare `world/cities.png`, `world/midnight.png`, `world/pair.png`, `world/scrolled.png`, `world-return/restored.png` and `world-return/wide.png`. Recordings are named `preview.mkv` in each recorded pass. For the device clock, compare `clock/light.png`, `clock/dark.png`, `clock/moving.png`, `clock-scale/scale-125.png` and `clock-return/restored.png`. A live mode change can lock the virtual output. Keep captures private.

## Resize cursor trial

The private Adwaita overlay maps opposite sides and corners to the [four original arrows](../../design/cursors/resize-01/README.md). The build renders the full SVG canvas at 24, 30, 36 and 48 pixels with a centred hotspot at each size. It leaves input regions, normal pointing, move, grabbing and splitter behaviour unchanged. Reverting the cursor commit restores the previous overlay independently of the Notes controls.

The isolated check uses the parent display to capture the actual cursor entering, dragging, releasing and leaving each edge. It starts one logical pixel outside the frame, records KWin’s frame and pointer positions, and verifies that the moving edge follows the pointer. The 150% check covers light and dark Notes and samples a KWin-decorated window. The other scales sample each orientation. A client that supplies its own cursor pixels can override theme artwork.

## Reproduce in isolation

Run from a clean checkout of the exact review commit with Nix flakes enabled. Keep images and logs local.

```sh
login=$(nix build --no-link --print-out-paths .#kwin-login)
"$login/libexec/check-kwin-login"
# Real login shell on a private compositor, session bus and disposable Home.
# SPACES_RECORD_UI=1 additionally records only this headless test display.
checks=$(mktemp -d)
"$login/libexec/check-kwin-login" --ui "$checks/bar"
"$login/libexec/check-kwin-login" --notices "$checks/cards"
"$login/libexec/check-kwin-login" --arlo "$checks/arlo"
# Stationary Arlo at 150%. The second reply waits 1.8 s only in this test copy.
SPACES_RECORD_UI=1 "$login/libexec/check-kwin-login" --composer "$checks/conversation"
"$login/libexec/check-kwin-login" --bar-type "$checks/bar-type"
# Six exchanges at 150%, including a sample long reply and delayed clock result.
# Only the disposable service uses these fixtures and simulated device readings.
SPACES_RECORD_UI=1 "$login/libexec/check-kwin-login" --conversation "$checks/thread"
# Native stills at 56, 64, 72 and 80 px with a sample portrait and neutral fallback.
"$login/libexec/check-kwin-login" --composer-sizes "$checks/sizes"
"$login/libexec/check-kwin-login" --notes-art "$checks/notes-art"
# Disposable 150% KWin. The optional SPACES_REVIEW_ICONS directory supplies
# approved local comparison artwork only to this temporary Home.
# tools-motion traces each surviving icon and running mark as Notes joins and
# leaves four pins. The test replays the window IDs to time exact reversals.
for mode in tools-layout tools-edit tools-launch tools-motion; do
    SPACES_RECORD_UI=1 "$login/libexec/check-kwin-login" "--$mode" "$checks/$mode"
done
# The delayed GTK client and failed launcher are fixtures. Quick launch uses Notes.
# Additional isolated checks for keyboard focus, menus and the networkless receiver.
for mode in tools home wormhole; do
    "$login/libexec/check-kwin-login" "--$mode" "$checks/$mode"
done
# Apps, Tools, two equal headings, both reopen routes, failed close and external edit.
SPACES_RECORD_UI=1 "$login/libexec/check-kwin-login" --writing "$checks/writing"
"$login/libexec/check-kwin-login" --writing-recovery "$checks/recovery-copies"
# Two overlapping Notes windows, light and dark, synthetic text and a test-only
# close refusal. The private recording includes only the disposable desktop.
SPACES_RECORD_UI=1 "$login/libexec/check-kwin-login" --notes "$checks/notes"
for mode in corners corners-100 corners-125; do
    "$login/libexec/check-kwin-login" "--$mode" "$checks/$mode"
done
# Dwell over each control, exercise the parked pointer, move the folded
# window and restore from the keyboard. Includes both appearances.
SPACES_RECORD_UI=1 "$login/libexec/check-kwin-login" --notes-focus "$checks/notes-focus"
# Separate composited captures. Live output changes can lock the virtual seat,
# so the last test measures the same GTK process without bypassing that lock.
for mode in notes-100 notes-125 notes-150 notes-switch; do
    "$login/libexec/check-kwin-login" "--$mode" "$checks/$mode"
done
# Native cursor captures and frame measurements on the private display.
for mode in cursors cursors-100 cursors-125; do
    "$login/libexec/check-kwin-login" "--$mode" "$checks/$mode"
done
node session/kwin/test_home.js
# Two isolated x86_64-linux NixOS VM tests, require a KVM-capable builder
nix build --no-link -L --impure --expr 'import ./tests/kwin-lock { monitors = true; spaces = builtins.getFlake ("path:" + toString ./.); }'
nix build --no-link --impure --expr 'import ./tests/kwin-lock { spaces = builtins.getFlake ("path:" + toString ./.); }'
nix eval --impure --json --expr 'import ./session/kwin/module-check.nix { spaces = builtins.getFlake ("path:" + toString ./.); }'
node session/kwin/test_bridge.js
evidence=$(mktemp -d)
scripts/spaces-kwin --check-icons "$evidence/icons"
scripts/spaces-kwin --check-dock "$evidence/dock"
scripts/spaces-kwin --check-motion "$evidence/motion"
scripts/spaces-kwin --check-shell "$evidence/shell"
scripts/spaces-kwin --check-display "$evidence/display"
scripts/spaces-kwin --check "$evidence/windows"
scripts/spaces-kwin --check-materials "$evidence/materials"
scripts/spaces-kwin --check-opaque "$evidence/materials"
scripts/spaces-kwin --check-recovery "$evidence/recovery"
```

The login check uses the packaged supervisor and production shell on KWin's virtual backend. A private D-Bus session and temporary user directories isolate the run. A test parent stands in for GDM. It checks 150%, native Terminal execution, a validated desktop-entry dispatch, a clipboard round trip, normal sign-out, a missing shell, process death, emergency exit with both processes stopped and a same-name extra desktop. It checks the actual locker child, forcibly stops that child and samples lock state until the replacement appears. A locked flag alone missed a missing QML dependency during development.

The quick check never enters a password. The separate [NixOS VM test](../../tests/kwin-lock) checks first-attempt unlock and resubmission during a confirmed PAM rejection delay on both screens. It samples from before guest VT return through the password worker’s success. The account is disposable. It does not authenticate at a text console. Neither check verifies the host GDM, real panel scanout, sleep, wake, keyring, policy agent, portal activation or battery use. Lid and sleep signal tests use substitutes.

## Install | one interaction at a time

**Paused.** These steps are for a future approved trial. Read the [offline console card and recovery gate](RECOVERY.md) first. Verify console authentication and return to the original graphical session before proceeding to step 3.

Wait for review by SpacesOS Architect and the operator's agreement. Use a separate flake input pinned to the reviewed commit, for example `spacesKwin.url = "github:mattatgit/SpacesOS/<reviewed-sha>";`. Import only `inputs.spacesKwin.nixosModules.kwin` alongside the existing session module. Leave the everyday input and profile pinned. Build without switching. Compare the generation, both existing desktop entries, default, recovery selection, dedicated PAM service and portal policy. Run the packaged check above. Do not use everyday finish, replace the display manager or restart a live desktop.

1. Agree a recovery time and test access to a text console. Save work, disconnect external displays, and stage only the reviewed generation with approval. Coordinate a clean sign-out or boot. Prefer a clean boot for the first trial. A previous graphical session still listed as closing can block this guard even after sign-out. Check `loginctl list-sessions` and wait for it to clear, or coordinate a clean boot. Leave other logins alone. Choose **Spaces · KWin** once from the gear.
2. Confirm Home, 150%, pointer and physical clicks. **Log out** from the Spaces mark and verify the chooser still offers **Spaces OS** and **GNOME**. Select **Spaces OS** explicitly to return. GDM may remember the last choice.
3. In a second supervised trial, lock immediately. Try one incorrect password privately, then unlock normally. Test idle, lid, menu sleep and wake individually. Stop on any visible desktop before authentication, missing password UI or unexpected unlock.
4. Check Tools → Right → Return, then Terminal, ChatGPT, Wormhole and Inkpad individually. Check existing-process activation, multiple documents, dialogs, keyboard focus, save, file picker, keyring and policy prompts. Use disposable content for clipboard, display changes and capture-denial tests. Record power and wake behaviour separately.
5. Save, log out, and return to **Spaces OS**. Keep GNOME available. Report exact revisions and failures on #59 without private diagnostics.

If the shell or compositor stalls, use a separate text console as the same user. Run `spaces-kwin-recover --status` then, with approval for possible loss of unsaved work, `spaces-kwin-recover --exit`. It contacts only this login's supervisor. If the supervisor itself is unavailable, identify the affected graphical login with `loginctl list-sessions`, verify its user, type and seat with `loginctl session-status ID`, and have Install terminate only that confirmed test session with permission. Never terminate the whole user or display manager. For rollback remove only the extra module and input in a later coordinated generation, or choose the previous known-good boot generation.
