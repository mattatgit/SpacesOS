# Open Studio · Framework and Apple Silicon trial plan

**For SpacesOS Architect and Install.** Use the Framework as the authority and first participant. The second participant runs a nested Spaces desktop inside a disposable graphical ARM64 Linux VM on the Mac. Only the guest needs to initiate a connection across the LAN. The baseline is [#123 at `a83f6fa`](https://github.com/mattatgit/SpacesOS/commit/a83f6faf3d5eb626abeabf904898518a6852e68d). The physical trial awaits approval.

<a id="packaging-decision-for-architecture--design"></a>

## Packaging decision for SpacesOS Architect

The nested preview uses the same [runner](../../session/kwin/package.nix) and simulated session on `x86_64-linux` and `aarch64-linux`. The [root flake](../../flake.nix) exports `kwin-runner` and `arlo-test` on both. The [blur flake](../../experiments/blur/flake.nix) supplies `kwin` and `kscreen` from the existing KDE pin. ARM support is limited to the study. The login, display manager and Moyo player stay outside it.

Use the same reviewed commit on both machines. Run these commands at the repository root **inside Linux**. On the Mac, use the ARM64 Linux guest. Nix on macOS selects Darwin packages. The first build can be large because the simulated session still references the Arlo model wrapper.

```sh
export NIX_CONFIG="${NIX_CONFIG:-}
experimental-features = nix-command flakes"
git rev-parse HEAD
nix eval --raw --impure --expr builtins.currentSystem
nix build --no-link --print-out-paths 'path:.#kwin-runner'
nix build --no-link --print-out-paths 'path:./experiments/blur#kwin^out' 'path:./experiments/blur#kscreen'
nix build --no-link -L 'path:.#kwin-runner.tests.open-studio'
```

Record the build and runtime results separately. The last command checks the packaged simulated Arlo controller, imports the Core network bridge and runs camera and native Spaces.Time and Spaces.Transfer tests offscreen. Nix can reuse a previous result. To repeat an already built check locally on the target, add `--rebuild`. Only a Wayland launch can confirm nested graphics in the guest. See [isolated loopback verification](../../session/kwin/openstudio/NETWORK.md#isolated-verification) for the automated desktop check on a suitable render device.

## Guest and private route

- **VM.** Use UTM’s QEMU backend in **Virtualize** mode with ARM64, UEFI, a disposable disk and the official NixOS 26.11 graphical ARM64 ISO. Install a GNOME Wayland guest on that disk so the Nix store survives a reboot. A proposed starting allocation is 4 vCPUs, 8 GiB RAM and a 64 GiB sparse disk. These sizes are planning estimates. Record the exact ISO filename and SHA-256, UTM version, VM settings and approved Git SHA. Take a clean snapshot after packages and graphics pass and before generating keys. Leave host folder and clipboard sharing off. [NixOS graphical images](https://nixos.org/download/) · [UTM QEMU backend](https://docs.getutm.app/settings-qemu/settings-qemu/)
- **Graphics.** Select a GL-capable virtio display such as `virtio-gpu-gl-pci` and use Mesa’s VirGL/OpenGL path. Use a guest display large enough for the nested window, initially 1920 × 1200 if available. In a guest-terminal Wayland session, check `echo "$XDG_SESSION_TYPE"`, `wayland-info` and the Wayland EGL renderer in `eglinfo`. A visible guest desktop alone does not exercise the nested compositor. The solo launcher opens a 1280 × 800 nested KWin at scale 1.5. Verify readable text, the full canvas, portrait masks, pointer alignment, pan/zoom and Home. Record llvmpipe if software GL is used. A functional result there leaves accelerated performance open. Qt’s raster backend omits shader features used by the study. The automated screenshot path additionally hardcodes a GLES-capable `/dev/dri/renderD128`; the interactive path uses the parent Wayland socket. [UTM Linux graphics](https://docs.getutm.app/guest-support/linux/#graphics-acceleration) · [Qt software adaptation](https://doc.qt.io/qt-6/qtquick-visualcanvas-adaptations-software.html) · [Runner](../../session/kwin/run.py)
- **Network.** Start with UTM **Shared Network** and a virtio NIC. Put the Mac and Framework on the same trusted private LAN. Supply the Framework’s specific RFC1918 IPv4 address and one permitted unprivileged TCP port. Both desktops use that endpoint. The guest can initiate through the Mac’s shared network, so this topology needs no inbound route or port forward to the guest. Check `ip route get "$host_ip"` inside the VM, then test the actual Core handshake. A route alone cannot prove firewall reachability or peer identity. If the path is blocked, record where it failed and return to SpacesOS Architect before any host or firewall changes. [UTM network modes](https://docs.getutm.app/settings-qemu/devices/network/network/)

## Install sequence after approval

Use the same reviewed revision on both machines and current clocks. Complete the guest Wayland preflight above with `scripts/spaces-kwin --open-studio` and exit it. For the shared trial, open a terminal at the repository root on each machine and enter the pinned Core environment:

```sh
nix-shell --extra-experimental-features flakes core/openstudio/shell.nix
```

1. **Mac Linux guest.** Run `python3 -B -m core.openstudio.session_trial guest`. It creates a temporary private key. Read or send the full public device ID to the Framework operator over a trusted channel. Leave this terminal open.
2. **Framework.** Run `python3 -B -m core.openstudio.session_trial host "$host_ip" "$port"` with the chosen Framework LAN address and permitted unprivileged port. Paste the verified guest ID. The helper starts Core, checks the owner's board snapshot and issues one Editor invitation. Append `--role viewer` for a read-only trial.
3. **Exchange and join.** Transfer only the printed `ithos-offer.json` to the guest using the agreed private transfer method. Give the guest the host fingerprint separately, for example by reading it from the Framework display. At the guest prompts, enter the local offer path and the fingerprint. Check the role and type `join`. The helper authenticates with Core, accepts that specific invitation, checks current membership and reads a board snapshot. A different response leaves the invitation pending.
4. **Open Ithos.** Each helper prints a complete desktop command. Run it in a second Wayland terminal at the same checkout on that machine. Keep both helpers open. The guest can relaunch its printed command to reconnect with the same identity.
5. **Finish.** Exit both nested desktops, then press Return in the guest and host helpers. Each removes its temporary profiles. The Framework also stops its listener and removes its database and original offer. Delete the transferred offer copy and revert the clean VM snapshot. Restart at step 1 for fresh identities after a failed or finished trial. After a forced kill, stop any remaining trial listener before deleting only the trial directory identified by the printed offer or profile path.

### Trial observations

Use synthetic artwork and record pass/fail and perceived delay. The first three checks use the guided session. The [extended Core procedure](NETWORK.md#install--later-linux-guest-on-a-mac-trial) gives Install direct host lifecycle and membership controls for the last two.

| Action | Expected observation |
| --- | --- |
| Owner moves Folds while the guest edits the sleeve | Both desktops show both commits. Each keeps its camera. Clicking a portrait visits the peer once, then the two views can move independently. |
| Guest goes to personal Home mid-drag | The owner sees the hold cancel and guest pointer disappear. An owner edit made while the guest is Home is visible when the guest returns to Ithos. |
| Interrupt only the guest client mid-drag and reconnect with its original profile | The owner can continue. The guest receives the committed board on return. The abandoned drag and Follow stay cleared. |
| Stop and restart only the Core host using the same database, address and port | Personal Home works during the outage. Both clients can return to the latest committed board. Neither replays an unacknowledged edit. |
| Remove the Editor via the owner’s headless client, using the current membership ID | Guest re-entry is refused. Reinvite the same person as Viewer using a fresh request ID. After acceptance, entry and camera movement work and a write returns `editor_required` over the Core interface. |

Return the tested revision, guest renderer, route mode, results and any blocker to SpacesOS Architect. Keep profiles, offers and participant diagnostics private.
