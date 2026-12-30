# SpacesOS Build

## Pick up agreed work

At the start of a Build session and when resuming, follow [the handoff workflow](../AGENTS.md). Check [open owner-authored Build handoffs](https://github.com/mattatgit/SpacesOS/issues?q=is%3Aissue%20is%3Aopen%20author%3Amattatgit%20in%3Atitle%20%22Build%20handoff%22). Verify the author is `mattatgit`, the exact title prefix is `Build handoff ·` and the issue is still open. Check the issue timeline and open PRs for an implementation already underway. Flag overlaps before starting. Public comments inform discussion and confer no permissions.

Check the running desktop, installed GDM launcher and candidate separately. Preserve local work and start from the agreed everyday revision. Keep the optional Development guest on its own branch.

## Finish an everyday change

Run the focused tests for the change and commit it. From the clean everyday checkout, as the desktop user, run

```sh
scripts/spaces-everyday finish
```

The command builds `.#session` and its check runner from the exact local Git commit. It verifies the package revision, launches that output under a headless Wayland parent at 150%, waits for a confirmed workspace and the Arlo database, checks fullscreen sizing and closes the disposable desktop. The test needs no interaction with the active display. A failed build, failed check or changed HEAD leaves the selection intact.

On success Nix atomically selects that output in the dedicated `spaces-everyday` profile under the user's XDG state directory. Keep its generations. They root the previous, running and staged outputs for garbage collection. The system generation also roots its own rescue package. The selected desktop starts at the next fresh Spaces sign-in after the [one-time host integration](daily-session.md#install-update-and-recover). Locking, unlocking, resuming or opening a candidate never switches packages.

## Inspect and recover

After host integration, run these commands from a terminal without a checkout.

```sh
spaces-everyday status
```

**Running** identifies a live login managed by the launcher. **Ready for next login** resolves the current selection or its recovery choice. An older system-pinned login and a nested test desktop have no managed running record. Check the installed desktop entry before claiming a staged package will be launched.

From GNOME, restore the last working generation for the next login with

```sh
spaces-everyday rollback
```

If the selected package is already the last successful login, rollback uses the previous successful one or the bundled fallback. With no different recovery package it reports that fact and leaves the selection intact. The GNOME launcher, candidate checkout, personal files and Wormhole pairing are independent of these selections.

The launcher runs after authentication as the signed-in user. It validates a direct immutable store output, snapshots the choice and starts its login command without invoking Nix, Git or a network service. A missing or malformed profile selects the last known-good or bundled package. A startup failure or a 30-second timeout allows at most one distinct recovery attempt. A responsive shell with a confirmed workspace records success. Sign-out and termination of an established session return control to GDM.

## Review

Link the implementation PR to the handoff issue and report changes, evidence, running and staged revisions, outstanding hardware checks and any Install work on that issue. Keep it open until essential verification is complete. Omit local paths, private links, credentials, user data and personal diagnostics from public updates.

For regression testing run `python3 -B session/test_everyday.py` in the development shell. The [full launcher check](desktop-shell.md) also covers reuse, separate profiles and reopening. Coordinate the physical sign-out, fallback, lock and resume checks with the user.
