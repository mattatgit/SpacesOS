{
  description = "Spaces OS native Wayland development environment";

  inputs.nixpkgs.url = "github:NixOS/nixpkgs/nixos-26.05";

  inputs.microvm.url = "github:microvm-nix/microvm.nix/c6b40aba8af7524390a4010e403786e6215ac9e6";
  inputs.microvm.inputs.nixpkgs.follows = "nixpkgs";

  outputs = { self, nixpkgs, microvm, ... }: {
    packages.x86_64-linux.development = import ./development/guest.nix {
      inherit microvm nixpkgs; system = "x86_64-linux";
    };
    packages.x86_64-linux.session = import ./session/package.nix {
      pkgs = nixpkgs.legacyPackages.x86_64-linux; src = self;
    };
    packages.x86_64-linux.file-drop = import ./file-drop/package.nix {
      pkgs = nixpkgs.legacyPackages.x86_64-linux;
    };
    packages.x86_64-linux.wormhole = self.packages.x86_64-linux.file-drop;
    packages.x86_64-linux.file-drop-demo = import ./file-drop/package.nix {
      pkgs = nixpkgs.legacyPackages.x86_64-linux;
      demo = true;
    };
    nixosModules.session = { pkgs, lib, ... }:
    let session = import ./session/package.nix { inherit pkgs; src = self; }; in {
      services.displayManager.sessionPackages = lib.mkAfter [ session ];
      environment.systemPackages = [ session ];
      security.pam.services.swaylock = {};
      security.polkit.enable = true;
      services.gnome.gnome-keyring.enable = true;
      services.udev.packages = [ pkgs.brightnessctl ];
      xdg.portal.enable = true;
      xdg.portal.extraPortals = [ pkgs.xdg-desktop-portal-gtk ];
      xdg.portal.wlr.enable = true;
      xdg.portal.config.spaces = {
        default = [ "gtk" ];
        "org.freedesktop.impl.portal.ScreenCast" = [ "wlr" ];
        "org.freedesktop.impl.portal.Screenshot" = [ "wlr" ];
      };
    };
    devShells.x86_64-linux.messagingTest =
      let pkgs = nixpkgs.legacyPackages.x86_64-linux; in
      pkgs.mkShell {
        inputsFrom = [ self.devShells.x86_64-linux.messaging ];
        packages = [ pkgs.matrix-synapse pkgs.python3 pkgs.gnome-keyring pkgs.dbus ];
        SPACES_TEST_ENV = "1";
      };
    devShells.x86_64-linux.messaging =
      let pkgs = nixpkgs.legacyPackages.x86_64-linux; in
      pkgs.mkShell {
        SPACES_MESSAGING_ENV = "1";
        packages = with pkgs; [ cargo rustc pkg-config cmake perl sqlite openssl libsecret xdg-utils ];
      };
    devShells.x86_64-linux.default =
      let
        pkgs = nixpkgs.legacyPackages.x86_64-linux;
      in
      pkgs.mkShell {
        SPACES_DOCK_DEVSHELL = "1";
        SPACES_DEVELOPMENT_RUNNER = "${self.packages.x86_64-linux.development}/bin/microvm-run";
        SPACES_NESTED_LABWC = "${import ./session/nested-compositor.nix pkgs}/bin/labwc";
        SPACES_POLKIT_AGENT = "${pkgs.polkit_gnome}/libexec/polkit-gnome-authentication-agent-1";
        GI_TYPELIB_PATH = import ./session/typelib-path.nix pkgs;
        SPACES_DOCK_QML_IMPORTS = "${pkgs.qt6.qtdeclarative}/lib/qt-6/qml";
        SPACES_DOCK_TEST_PLUGINS = pkgs.lib.makeSearchPath "lib/qt-6/plugins" [
          pkgs.qt6.qtbase
          pkgs.qt6.qtsvg
          pkgs.qt6.qtwayland
        ];

        packages = with pkgs; [
          cmake
          git
          grim
          gjs
          glib
          gtk3
          dbus
          util-linux
          labwc
          nautilus
          gnome-console kanshi mako swayidle swaylock brightnessctl pavucontrol wdisplays
          networkmanager upower wireplumber wl-clipboard zenity
          ninja
          pkg-config
          qt6.qtdeclarative
          qt6.qttools
          quickshell
          python3 (import ./arlo/model.nix { inherit pkgs; })
          wayland-scanner
          wayland-utils
          xdg-utils
        ];

        buildInputs = with pkgs; [
          qt6.qtbase
          qt6.qtsvg
          qt6.qtwayland
          wayland
          wayland-protocols
        ];
      };
  };
}
