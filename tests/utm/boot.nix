{ modulesPath, ... }:
{
  imports = [ (modulesPath + "/profiles/qemu-guest.nix") ];
  boot.loader.grub.enable = false;
  boot.initrd.availableKernelModules = [ "virtio_pci" "virtio_blk" "virtio_scsi" "virtio_gpu" "xhci_pci" "usbhid" ];
  boot.supportedFilesystems = [ "squashfs" ];
  boot.kernelParams = [ "console=ttyAMA0,115200" "console=tty1" "earlycon" ];
  fileSystems."/" = { device = "/dev/disk/by-label/SpacesData"; fsType = "ext4"; };
  fileSystems."/nix/store" = {
    device = "/dev/disk/by-partlabel/SpacesStore";
    fsType = "squashfs";
    options = [ "ro" ];
    neededForBoot = true;
  };
  # Deliberately no administrative account on this offline appliance.
  users.allowNoPasswordLogin = true;
  users.users.root.hashedPassword = "!";
  boot.initrd.kernelModules = [ "squashfs" "virtio_gpu" ];
  nix.enable = false;
  system.switch.enable = false;
}
