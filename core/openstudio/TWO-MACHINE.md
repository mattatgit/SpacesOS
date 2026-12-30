# Open Studio · Framework and Apple Silicon trial plan

**For Architecture & Design and Install.** Use the Framework as the authority and first participant. The second participant runs a nested Spaces desktop inside a disposable graphical ARM64 Linux VM on the Mac. Only the guest needs to initiate a connection across the LAN. The baseline is [#123 at `a83f6fa`](https://github.com/mattatgit/SpacesOS/commit/a83f6faf3d5eb626abeabf904898518a6852e68d). The physical trial awaits approval.

## Packaging decision for Architecture & Design

Please route a small ARM study-packaging change to Build. Preserve both lock files and the current x86 launcher. The normal launcher resolves three package names for the local Linux system. At the baseline, all three are exported only for `x86_64-linux`. The nested runner also needs the simulated session, which copies Core into the package and substitutes the simulated Arlo controller.

| Launcher dependency | Requested ARM output |
| --- | --- |
| Root flake · `kwin-runner` | Instantiate [the existing runner](../../session/kwin/package.nix) with ARM nixpkgs and the ARM simulated session (`arlo-test`, or the equivalent internal derivation). Preserve its Python, Quickshell and native QML plugin inputs. |
| Blur flake · `kwin^out` | Export the same locked KDE KWin for ARM, retaining the existing version assertion. |
| Blur flake · `kscreen` | Export the same locked `kdePackages.libkscreen` for ARM. The runner uses its `kscreen-doctor` to set the nested output scale. |

**Evidence.** Core evaluated the existing package expressions down to their derivation paths with `system = "aarch64-linux"`, using cached sources for the exact root (`f684076`) and blur (`23bf328`) nixpkgs pins. The runner, simulated session, KWin 6.8.4, libkscreen 6.8.4, Quickshell 0.3.0 and the Spaces.Transfer and Spaces.Time native plugins all evaluated for ARM Linux. The same expressions also evaluated for x86 Linux as a control. Native builds, cache coverage, plugin loading and guest rendering still need verification. The packaged simulated session also references the Arlo model wrapper, so allow for a larger first download than the study alone suggests. The login package, display manager and Moyo player are outside the requested change. [Root outputs](../../flake.nix) · [Blur outputs](../../experiments/blur/flake.nix) · [Launcher](../../scripts/spaces-kwin)

**Build handback.** Supply one immutable client revision for both participants. On an ARM Linux builder, build the three outputs below. Check that the runner starts its simulated shell, the Core bridge loads, and nested KWin can display the board. Check the existing x86 launcher as a regression. A Mac running Nix directly resolves Darwin packages. These commands belong **inside Linux**, at the repository root.

```sh
export NIX_CONFIG="${NIX_CONFIG:-}
experimental-features = nix-command flakes"
nix eval --raw --impure --expr builtins.currentSystem
nix build --no-link --print-out-paths 'path:.#kwin-runner'
nix build --no-link --print-out-paths 'path:./experiments/blur#kwin^out' 'path:./experiments/blur#kscreen'
```

## Guest and private route

- **VM.** Use UTM’s QEMU backend in **Virtualize** mode with ARM64, UEFI, a disposable disk and the official NixOS 26.11 graphical ARM64 ISO. Install a GNOME Wayland guest on that disk so the Nix store survives a reboot. A proposed starting allocation is 4 vCPUs, 8 GiB RAM and a 64 GiB sparse disk. These sizes are planning estimates. Record the exact ISO filename and SHA-256, UTM version, VM settings and approved Git SHA. Take a clean snapshot after packages and graphics pass and before generating keys. Leave host folder and clipboard sharing off. [NixOS graphical images](https://nixos.org/download/) · [UTM QEMU backend](https://docs.getutm.app/settings-qemu/settings-qemu/)
- **Graphics.** Select a GL-capable virtio display such as `virtio-gpu-gl-pci` and use Mesa’s VirGL/OpenGL path. Use a guest display large enough for the nested window, initially 1920 × 1200 if available. In a guest-terminal Wayland session, check `echo "$XDG_SESSION_TYPE"`, `wayland-info` and the Wayland EGL renderer in `eglinfo`. A visible guest desktop alone does not exercise the nested compositor. The solo launcher opens a 1280 × 800 nested KWin at scale 1.5. Verify readable text, the full canvas, portrait masks, pointer alignment, pan/zoom and Home. Record llvmpipe if software GL is used. A functional result there leaves accelerated performance open. Qt’s raster backend omits shader features used by the study. The automated screenshot path additionally hardcodes a GLES-capable `/dev/dri/renderD128`; the interactive path uses the parent Wayland socket. [UTM Linux graphics](https://docs.getutm.app/guest-support/linux/#graphics-acceleration) · [Qt software adaptation](https://doc.qt.io/qt-6/qtquick-visualcanvas-adaptations-software.html) · [Runner](../../session/kwin/run.py)
- **Network.** Start with UTM **Shared Network** and a virtio NIC. Put the Mac and Framework on the same trusted private LAN. Supply the Framework’s specific RFC1918 IPv4 address and one permitted unprivileged TCP port. Both desktops use that endpoint. The guest can initiate through the Mac’s shared network, so this topology needs no inbound route or port forward to the guest. Check `ip route get "$host_ip"` inside the VM, then test the actual Core handshake. A route alone cannot prove firewall reachability or peer identity. If the path is blocked, record where it failed and return to Architecture & Design before any host or firewall changes. [UTM network modes](https://docs.getutm.app/settings-qemu/devices/network/network/)

## Install sequence after approval

1. **Preflight locally.** Use the approved checkout on both sides. Build or fetch packages before switching to an isolated trial network. With the Framework’s everyday session left running, reserve a separate nested study on each side. From a Wayland terminal on the ARM guest, launch `scripts/spaces-kwin --open-studio`, exercise the board and exit. This checks the local graphics path independently of remote identity and routing. Use normal motion first. The earlier accepted loopback and split-namespace evidence was on one machine.
2. **Create disposable identities.** From each checkout, enter the locked Python environment with `nix-shell --extra-experimental-features flakes core/openstudio/shell.nix`. Check that both clocks are current. Set `scratch=$(mktemp -d)` on each machine and keep that path for its later terminals. Use the [Core provisioning procedure](NETWORK.md#install--later-linux-guest-on-a-mac-trial). Generate the guest key **on the guest**. Compare its public device ID over a trusted separate channel before the Framework issues its certificate. Return only `identity.pem` and `host.pem` to the guest and compare the host fingerprint there. Keep the guest key, the Framework owner key and host database on their respective machines.
3. **Prove access before graphics.** Start `python3 -B -m core.openstudio.network serve "$scratch/trial/host" "$host_ip" "$port"` on the Framework in the Core Python environment. Keep it running. Use the two headless clients to verify `ready`, both distinct person IDs, a refused guest entry before acceptance, then one Editor invitation and acceptance. Close those clients. The guest’s absolute profile path is its locally created `remote` directory. The Framework’s is `trial/first`.
4. **Start one desktop per machine.** Set `profile` separately in each parent Wayland terminal. Run the commands below on their indicated machines. Each takes only that participant’s profile. The sample names select artwork. The verified device and membership determine access. [Solo desktop contract](../../session/kwin/openstudio/NETWORK.md#install--one-desktop-per-participant)

   ```sh
   # Framework
   scripts/spaces-kwin --open-studio-client "$host_ip" "$port" "$profile" iris
   # Linux VM on the Mac
   scripts/spaces-kwin --open-studio-client "$host_ip" "$port" "$profile" leo
   ```

5. **Exercise the shared Space.** Use synthetic artwork and note pass/fail for each observation. Record perceived input and render delay separately.

   | Action | Expected observation |
   | --- | --- |
   | Owner moves Folds while the guest edits the sleeve | Both desktops show both commits. Each keeps its camera. Clicking a portrait visits the peer once, then the two views can move independently. |
   | Guest goes to personal Home mid-drag | The owner sees the hold cancel and guest pointer disappear. An owner edit made while the guest is Home is visible when the guest returns to Ithos. |
   | Interrupt only the guest client mid-drag and reconnect with its original profile | The owner can continue. The guest receives the committed board on return. The abandoned drag and Follow stay cleared. |
   | Stop and restart only the Core host using the same database, address and port | Personal Home works during the outage. Both clients can return to the latest committed board. Neither replays an unacknowledged edit. |
   | Remove the Editor via the owner’s headless client, using the current membership ID | Guest re-entry is refused. Reinvite the same person as Viewer using a fresh request ID. After acceptance, entry and camera movement work and a write returns `editor_required` over the Core interface. |

6. **Exit and clean up.** Use **Exit study** or `scripts/spaces-kwin --stop` in each respective parent, stop the separately started Core host and check that its port is released. Remove only the trial profiles, database, public exchange copies and scratch directories. Delete the disposable VM disk or revert the clean snapshot. Keep keys, network details, logs and captures private. Return the tested revision, guest renderer, route mode, result and any blocker to Architecture & Design.
