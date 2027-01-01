# Spaces as a Framework login

## First login

Boot the generation that includes Spaces. At GDM, select your user, open the gear and choose **Spaces OS** before entering your password. The password login starts the regular user keyring. In Home, open **Tools** for ChatGPT, Console, Centaur GTK4, Wormhole, Files, Inkpad and Materials Studio. ChatGPT uses the system desktop entry for the same installed client and profile as the terminal command `chatgpt`. Click again to focus its Home window. If unavailable, restore the client and choose **Retry**. Firefox remains separate. Wormhole uses the installed desktop entry and reopens its existing window. Closing the window keeps the receiver running. Ctrl+Q quits it. LocalSend appears only when Wormhole is absent. Personal applications and transfers are available from Home.

In Home, **Super+Enter** opens Console even if the dock has no focus. Click the Spaces mark and choose **Sign out** to return to GDM. Choose **GNOME** from the gear to use the fallback desktop. GDM can remember your own last selection. The module leaves the configured default alone.

## Trackpad

On the supported Framework clickpad, **press with one finger** for a primary click anywhere, including the lower right. **Press with two fingers together** for a secondary click. Light taps and tap-drag are off by default. Press and hold to drag. Scrolling, speed and external mouse settings are unchanged.

In Home, open **Spaces → Settings → Trackpad…**. Select **Also allow tap-to-click and tap-drag** to restore tapping, or **Physical clicks only** to turn it off again. The choice applies at your next Spaces sign-in. Both choices keep finger-count clicks. From a Spaces terminal use `spaces-trackpad tapping`, `spaces-trackpad physical` or `spaces-trackpad status`.

Dragging a window to the top keeps its size and its title accessible below the bar. Double-clicking a Spaces title leaves the window unchanged. Super+Left and Super+Right navigate the Home dock.

Click empty wallpaper to clear app focus and restore the Space menus. Secondary and middle wallpaper clicks have no action. Applications retain their own context menus. Nested desktops receive the host's interpreted pointer events. See the [input checks and standalone KWin handoff](trackpad.md).

## Using the dock

Open **Home → Tools → Inkpad**. The white Spaces menu mark stands in for Inkpad until it has its own artwork. App launchers and running marks stay in Tools, leaving the main dock unchanged. Centaur deployments with a release label use their generated launcher. Spaces adds a titlebar to their Inkpad document windows for Fold, Fullscreen and Close. If the tool is missing, check that Inkpad is installed in that profile. Nested test homes have separate per-user installations.

Click People for the Sidebar or Settings for the settings menu. In Tools or Spaces, click below the icons within the visible dock width to return to the main dock. The strip reaches the bottom of the screen and follows the dock as it resizes. Clicks beyond either end go through to the app or desktop. Drag either divider to resize.

Tools appends identified running Home apps after your saved pins. Click a temporary entry to bring its window forward or drag it into the saved order to pin it. Unpinning a running app leaves it in this temporary section until the last window closes. The local Arlo Tools list describes saved pins.

In Tools, a white mark below an app means it has an open window in Home. Minimising keeps the mark. Closing the last window clears it even if a service stays running. The window tracker uses app IDs and observed workspace activation. On labwc, a window that has never had focus may have no known Space yet. The ChatGPT mark requires the client’s own Home window. A Firefox tab does not count. The Studio mark follows the nested compositor started by this launcher.

## Files and Apps

Choose **Home → Tools → Apps** (the grid at the left). **Installed** includes eligible desktop launchers, even when Tools has no pins. Choose a category or type part of a name. Click an app to open it, or use Down, the arrow keys and Enter. The regular Firefox entry, installed ChatGPT client and prepared Materials Studio are separate targets. The latter two are only available in the everyday login.

Choose **Files** in the main dock for Overview. Choose **View all** for a collection or **All files** to browse Home. Click a folder to enter it, use the up arrow to return and click a file to preview it. **Open** asks a local default app to handle a Home file. **Bin** opens the system wastebasket.

