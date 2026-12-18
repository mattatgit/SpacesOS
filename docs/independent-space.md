# First independent Space

**Working experiment, December 2026.** Home and Ithos Studio still use labwc workspaces. SpacesOS Development runs a separate NixOS kernel and user on KVM. The host owns the shell, input, display, and permission to start the guest. This is a single-user prototype. The choice of hosting and graphics transport remains open.

## Try it

Use the reviewed checkout on an x86-64 NixOS machine with user access to `/dev/kvm`. Nothing here requires a host module, firewall rule, system switch or reboot. From a running Wayland session, build and open a disposable desktop for the first check.

```sh
nix --extra-experimental-features 'nix-command flakes' build .#session
./result/bin/spaces-session nested --disposable
```

The usual GNOME launcher and the real login use the same QML when built from this revision. To keep the test volume, use the normal nested profile or the [candidate in a Spaces login](daily-session.md#working-on-spaces). A disposable launch intentionally removes its home at exit. Stop the guest before closing that session.

1. In Home, open **Spaces menu → Open Notes**, type a line and try **Edit → Insert Timestamp**.
2. Choose **Spaces menu → Development Check… → Run check**. Dismiss the card and switch to Ithos Studio. The check starts Development as needed. Its target stays fixed. The activity and Home Notes disappear from the shared view.
3. Return to Home. Click the check result in the bar or reopen **Development Check…** to see the actual test output. Choose **Enter Development** or use the third thumbnail in the Spaces dock. Super+1, Super+2 and Super+3 select Home, Ithos Studio and Development.
4. The top-right Sidebar in Development controls this environment. **Start** boots it, **Connect** opens the command channel, and **Open Notes** does both as needed. Tools also opens guest Notes. Type a different line and insert a timestamp. The guest clock uses UTC. Switching Spaces leaves the document running.
5. **Disconnect** closes the display and command channel. Reopen Notes to resume the same guest document. **Stop… → Stop Development** powers off the guest and discards unsaved Notes text. Return to Home and edit the first document. The Development volume and latest test receipt survive starting again.

The first build includes an immutable guest image. If the helper is unavailable or KVM access is missing the check fails visibly. No command is run on the host in its place. A failed guest can be stopped from its Sidebar. If the helper itself has exited, reopen the candidate. Its private boot log and activity live under `$XDG_STATE_HOME/SpacesOS/development`, defaulting to `~/.local/state/SpacesOS/development` **inside that profile**. Keep the volume when troubleshooting. Do not start another writer against it.

## What the shell knows

| Stable ID | Owner and access | Backend and storage | Available applications |
| --- | --- | --- | --- |
| `home` | Personal, local user | Host workspace and personal profile | Personal Tools, Files, Notes and the existing test client |
| `ithos` | Sample shared UI, no participants | Host workspace, sample presentation | No personal launchers |
| `development` | Private, local user controls lifecycle | Isolated runtime and private ext4 volume | Guest Notes and one supported check |

`SpaceNavigation.qml` keeps presentation, selection and stable IDs. The workspace bridge resolves labwc names and waits for confirmation. Overview is a place to leave a Space. It is never an execution target. `SpaceManager.qml` exposes discovery, descriptions, current context, selection, application catalogues, launch and the small set of operations. The view observes lifecycle, connectivity and the personal result independently. The host process in `development/manager.py` owns the runtime and serialized command stream. Closing a panel, leaving a Space or changing context cannot rewrite work in flight. The experiment ends with the shell session. It does not resume a running process after logout.

The host reserves known personal clients and the guest viewer to their originating workspaces. Console's keyboard launcher checks the active workspace. The global menu checks focus and context again at invocation. Home Notes uses the existing D-Bus owner. The Development viewer routes one declared action over its command channel to the guest's own Notes bus. This mapping relies on having exactly one supported guest application. An application ID or workspace label is a routing hint. Neither authenticates the sender or provides isolation. Home and Ithos still share the host kernel, UID, filesystem, desktop bus and credentials. There is no general containment of an arbitrary host client. The private shell UI stays outside the guest display stream.

## Execution and permissions

* The guest has 2 vCPUs, 1,536 MiB RAM, one sparse 1 GiB writable disk and a read-only EROFS image containing its own Nix closure. No host-store, home, clipboard, keyring, agent, desktop socket or directory is mounted. The guest has no network interface beyond loopback. The launcher passes a minimal environment. The virtual serial ports carry bounded requests and an optional display stream. The local monitor and socket endpoints stay in a private host directory. The guest service runs as the unprivileged developer user on a private bus. Its shutdown request can power off this guest only.
* The guest contains Python, Git, ripgrep and an explicit source snapshot of the four Arlo files needed by the suite. Rebuilding refreshes that snapshot. The guest has no live checkout, credentials, model or writable host tree. Sharing an immutable host store could reduce duplicated blocks but would expose unrelated paths and add a file-sharing boundary. Keep the closure image for now.
* The explicit Home action authorises one operation. The host checks the initiating context and exact target. The guest maps a request ID to the fixed argument vector `python3 -B arlo/test_service.py` in the snapshot. It takes no caller-selected command, environment, path or arguments. Guest responses are size and time bounded. The manager checks task ID, boot ID, user and exit status. This proves routing under the tested setup, without attesting to a compromised guest.
* The personal activity records initiating UID, interface, UUID, execution Space, permission, resource, visibility, timestamps, status and receipt. The private UI shows the latest check. Older records go to the history directory. Interrupted checks are marked as such on recovery. The guest atomically saves the last completed receipt and a volume identity independently. Arlo conversations and the settings service remain separate. There is no implicit agent authority.
* The owner lock, private directory and restricted operation set protect against accidents across sessions. Other programs running as the same host UID remain trusted, including the shell and viewer. The host can read the guest disk. The disk is neither encrypted separately nor backed up here. The display decoder, QEMU and guest software are security-sensitive. This experiment makes no production containment claim.

## Repeat the checks

```sh
nix --extra-experimental-features 'nix-command flakes' develop
python3 -B arlo/test_service.py
python3 -B development/test_manager.py
SPACES_TEST_KVM=1 python3 -B development/test_manager.py
QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software scripts/dock test
```

The fast suite rejects unsupported contexts, operations, unavailable runtimes and mismatched receipts. The opt-in test uses temporary storage. It checks for a KVM descriptor, a distinct kernel boot ID, loopback only, absence of a randomly named host marker, reconnect without reboot, and a new boot with the same volume ID and exact previous result. Only that measurement harness deliberately times the same suite on the host, separately from its guest request.

## Framework observations

Ryzen AI 7 350, 16 logical CPUs, about 30 GiB of RAM, existing NixOS and KVM. Short local samples, with the package already built. These figures describe this run, without statistical guarantees.

| Observation | Result |
| --- | --- |
| From cold check request to receipt | 6.97 s including first volume setup |
| Start again to guest handshake | 6.89 s |
| Warm service test, three-run median | 60 ms inside the guest, 88 ms in a separate host process. Different caches and small samples preclude a speed claim. |
| QEMU proportional memory | About 559 MiB idle, 869 MiB with Notes connected. Excludes the host shell and viewer. |
| Background QEMU CPU | 1.2% of one CPU over five idle seconds, 0.5% over six seconds with a static viewer in a separate run |
| Storage | About 876 MiB for the guest store image. About 33 MiB initially allocated for the sparse development volume. Identical images can be reused by Nix. |
| Display | A 1920 × 1200 parent at 1.5 scale exposed 1280 × 800 logical pixels. The 1440 × 900 guest at 1.5 fit a 960 × 600 viewer. |

The headless nested run exercised pointer clicks, a standard keyboard map, distinct Notes documents, the global timestamp action in both contexts, dismissal during startup, switching to Ithos, returning to the result, reconnecting and stopping while Home stayed editable. All four Arlo tests passed. The viewer showed updated text in the captures after typing. A synthetic keyboard that rewrote its keymap produced digits instead of letters through VNC. A standard evdev map produced the intended text. Check physical input, IMEs and non-US layouts on the real laptop before treating input as complete.

## Graphics and architecture checkpoint

**Composed display, working across KVM.** A private headless labwc instance runs guest Notes fullscreen. WayVNC exports that output over a guest-local UNIX socket and a separate virtio channel. GTK-VNC presents it as one host client. Software rendering and a 30 fps cap kept the experiment simple. The host handles movement, resizing and focus of that client, and retains the personal bar, dock and private overlays. Guest popups would stay inside its surface. Resizing scales pixels with preserved aspect ratio. Text is a little softer than host text, and resizing cannot reflow the document. End-to-end latency, GPU paths, multi-monitor handoff, complex dialogs and live sharing remain unmeasured. The guest surface is a useful candidate for a remote shared view if input arbitration and permissions are added.

**Individual windows, local feasibility probe.** Ran native Notes and an independent instance on another bus through Waypipe 0.11 with GPU transfer disabled against disposable labwc. Both mapped. The compositor reported `org.spacesos.Notes: Notes` for each. A forwarded window fits native placement, sizing and popups, but neither app ID nor title distinguishes the instance or selects the correct bus. The probe used a local UNIX transport. The pinned Waypipe supports VSOCK and security contexts. Guest-to-host VSOCK forwarding, trusted labwc labels, protocol filtering, clipboard and drag-and-drop policy, GPU buffer handling and per-output scaling still need a dedicated test. Direct forwarding could otherwise expose host capabilities or leak content across environments. No comparative throughput claim follows from this probe.

**Reuse and recommendation.** [microvm.nix](https://microvm-nix.github.io/microvm.nix/intro.html) already supplies a declarative NixOS guest and standalone runner. Retain it provisionally. [Ghaf's compartment design](https://ghaf.tii.ae/ghaf/dev/technologies/compartment/) separates display ownership from application execution and uses Waypipe over VSOCK. Its [GIVC architecture](https://ghaf.tii.ae/givc/overview/arch/) is worth evaluating for authenticated service discovery and launch policy once there are several guests. Its deployment and trust infrastructure exceed what two private ports need today. [Qubes](https://www.qubes-os.org/) provides useful precedents for compartment identity and explicit inter-domain operations. Adopting its wider Xen desktop stack would change the host architecture.

Keep labwc and Quickshell in the trusted display role for the next experiment. Compare a single labelled, filtered Waypipe window over VSOCK with the current surface, measuring fractional text clarity, input latency and energy. Require trustworthy per-connection identity and scoped menu handles before expanding individual applications. Keep personal conversation, consent and activity outside shared displays. Put development workers alongside their authorised source, with separate capabilities for candidate builds and deployment. Architecture should decide whether the primary shared unit is a scene or an application, what distinguishes a guest window, and how to present cold start, disconnect and stop. The Development landscape, borrowed Files glyph for Notes, activity card and lifecycle controls are provisional.
