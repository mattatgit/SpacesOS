# Spaces Home 02 for Apple Silicon

A local, offline desktop study. One independent copy per person. No Core server,
real login, shared identities or routes to another computer. Use disposable
sample content. Anyone with the disk can open the preview. It has no disk
encryption or login challenge.

## Install review on Mac

1. Download the review artifact while signed in to GitHub. Unzip it. Compare
   the disk's SHA-256 with the value in the handback. On macOS the optional
   verification command in the extracted folder is `shasum -a 256 -c SHA256SUMS`.
   Keep this original clean and import a fresh copy for each VM.
2. In UTM create a **Virtualize → Linux** VM using QEMU on Apple Silicon.
   Choose ARM64 (virt), UEFI, four CPUs and 6–8 GB memory. Skip the installer
   ISO. In the VM settings remove the new blank drive and import the supplied
   QCOW2 disk as the first VirtIO drive. Keep UEFI enabled with Secure Boot off.
   Set the display to **virtio-gpu-gl-pci** with hardware OpenGL acceleration
   and use a USB tablet. Leave network, shared directories, clipboard sharing
   and USB passthrough off. Do not attach any physical drive.
3. Start the VM. It should boot directly to the Spaces launcher. Choose
   **Open Spaces** or press Return. The desktop opens in a window. At the
   1920 × 1200 guest mode the nested desktop uses 150%. Smaller displays use
   125% from 1480 px and 100% below that. Resize the desktop by its border,
   or hold Alt and drag with the secondary button.
4. In Home use Tools → Notes to type a sample. This is the preview editor.
   Its buffer and sample files are temporary. Home and Local Ithos have
   separate persistent settings on this VM. Controls and services are simulated.
5. With the guest focused, **Ctrl+Alt+Enter** (Control+Option+Return) toggles
   the desktop within the guest. Use UTM's own full-screen control for the
   Mac window. **Exit Spaces** in the top bar returns to the guest launcher.
   **Ctrl+Alt+Q** is handled outside KWin if it stops responding.
   Try **Local Ithos** separately for the simulated canvas. Choose
   **Shut down VM** from the launcher to return to macOS.

If the launcher reports a missing GL display, shut down and check the display
device and acceleration. A basic framebuffer can show the launcher. Nested KWin needs a render device
and DMA-BUF support. The guest checks the negotiated VirtIO VirGL feature
even when a 2D-only device exposes a render node. See
[UTM Linux graphics](https://docs.getutm.app/guest-support/linux/#graphics-acceleration).
If the entire VM stops responding, use UTM's stop control. Unsaved edits
can be lost. Re-import a fresh copy for a reset. Remove the powered-off VM in
UTM and delete its disk copies to remove all guest state. No host boot change.

## Short Mac retest

Use a fresh copy of Home 02 with the same accelerated display and USB tablet
as Home 01. Leave the old VM powered off and intact.

1. Check for one upright arrow on the launcher. Move through the outer title
   and Spaces bar to Tools. Click directly on Tools and open Notes.
2. Drag the right edge of Notes towards the side of the display and back.
   Toggle **Ctrl+Alt+Enter** and repeat on the left. Check that the pointer
   stays centred on the moving edge. Exit and briefly check Local Ithos.
3. If text looks pixelated, compare the same stationary text with UTM's
   window at native pixel size and fitted to the Mac window. Record whether
   [Retina Mode and display scaling](https://docs.getutm.app/settings-qemu/devices/display/#scaling)
   change it. Keep OpenGL enabled. No shared folders or guest agent required.

The outer compositor draws the cursor into the guest frame so the viewer
doesn't have to position a separate VirtIO sprite. The preview keeps KWin's
normal cursor handoff to the parent. Forcing both layers to draw cursors can
leave a stale arrow when leaving the nested window. The guest uses the same
24 logical pixel Adwaita theme as KWin. Its private KWayland change delivers
the initial position on entry even when a tablet clicks without moving again.
The launcher loads the original mark at GTK's buffer scale.

## Build and reproduce

On an aarch64-linux Nix builder with flakes enabled, from the reviewed commit:

```sh
nix build --no-write-lock-file .#utm-home
(cd result && sha256sum -c SHA256SUMS)
```

The output contains a versioned disk and SHA256SUMS. The EFI boot image,
read-only Nix store and empty 8 GiB data filesystem are assembled using ordinary
files. Filesystem IDs are generated at build time. Verify the specific artifact,
as independent builds can have different checksums. Machine ID and writable
state are created inside each guest. Do not distribute a booted copy.

The ARM smoke check uses QEMU TCG, AAVMF, Python and Pillow. Pass the disk and
the firmware FV directory to `python3 tests/utm/boot.py`. It writes a disposable
overlay and verifies the launcher and cursor pixels at two absolute tablet
positions. This check exercises no GL path.
The separate x86_64 test uses the same guest module and launcher with a
virtual GPU, KVM and a render node. It does not boot the ARM image.

```sh
for target in utm-home-driver utm-home-driver-100; do
  driver=$(nix build --no-link --print-out-paths ".#$target") || exit 1
  out=$(mktemp -d)
  (cd "$out" && mkdir evidence && WAYLAND_DISPLAY=isolated-unused XDG_RUNTIME_DIR="$out" TMPDIR="$out" "$driver/bin/nixos-test-driver" -o "$out/evidence") || exit 1
done
```

The drivers use a QEMU USB tablet at 1920 × 1200 (150%) and 1280 × 800
(100%). Both yield 1280 × 800 logical pixels. Check the arrow against the
background, the first click after entering Home, and both resize boundaries
in the saved guest frames. Keep the evidence private. Neither test establishes macOS rendering, interaction
latency, key capture or UTM import compatibility. These need separate review.
