# All clients, PAM fixtures and captures live inside the Nix build.
{ pkgs }:
let
  lock = import ./. { inherit pkgs; };
in pkgs.runCommand "spaces-lock-check" {
  buildInputs = lock.graphics;
  nativeBuildInputs = with pkgs; [
    pkg-config stdenv.cc
    (import ../compositor.nix { inherit pkgs; }) dbus grim wlr-randr wlrctl
    wtype swayidle wlopm util-linux gjs gtk3
    (python3.withPackages (p: [ p.pillow ]))
  ];
  GI_TYPELIB_PATH = import ../typelib-path.nix pkgs;
  SPACES_IDLE_TIMER = "${lock.timer}/bin/swayidle";
  SPACES_LOCKER = "${lock.locker}/bin/swaylock";
  SPACES_LOCK_WALLPAPERS = lock.wallpapers;
  PAM_FIXTURE = "${pkgs.libpam-wrapper}/lib";
  FONTCONFIG_FILE = pkgs.makeFontsConf { fontDirectories = [ pkgs.dejavu_fonts ]; };
  XCURSOR_PATH = "${pkgs.adwaita-icon-theme}/share/icons";
  XCURSOR_THEME = "Adwaita";
} ''
  export HOME=$PWD XDG_RUNTIME_DIR=$PWD/runtime XDG_CONFIG_HOME=$PWD/config
  mkdir -m 700 runtime config
  export WLR_BACKENDS=headless WLR_RENDERER=pixman WLR_HEADLESS_OUTPUTS=2
  export WLR_LIBINPUT_NO_DEVICES=1 GDK_BACKEND=wayland NO_AT_BRIDGE=1 GSETTINGS_BACKEND=memory
  export DBUS_SYSTEM_BUS_ADDRESS=unix:path=$PWD/no-system-bus
  unset WAYLAND_DISPLAY DISPLAY
  mkdir -p scripts session/lock
  cp ${../../scripts/spaces-control} scripts/spaces-control
  chmod +wx scripts/spaces-control
  patchShebangs scripts
  cp ${./control.py} session/lock/control.py
  export PATH="$PWD/scripts:$PATH"
  cp ${lock.face} face.h
  cp ${./geometry.h} geometry.h
  $CC -O2 -I. ${./check.c} $(pkg-config --cflags --libs pangocairo fontconfig) -lm -o check-paint
  dbus-run-session --config-file=${pkgs.dbus}/share/dbus-1/session.conf -- python3 -B -u ${./check.py} ${./control.py}
  touch $out
''
