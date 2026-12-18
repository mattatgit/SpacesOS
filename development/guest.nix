{ nixpkgs, microvm, system }:
let
  pkgs = nixpkgs.legacyPackages.${system};
  snapshot = pkgs.runCommand "development-source" {} ''
    mkdir -p $out/arlo
    cp ${../arlo/test_service.py} $out/arlo/test_service.py
    cp ${../arlo/service.py} $out/arlo/service.py
    cp ${../arlo/store.py} $out/arlo/store.py
    cp ${../arlo/provider.py} $out/arlo/provider.py
  '';
  guest = nixpkgs.lib.nixosSystem {
    inherit system;
    modules = [
      microvm.nixosModules.microvm
      ({ ... }: {
        networking.hostName = "spaces-development";
        system.stateVersion = "26.05";
        networking.useDHCP = false;
        microvm = {
          hypervisor = "qemu";
          mem = 1536;
          vcpu = 2;
          interfaces = [];
          shares = [];
          socket = "monitor.sock";
          volumes = [{ image = "development.img"; mountPoint = "/work"; size = 1024; }];
          qemu.extraArgs = [
            "-device" "virtio-serial-device"
            "-chardev" "socket,id=requests,path=requests.sock,server=on,wait=off"
            "-device" "virtserialport,chardev=requests,name=spaces.requests"
            "-chardev" "socket,id=screen,path=screen.sock,server=on,wait=off"
            "-device" "virtserialport,chardev=screen,name=spaces.screen"
          ];
        };
        boot.kernelModules = [ "virtio_console" ];
        users.groups.developer = {};
        users.users.developer = {
          isNormalUser = true;
          uid = 1000;
          group = "developer";
          home = "/work/developer";
        };
        services.udev.extraRules = ''
          SUBSYSTEM=="virtio-ports", ATTR{name}=="spaces.*", OWNER="developer", MODE="0600"
        '';
        environment.systemPackages = with pkgs; [ python3 gitMinimal ripgrep ];
        fonts.packages = [ pkgs.dejavu_fonts ];
        systemd.paths.spaces-stop = {
          wantedBy = [ "multi-user.target" ];
          pathConfig.PathExists = "/run/spaces/shutdown";
        };
        systemd.services.spaces-stop = {
          serviceConfig.Type = "oneshot";
          script = "systemctl --no-block poweroff";
        };
        systemd.services.spaces-guest = {
          wantedBy = [ "multi-user.target" ];
          requires = [ "work.mount" ];
          after = [ "work.mount" ];
          path = with pkgs; [ python3 gjs dbus glib labwc wayvnc wlr-randr coreutils ];
          environment = {
            GI_TYPELIB_PATH = import ../session/typelib-path.nix pkgs;
            XDG_RUNTIME_DIR = "/run/spaces";
            WLR_BACKENDS = "headless";
            WLR_HEADLESS_OUTPUTS = "1";
            WLR_RENDERER = "pixman";
            GDK_BACKEND = "wayland";
            XDG_CURRENT_DESKTOP = "labwc";
            LABWC_UPDATE_ACTIVATION_ENV = "0";
            HOME = "/work/developer";
          };
          serviceConfig = {
            User = "developer";
            RuntimeDirectory = "spaces";
            RuntimeDirectoryMode = "0700";
            ExecStartPre = "+${pkgs.coreutils}/bin/install -d -o developer -g developer -m700 /work/developer";
            StandardError = "journal+console";
            ExecStart = "${pkgs.dbus}/bin/dbus-run-session -- ${pkgs.python3}/bin/python3 -B ${./guest.py} ${snapshot} ${../session/notes.js} ${./rc.xml}";
            Restart = "on-failure";
            NoNewPrivileges = true;
          };
        };
      })
    ];
  };
in pkgs.symlinkJoin {
  name = "spaces-development";
  paths = [ guest.config.microvm.declaredRunner ];
  postBuild = ''
    echo ${builtins.baseNameOf (toString snapshot)} > "$out/snapshot-id"
  '';
}
