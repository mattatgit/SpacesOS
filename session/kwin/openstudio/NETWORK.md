# Open Studio 05 · two networked Ithos desktops

[Build handoff #121](https://github.com/mattatgit/SpacesOS/issues/121) combines the [Framed 02 desktop and adapter](CORE.md) at `cd0a90b` with [Core’s private network client](../../../core/openstudio/NETWORK.md) at `2f4da7f`. This is a disposable nested KWin study. Earlier [standalone](README.md) and [local Core](CORE.md) launches remain available.

## Run the pair on loopback

From the review checkout in a Wayland session, run `scripts/spaces-kwin --open-studio-network`. Two windows open. Switch between them with the parent desktop’s window switcher.

1. On the Iris desktop, use **All** to find the distant pink Folds print. Pick it up. On Leo’s desktop, type a new sleeve title and hover over blue. Only Leo sees the draft and colour preview. Press Return and click the swatch, then place Folds.
2. On Leo’s desktop, choose **All** and click Iris’s portrait to visit Folds once. Both people can move on independently. The house recentres Ithos. Right-click a portrait to follow and press Escape to stop.
3. On Iris’s desktop, right-click Solstice, choose **Pick up** and go to **Home** through the Spaces dock before placing it. Solstice returns to its previous position. Change the sleeve to green on Leo’s desktop, then return Iris to Ithos.
4. **Exit both desktops** or close either window to discard the trial. From another terminal in the same parent session, `scripts/spaces-kwin --stop` also works if the nested UI stalls.

The paired launcher creates a private temporary directory, provisions synthetic identities and starts one host on an ephemeral loopback port. It uses Core’s invitation and acceptance operations once. The owner and editor have the same display name. Core identifies each person by ID and each live connection by presence ID. The portrait label adds a distinguishing person ID prefix when names match. Iris and Leo identify the two sample desktops and their artwork.

## Install · one desktop per participant

For a later approved trial, follow [Core’s device and invitation procedure](../../../core/openstudio/NETWORK.md#install--later-linux-guest-on-a-mac-trial) through acceptance. Keep synthetic profiles in private temporary directories **outside the checkout**. Verify each device and the host fingerprint separately. Leave the host running and close the invitation clients. Each desktop needs only the supplied private IPv4 address, port and absolute path to its own verified client profile.

```sh
scripts/spaces-kwin --open-studio-client "$host_ip" "$port" "$profile" iris
```

Use `leo` as the last argument on the other desktop, with that person’s own profile. The last argument selects the sample portrait and colour. It cannot grant membership or a role. Each parent runtime accepts one study. **Exit study**, closing the outer window or `scripts/spaces-kwin --stop` in that parent ends only this desktop. The caller owns the supplied profile and host lifecycle. No system installation, login change or network configuration is required by the launcher.

## What crosses the connection

- Each [desktop bridge](network_client.py) starts one Core TLS client. It receives one profile and address and exposes only the existing local visibility and board sockets to its shell. The [paired host launcher](network_study.py) owns provisioning, invitations and host recovery. Solo launch never starts it.
- Each desktop gets its own KWin, Quickshell, session bus, temporary Home, settings and camera. Only Core’s shared board commands and presence cross the link. Local draft text, preview colours, focus, personal files and sidebar selection stay local. As with the earlier studies, processes sharing an OS user trust that user.
- Home hides the board immediately. A completed drop drains once on its original connection. Leaving mid-move cancels it. On disconnect, each bridge clears stale work, holds and Follow, then reconnects with the same verified profile. It checks membership and requests a fresh snapshot only when Ithos is selected. Unacknowledged actions are never replayed. A revoked device stays out.
- The loopback study restarts an interrupted host with the same database and port. Solo clients wait for their supplied host to return. Personal Home remains available. There is no offline editing or account recovery UI.

## Isolated verification

Use the [virtual display requirements](../README.md). Keep captures outside the repository. Only the automated run uses private control pipes for interruption, removal, readmission and revocation.

```sh
nix develop --command python3 -B -m unittest session.kwin.openstudio.test_network_link session.kwin.openstudio.test_core_link core.openstudio.test_network core.openstudio.test_service
review=$(mktemp -d)
scripts/spaces-kwin --check-open-studio-network "$review/normal"
SPACES_REDUCED_MOTION=1 scripts/spaces-kwin --check-open-studio-network "$review/reduced"
```

Add `SPACES_RECORD_UI=1` to the check to record both virtual displays. The check verifies concurrent work, private previews, a single visit, Home, live client loss mid-drag, a peer edit during the interruption, host restart, a fresh snapshot, removal, Viewer restrictions and revocation. The adapter tests repeat the [delayed release and lost-receipt regressions](CORE.md#focused-adapter-regressions) over TLS. Core’s network heartbeat keeps a quiet subscription alive, so the idle-publisher expiry test remains specific to the local pipe transport.

The review used two separate virtual displays on one Linux kernel. The primary walkthrough ran over loopback. A second run put the host and one independently launched desktop in one disposable network namespace and the other desktop in another. A private virtual Ethernet pair connected them with no external route. Both displays showed the same sleeve colour change. This checks the client boundary and routing on one machine. Physical networking and a second machine remain untested.