Use the star on a tile or preview to add or remove a favourite. Use the arrows in a starred preview to change its order. Open the right Sidebar for the same collections below chat. Each card collapses independently. Expand Files with the diagonal arrows, then dismiss the manager to return. To insert an image, close its preview and drag the tile from the sidebar into a compatible Home app.

Search looks for names across accessible storage. Toggle **In this Space** with or without a name to narrow it to the current location. See [personal Files](files.md) for the scope of Recent, Shared and local transfers.

| Action | Keyboard |
| --- | --- |
| Switch Files and Apps | Ctrl+Tab |
| Focus search | Ctrl+F |
| Grid or list | Ctrl+1 or Ctrl+2 |
| Parent folder or refresh | Alt+Up or F5 |
| Close preview, clear search, then dismiss | Escape |
| Dismiss directly | Click × in the upper right |

The browser keeps navigation in memory and refreshes visible folders. Changing Space dismisses the manager and clears the preview and visible results. Open the Sidebar again for your personal Files. Apps, Tools editing and chat remain Home features.

## Screenshots

| Shortcut | Capture |
| --- | --- |
| Print | Drag to select an area. Escape cancels without saving or copying. |
| Shift+Print | Capture the screen immediately. |
| Ctrl+Print | Capture the screen with the pointer, including an open menu or tooltip. |
| Alt+Print | Capture the focused window when its bounds are available. The packaged labwc session currently prompts for an area. |

Without a Print key, open **Settings → Screenshot…** or use **Screenshot…** directly in the nested desktop’s Spaces menu. The menu’s pointer option gives you three seconds to move back to the target. Each capture saves a new PNG under **Pictures/Screenshots** and copies the image to the session clipboard. Both stay inside the current profile. A disposable profile loses its captures on exit.

## Working with windows and Spaces

Open **Spaces → About Spaces** to see the short revision of this desktop and its source revision date in UTC when available. The panel checks the installed selection every time it opens. A different revision takes effect on a fresh login. A rollback or recovery is labelled separately. Nested desktops show their own package identity and leave the everyday selection alone. Dismiss with Done, Escape or a click outside.

The menu targets extend to the top edge of the screen. The active application's name opens its application menu. Apps that export menus, such as Notes, show their commands next to that label.

Inkpad and Notes use the Spaces title bar. Its three controls at the top left are **Fold**, **Fullscreen** and **Close**. Close asks the app to close that window, so Inkpad can prompt you to save. Apps such as Firefox and Codex keep their own headers.

| Action | Control |
| --- | --- |
| Move or resize | Drag the middle of the title bar or a window edge. Apps with their own headers decide which areas can move the window. Use Super+left drag inside a window to move it, or Super+right drag to resize it. |
| Traverse the Home dock | Super+Left or Super+Right wraps through the primary icons in place of side snapping. Escape returns to the previous app. Stepping over Bin never activates it. |
| Enter or leave fullscreen | Click the centre control or press Super+F11. The dock, bar and frame disappear. Move to the top edge and click Restore at the centre, or press Super+F11 again. The previous window geometry returns. Spaces Notes also restores on an unhandled Escape. Client-owned shortcuts and dialog dismissal take priority. |
| Fold or unfold | Click the left circle to roll the window up to its title bar. Drag the folded bar, then click the circle again to restore the document there. |
| Minimise and recover a window | Right-click the title and choose Minimize. Alt+Tab cycles windows in this Space, including minimised windows. In a nested desktop, the host may take keyboard shortcuts first. |
| Switch Space | Click the Space name or the dock picker. Super+1 selects Home and Super+2 selects Ithos Studio. |
| Return to an application | Switch back to its originating Space. Its windows keep their positions during the login. |
| Return to the Space menus | Click exposed wallpaper. Windows remain in place. Click a window to restore its keyboard focus and menus. |
| Show Overview | Spaces mark → Settings → Show Overview. The compositor moves to an empty overview workspace. Choose a Space to return. |
| Open My Devices | Select Home, then the far-right Sidebar button. The private view is enabled only after the compositor confirms Home. |
| Hide Materials Studio and keep the draft | Super+Shift+R on the everyday desktop. |
| Return from Tools or the Space picker | Click the strip below the icons or press Escape. |
| Lock | Super+L or Spaces mark → Settings → Lock Screen. Unlock with the login password. |
| Suspend or power | The Spaces mark opens About Spaces, Settings, Sleep, Restart, Sign out and Shut down. Sleep locks first. Restart, Sign out and Shut down ask for confirmation. Cancel keeps the session open. |
| Recovery when the shell stops responding | Super+Shift+Escape ends the compositor immediately. Unsaved work can be lost. |

