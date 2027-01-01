{ self, mode ? "1920x1200" }:
{ lib, pkgs, ... }:
let
  pin = (builtins.fromJSON (builtins.readFile ../../experiments/blur/flake.lock)).nodes.nixpkgs.locked;
  kde = (import (builtins.fetchTree pin) { inherit (pkgs.stdenv.hostPlatform) system; }).kdePackages;
  # Only the VM's nested KWin gets this client library. Revisit the patch
  # when the Wayland backend consumes pointer coordinates on enter itself.
  pointerClient = kde.kwayland.overrideAttrs (old: {
    patches = (old.patches or []) ++ [ ./pointer-enter.patch ];
  });
  guestKwin = assert kde.kwin.version == "6.8.4"; pkgs.replaceDirectDependencies {
    drv = kde.kwin;
    replacements = [{ oldDependency = kde.kwayland; newDependency = pointerClient; }];
  };
  session = import ../../session/package.nix {
    inherit pkgs;
    src = self;
    simulated = true;
    nestedOnly = true;
  };
  runner = import ../../session/kwin/package.nix { inherit pkgs session; src = self; };
  entry = pkgs.writeShellApplication {
    name = "spaces";
    runtimeInputs = [ kde.libkscreen pkgs.sway pkgs.python3 ];
    text = ''
      case "$1" in
        stop) exec python3 -B ${session}/lib/spaces/session/kwin/recovery.py ;;
        home) set -- ;;
        ithos) set -- --open-studio ;;
        *) exit 2 ;;
      esac
      export SPACES_VM=1
      exec ${runner}/bin/spaces-kwin ${guestKwin}/bin/kwin_wayland "$@"
    '';
  };
  launcher = pkgs.writeShellScript "spaces-launcher" ''
    if test -f /etc/spaces-vm-check; then exec >"$XDG_RUNTIME_DIR/launcher.log" 2>&1; fi
    # Nested KWin inherits the parent's fractional scale on each configure.
    export SPACES_VM_SCALE=1
    width=$(${pkgs.sway}/bin/swaymsg -t get_outputs -r | ${pkgs.python3}/bin/python3 -c 'import json,sys; print(next(o["current_mode"]["width"] for o in json.load(sys.stdin) if o["active"]))')
    if (( width >= 1800 )); then
      export SPACES_VM_SCALE=1.5
    elif (( width >= 1480 )); then
      export SPACES_VM_SCALE=1.25
    fi
    ${pkgs.sway}/bin/swaymsg "output * scale $SPACES_VM_SCALE" >/dev/null
    export GDK_BACKEND=wayland GSK_RENDERER=cairo
    # Avoid JIT warm-up and software GL work on a basic virtual display.
    if test "$WLR_RENDERER" = pixman; then export GJS_DISABLE_JIT=1 GDK_GL=disable; fi
    export GI_TYPELIB_PATH="${import ../../session/typelib-path.nix pkgs}"
    exec ${pkgs.gjs}/bin/gjs ${./launcher.js} ${entry}/bin/spaces ${../../dock/assets/spaces.png}
  '';
  parent = pkgs.writeText "spaces-guest.conf" ''
    output * bg #151719 solid_color
    output * mode ${mode}
    seat seat0 xcursor_theme Adwaita 24
    xwayland disable
    focus_follows_mouse no
    font pango:Sans 11
    default_border normal 2
    client.focused #31353a #31353a #ffffff #606971 #31353a
    for_window [app_id="spaces-guest"] floating enable, border none, move position center
    for_window [title="^KDE Wayland Compositor"] floating enable, resize set width 92 ppt height 90 ppt, move position center, title_format "Spaces  ·  Ctrl+Alt+Enter  Full screen  ·  Ctrl+Alt+Q  Exit"
    floating_modifier Mod1 normal
    bindsym --inhibited Ctrl+Mod1+Return fullscreen toggle
    bindsym --inhibited Ctrl+Mod1+q exec ${entry}/bin/spaces stop
    exec ${launcher}
  '';
  start = pkgs.writeShellScript "spaces-guest" ''
    export XDG_SESSION_TYPE=wayland
    export XDG_CURRENT_DESKTOP=sway
    # Keep the pointer in the guest frame instead of exporting a separate
    # VirtIO cursor plane to the Mac. The desktop still uses accelerated GL.
    export WLR_NO_HARDWARE_CURSORS=1
    export XCURSOR_SIZE=24
    export XCURSOR_THEME=Adwaita
    export XCURSOR_PATH=${pkgs.adwaita-icon-theme}/share/icons
    # Even a 2D-only VirtIO GPU exposes a render node. Check the negotiated
    # VirGL feature (bit zero) before asking the parent to use OpenGL.
    for device in /sys/bus/virtio/devices/virtio*; do
      if test "$(cat "$device/device")" = 0x0010 && grep -q '^0' "$device/features"; then
        export WLR_RENDERER=pixman
      fi
    done
    if ! test -c /dev/dri/renderD128; then export WLR_RENDERER=pixman; fi
    exec ${pkgs.dbus}/bin/dbus-run-session -- ${pkgs.sway}/bin/sway -c ${parent}
  '';
in {
  system.stateVersion = "26.05";
  networking.hostName = "spaces-preview";
  networking.useDHCP = false;
  services.openssh.enable = false;
  services.spice-vdagentd.enable = false;
  hardware.graphics.enable = true;
  security.polkit.enable = true;
  users.mutableUsers = false;
  users.users.preview = {
    uid = 1000;
    isNormalUser = true;
    extraGroups = [ "render" "video" ];
    hashedPassword = "!";
  };
  services.getty.autologinUser = "preview";
  services.getty.autologinOnce = false;
  programs.bash.loginShellInit = ''
    if [ "$(tty)" = /dev/tty1 ] && [ "$USER" = preview ]; then
      exec ${start}
    fi
  '';
  fonts.packages = [ pkgs.dejavu_fonts ];
  environment.systemPackages = [ pkgs.sway pkgs.adwaita-icon-theme entry ];
  documentation.enable = false;
  # The guest never runs a privileged Spaces or KWin login.
  services.displayManager.enable = lib.mkForce false;
}
