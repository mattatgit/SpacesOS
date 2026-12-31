{ self, nixpkgs }:
let
  guest = import ./guest.nix { inherit self; };
  arm = nixpkgs.lib.nixosSystem {
    system = "aarch64-linux";
    modules = [ guest ./boot.nix ];
  };
  pkgs = nixpkgs.legacyPackages.x86_64-linux;
in {
  image = import ./disk.nix { inherit (arm) config pkgs; };
  test = pkgs.testers.runNixOSTest {
    name = "spaces-guest-home";
    qemu.package = pkgs.qemu_kvm;
    nodes.machine = {
      imports = [ guest ];
      environment.etc."spaces-vm-check".text = "disposable";
      virtualisation = {
        memorySize = 6016;
        cores = 4;
        qemu.options = [ "-vga none" "-device virtio-vga-gl,xres=1920,yres=1200" "-display egl-headless,rendernode=/dev/dri/renderD128" ];
      };
      environment.systemPackages = [ pkgs.grim pkgs.wtype pkgs.python3 pkgs.procps ];
    };
    extraPythonPackages = ps: [ ps.pillow ];
    testScript = builtins.readFile ./test.py;
  };
}