The top bar and dock reserve room for maximised windows. The desktop uses labwc for pointer and keyboard focus, clipboard, drag-and-drop and native client placement. The global menu follows the focused client. Notes exports its application actions. Click the focused app name for Quit. Right-click a running Home tool to bring it forward, keep or remove its pin, or quit. Removing a pin leaves the app running. A single-window client can cancel its normal close request or remain resident. Ambiguous multi-window clients should use their own Quit command. Studio retains its dedicated recovery and confirmed stop flow. See [application integration](application-integration.md). Spaces separate live windows during a login. Application relaunch and window positions across logouts depend on the application.

Home also offers conversational dock settings with persistent activity and undo. [Try Arlo](arlo.md).

## Materials Studio

Choose **Home → Tools → Materials Studio** (the stack of glass layers). The editor opens directly in a separate fullscreen desktop. Choosing it again brings the existing editor forward. The surrounding login, work and general candidate selection stay in place.

**Press Super+Shift+R to get back to Spaces**, including during startup or if Studio freezes. The everyday desktop hides Studio and keeps the draft. Choose **Tools → Materials Studio** to resume. If it stays stuck, choose **Stop Studio…** in the host bar and confirm. Stopping discards unsaved Studio edits. Saved presets and other applications stay intact. Avoid Super+Shift+Escape, which ends the whole login.

- Choose **Scene… → Colour study**. Drag the study window halfway behind the dock. Try the opacity slider and the three dock sizes in **Scene…**.
- Choose **Sample reply** to try the Arlo material on synthetic content. Use **View saved** and **View edits** to compare.
- Enter a preset name and choose **Save** before leaving. Only named saves and exports persist. Use **Return to Spaces** at top right or close the editor. Reopen and use **Load…** to restore a preset. The everyday appearance is unchanged.

