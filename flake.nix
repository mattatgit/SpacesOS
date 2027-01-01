{
  description = "Spaces OS native Wayland development environment";

  inputs.nixpkgs.url = "github:NixOS/nixpkgs/nixos-26.05";

  inputs.moyo.url = "path:./moyo";

  outputs = { self, nixpkgs, moyo, ... }:
  let
    # Only the nested study is shared. Keep the runner, simulated session
    # and native QML plugins on the same Linux architecture.
    study = pkgs:
      let
        session = import ./session/package.nix { inherit pkgs; src = self; simulated = true; };
      in {
        arlo-test = session;
        kwin-runner = import ./session/kwin/package.nix { inherit pkgs session; src = self; };
      };
    x86Study = study nixpkgs.legacyPackages.x86_64-linux;
  in {
    packages.aarch64-linux = study nixpkgs.legacyPackages.aarch64-linux // {
      utm-home = (import ./tests/utm { inherit self nixpkgs; }).image;
    };
    packages.x86_64-linux.utm-home-driver = (import ./tests/utm { inherit self nixpkgs; }).test.driver;
    packages.x86_64-linux.utm-home-driver-100 = (import ./tests/utm { inherit self nixpkgs; lowResolution = true; }).test.driver;
    packages.x86_64-linux.kwin-runner = x86Study.kwin-runner;
    packages.x86_64-linux.arlo-test = x86Study.arlo-test;
    packages.x86_64-linux.lockCheck = import ./session/lock/check.nix { pkgs = nixpkgs.legacyPackages.x86_64-linux; };
    packages.x86_64-linux.lock-preview = (import ./session/lock { pkgs = nixpkgs.legacyPackages.x86_64-linux; }).preview;
    packages.x86_64-linux.session = import ./session/package.nix {
      pkgs = nixpkgs.legacyPackages.x86_64-linux; src = self;
    };
    # Use the nested compositor baseline with the login-only locker fix.
    packages.x86_64-linux.kwin-login =
      let
        lock = builtins.fromJSON (builtins.readFile ./experiments/blur/flake.lock);
        kde = import ./session/kwin/locker.nix {
          pkgs = import (builtins.fetchTree lock.nodes.nixpkgs.locked) { system = "x86_64-linux"; };
        };
      in import ./session/package.nix {
        pkgs = nixpkgs.legacyPackages.x86_64-linux;
        src = self;
        loginKwin = kde;
        player = moyo.packages.x86_64-linux.default;
      };
    # An explicit import by Install adds one chooser entry. No desktop,
    # display-manager, autologin, user profile or default-session changes.
    nixosModules.kwin = { lib, pkgs, ... }: {
      services.displayManager.sessionPackages = lib.mkOrder 1600 [ self.packages.x86_64-linux.kwin-login ];
      environment.systemPackages = [ (pkgs.writeShellScriptBin "spaces-kwin-recover" ''
        exec ${self.packages.x86_64-linux.kwin-login}/bin/spaces-kwin-recover "$@"
      '') ];
      security.pam.services.kde = { fprintAuth = false; p11Auth = false; };
      xdg.portal.config.spaceskwin = {
        default = [ "gtk" ];
        "org.freedesktop.impl.portal.ScreenCast" = [ "none" ];
        "org.freedesktop.impl.portal.Screenshot" = [ "none" ];
        "org.freedesktop.impl.portal.RemoteDesktop" = [ "none" ];
        "org.freedesktop.impl.portal.InputCapture" = [ "none" ];
      };
    };
    packages.x86_64-linux.materials-studio =
      let
        pkgs = nixpkgs.legacyPackages.x86_64-linux;
        lock = builtins.fromJSON (builtins.readFile ./experiments/blur/flake.lock);
        kde = (import (builtins.fetchTree lock.nodes.nixpkgs.locked) {
          system = "x86_64-linux";
        }).kdePackages;
      in pkgs.runCommand "spaces-materials-studio" { nativeBuildInputs = [ pkgs.makeWrapper ]; } ''
        mkdir -p $out/bin
        echo "${self.rev or "development"}" > $out/studio-revision
        makeWrapper ${self.packages.x86_64-linux.kwin-runner}/bin/spaces-kwin $out/bin/spaces-materials-studio \
          --prefix PATH : ${kde.libkscreen}/bin \
          --add-flags "${kde.kwin}/bin/kwin_wayland --studio"
      '';
    packages.x86_64-linux.login = import ./session/launcher.nix {
      pkgs = nixpkgs.legacyPackages.x86_64-linux;
      session = self.packages.x86_64-linux.session;
    };
    packages.x86_64-linux.sessionCheck =
      let pkgs = nixpkgs.legacyPackages.x86_64-linux; in
      pkgs.writeShellApplication {
        name = "spaces-check";
        runtimeInputs = with pkgs; [ sway wayland-utils python3 dbus ];
        text = ''
          exec dbus-run-session -- python3 -B ${./session/test_nested.py} "$1" --smoke
        '';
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
    let
      session = import ./session/package.nix { inherit pkgs; src = self; };
      login = import ./session/launcher.nix { inherit pkgs session; };
    in {
      services.displayManager.sessionPackages = lib.mkAfter [ login ];
      environment.systemPackages = [ session login ];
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
        TZDIR = "${pkgs.tzdata}/share/zoneinfo";
        QML_IMPORT_PATH = "${import ./session/file-transfer.nix { inherit pkgs; }}:${import ./session/world-time.nix { inherit pkgs; }}:${pkgs.qt6.qtmultimedia}/lib/qt-6/qml";
        SPACES_DOCK_DEVSHELL = "1";
        SPACES_TAPPING_CONFIG = import ./session/tapping.nix { inherit pkgs; };
        SPACES_IDLE_TIMER = "${(import ./session/lock { inherit pkgs; }).timer}/bin/swayidle";
        SPACES_LOCKER = "${(import ./session/lock { inherit pkgs; }).locker}/bin/swaylock";
        SPACES_LOCK_WALLPAPERS = (import ./session/lock { inherit pkgs; }).wallpapers;
        SPACES_FRAME_THEMES = import ./session/window-controls { inherit pkgs; };
        SPACES_CURSOR_PATH = "${pkgs.adwaita-icon-theme}/share/icons";
        SPACES_NESTED_LABWC = "${import ./session/compositor.nix { inherit pkgs; nested = true; }}/bin/labwc";
        SPACES_POLKIT_AGENT = "${pkgs.polkit_gnome}/libexec/polkit-gnome-authentication-agent-1";
        GI_TYPELIB_PATH = import ./session/typelib-path.nix pkgs;
        SPACES_DOCK_QML_IMPORTS = "${pkgs.qt6.qtdeclarative}/lib/qt-6/qml";
        SPACES_DOCK_TEST_PLUGINS = pkgs.lib.makeSearchPath "lib/qt-6/plugins" [
          pkgs.qt6.qtbase
          pkgs.qt6.qtsvg
          pkgs.qt6.qtmultimedia
          pkgs.qt6.qtwayland
        ];

        packages = with pkgs; [
          cmake
          git
          grim slurp wlr-randr xdg-user-dirs libnotify
          gjs
          glib
          gtk3
          dbus
          util-linux
          (import ./session/compositor.nix { inherit pkgs; })
          nautilus
          gnome-console kanshi mako swayidle wlopm brightnessctl pavucontrol wdisplays
          networkmanager pipewire upower wireplumber wl-clipboard zenity
          ninja
          pkg-config
          qt6.qtdeclarative
          qt6.qtmultimedia
          qt6.qttools
          quickshell
          (python3.withPackages (p: [ p.pyjwt p.cryptography p.pygobject3 ])) (import ./arlo/model.nix { inherit pkgs; })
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
