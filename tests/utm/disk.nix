{ pkgs, config }:
let
  # Populate ordinary files only. No host block device, mount, loopback,
  # guest credentials or KVM access is needed to produce the disk.
  store = pkgs.callPackage (pkgs.path + "/nixos/lib/make-squashfs.nix") {
    storeContents = [ config.system.build.toplevel ];
    comp = "zstd -Xcompression-level 8";
  };
  name = "SpacesOS-Home-01-arm64.qcow2";
in pkgs.runCommand "spaces-home-arm64" {
  nativeBuildInputs = with pkgs; [ dosfstools mtools e2fsprogs util-linux qemu-utils ];
  passthru.toplevel = config.system.build.toplevel;
} ''
  set -euo pipefail
  mkdir "$out"
  truncate -s 384M esp
  mkfs.vfat -F 32 -n ESP esp
  mmd -i esp ::/EFI ::/EFI/BOOT
  mcopy -i esp ${config.system.build.uki}/${config.system.boot.loader.ukiFile} ::/EFI/BOOT/BOOTAA64.EFI
  truncate -s 8192M data
  mkfs.ext4 -q -F -L SpacesData -E lazy_itable_init=1,lazy_journal_init=1 data
  size=$(( ($(stat -c %s ${store}) + 1048575) / 1048576 ))
  root=$(( 385 + size ))
  truncate -s "$((root + 8193))M" disk.raw
  sfdisk disk.raw <<EOF
  label: gpt
  start=2048, size=786432, type=U, name=ESP
  start=788480, size=$((size * 2048)), type=L, name=SpacesStore
  start=$((root * 2048)), size=16777216, type=L, name=SpacesData
  EOF
  dd if=esp of=disk.raw bs=1M seek=1 conv=notrunc,sparse status=none
  dd if=${store} of=disk.raw bs=1M seek=385 conv=notrunc,sparse status=none
  dd if=data of=disk.raw bs=1M seek="$root" conv=notrunc,sparse status=none
  sfdisk --verify disk.raw
  qemu-img convert -f raw -O qcow2 disk.raw "$out/${name}"
  cd "$out"
  qemu-img check ${name}
  sha256sum ${name} > SHA256SUMS
''