For Install, run `scripts/spaces-materials --prepare` once from the everyday source before finishing this revision. It builds the pinned [Studio package](https://github.com/mattatgit/SpacesOS/pull/37) into a separate, versioned Nix output link. From the running shell's environment the same command is `spaces-materials --prepare`. The Tools icon only runs that local build. If it is missing, prepare it and choose **Retry**. A future Studio update should pin a tested revision, prepare it and stage the matching launcher. Keep previous outputs for rollback. Never run everyday finish on the KWin branch.

## Working on Spaces

In Home, choose **Spaces menu → Settings → Open Spaces Candidate**. The candidate builds from the selected checkout. Its menu bar shows **Candidate · Return to Spaces**. Click that control to close the candidate and return to your work. Reopen after editing to load the new version. The candidate uses its own test profile, bus, display socket and runtime. Keep Build and Console in the surrounding desktop.

The default checkout is `~/Projects/SpacesOS`. For another checkout, create a symlink named `candidate` in `~/.config/SpacesOS` pointing to its root. The developer command `scripts/spaces-session nested --candidate` runs the current checkout directly. The GNOME favorite retains its existing profile. Test profiles share a Unix user with the surrounding session.

## Services and display

Open [Quick Settings](quick-settings.md) from the sliders beside the clock in Home for Wi-Fi, Bluetooth, sound, outputs and brightness. **Settings** includes Wi-Fi through NetworkManager, Sound through PipeWire, display controls and battery status. The Framework volume and backlight keys work through WirePlumber and brightnessctl. Notifications use mako and privileged operations use a polkit authentication dialog. By default, ten minutes of inactivity locks a Spaces login. See the [lock screen guide](lock-screen.md) for password entry, timeout controls, offline previews and recovery. Lock requests from logind and preparation for sleep also use swaylock. The NixOS module installs its PAM policy and selects GTK file dialogs and the wlroots capture portal for Spaces.

For persistent monitor settings, create a kanshi profile at `~/.config/SpacesOS/outputs`. Spaces reads it at login. For example, the Framework internal panel at 150% uses the following profile. **Settings → Displays** adjusts layout and scale for the current session. The shell panels currently use the compositor's default output.

```
profile {
    output eDP-1 enable scale 1.5
}
```

The real login uses the normal Matrix account, Secret Service and attachment picker. Run `spaces-chat setup` in Console if the account has yet to be paired. The GNOME launcher uses a persistent test profile and a separate bus. Automated checks can request a disposable profile. The encrypted test fixture covers attachments and retry. The physical Mac round trip needs a verified second device in My Devices. Wormhole can transfer files and multiline text during that transition. [Messaging setup and verification](messaging.md).

## Install, update and recover

Wormhole is installed persistently in the Framework’s user profile. Keep its existing `org.spacesos.filedrop` entry, pairing directory and receiver service. On a fresh profile, run `nix profile install .#wormhole` from the checkout. When updating an existing profile, use its existing package source or replace that one profile entry. Avoid running two receivers on the same transfer port. [Pairing, copying and firewall setup](../file-drop/PREVIEW.md).

For normal shell updates, use [Build’s finish command](build.md). From GNOME, `spaces-everyday status` shows the running and selected revisions and `spaces-everyday rollback` selects recovery for the next login.

**One-time integration for Install.** Pin the reviewed launcher revision in the actual host flake. The module installs one **Spaces OS** entry pointing to `spaces-login`, the bundled desktop and the status and rollback tools. The launcher runs after GDM authentication. Keep PAM, portals, keyring and system policy in NixOS. Check that the installed entry now calls `spaces-login` and that GNOME remains selectable. Older entries that invoke a fixed `spaces-session login` cannot use a staged selection.

In the host flake, declare the Spaces input, add `spacesos` to the outputs arguments and add `spacesos.nixosModules.session` to the existing machine's modules. Keep the machine's existing GNOME, GDM and boot configuration.

```nix
inputs.spacesos.url = "github:mattatgit/SpacesOS/REVIEWED_COMMIT";
inputs.spacesos.inputs.nixpkgs.follows = "nixpkgs";
```

Replace `REVIEWED_COMMIT` with the full reviewed Git SHA. From the host configuration directory, substitute the actual configuration name for `nixos`. Review the existing changes and lockfile diff. Repeat this host procedure only for launcher or host-policy changes.

```sh
nix flake update spacesos
git diff -- flake.nix flake.lock
nixos-rebuild build --flake .#nixos
sudo nixos-rebuild boot --flake .#nixos
```

Coordinate staging and the next restart with Matt and SpacesOS Install. A boot-only installation preserves the current login and lets the new GDM process discover both sessions. If the new generation fails to boot, select the previous NixOS generation from the boot menu. If Spaces alone fails, choose GNOME at GDM. Removing the module and its input from the host configuration and building another generation removes Spaces.

For development from a checkout, use `scripts/spaces-session nested`, `scripts/dock test` and `scripts/test-messaging`. For a packaged test desktop use `nix build .#session` and `./result/bin/spaces-session nested`. Physical password unlock, lid suspend/resume, file drag-and-drop between specific applications, external displays and the first signed-in ChatGPT launch should be checked at the first hardware login.
