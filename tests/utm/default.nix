{ self, nixpkgs, lowResolution ? false }:
let
  guest = import ./guest.nix { inherit self; };
  arm = nixpkgs.lib.nixosSystem {
    system = "aarch64-linux";
    modules = [ guest ./boot.nix ];
  };
  testWidth = if lowResolution then "1280" else "1920";
  testHeight = if lowResolution then "800" else "1200";
  pkgs = nixpkgs.legacyPackages.x86_64-linux;
in {
  image = import ./disk.nix { inherit (arm) config pkgs; };
  test = pkgs.testers.runNixOSTest {
    name = "spaces-guest-home";
    qemu.package = pkgs.qemu_kvm;
    nodes.machine = {
      imports = [ (import ./guest.nix { inherit self; mode = "${testWidth}x${testHeight}"; }) ];
      environment.etc."spaces-vm-check".text = "disposable";
      virtualisation = {
        memorySize = 6016;
        cores = 4;
        qemu.options = [
          "-vga none"
          "-device virtio-vga-gl,xres=${testWidth},yres=${testHeight}"
          "-display egl-headless,rendernode=/dev/dri/renderD128"
        ];
      };
      environment.systemPackages = [ pkgs.grim pkgs.wtype pkgs.python3 pkgs.procps ];
    };
    extraPythonPackages = ps: [ ps.pillow ];
    testScript = "expected_scale = ${if lowResolution then "1.0" else "1.5"}\n" + builtins.readFile ./test.py;
  };
}
