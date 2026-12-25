{ pkgs, src, simulated ? false }:
let
  # A local host flake can supply a path input without Git metadata. Its
  # bundled recovery copy still needs an identity. Finish requires an exact SHA.
  revision = src.rev or ("source-" + builtins.substring 0 32 (builtins.baseNameOf (toString src)));
  lock = import ./lock { inherit pkgs; };
  paths = with pkgs; [ bash coreutils dbus gjs glib gtk3 gtk3.dev
    (import ./compositor.nix { inherit pkgs; }) nautilus quickshell nix util-linux
    (python3.withPackages (p: [ p.pyjwt p.cryptography p.pygobject3 ])) (import ../arlo/model.nix { inherit pkgs; })
    brightnessctl gnome-console kanshi libsecret mako networkmanager pipewire pavucontrol swayidle wlopm
    systemd upower wdisplays wireplumber grim slurp wlr-randr xdg-user-dirs libnotify wl-clipboard xdg-utils zenity gawk ];
in
pkgs.runCommand "spaces-wayland-session" {
  nativeBuildInputs = [ pkgs.makeWrapper ];
} ''
  mkdir -p $out/lib/spaces $out/bin
  echo "${revision}" > $out/spaces-revision
  ${pkgs.lib.optionalString (src ? rev && src ? lastModified) ''
    date -u -d "@${toString src.lastModified}" +%F > $out/spaces-source-date
  ''}
  cp -R ${src}/{arlo,dock,scripts,session,messaging,flake.nix,flake.lock} $out/lib/spaces
  mkdir -p $out/lib/spaces/file-drop/app/assets/wormhole
  cp ${src}/file-drop/app/assets/wormhole/{Inter-Medium.ttf,Inter-LICENSE.txt} $out/lib/spaces/file-drop/app/assets/wormhole/
  ${pkgs.lib.optionalString simulated ''
    substituteInPlace $out/lib/spaces/dock/ArloController.qml --replace-fail arlo/service.py arlo/demo.py
    substituteInPlace $out/lib/spaces/dock/ArloInput.qml --replace-fail 'qsTr("ChatGPT")' 'qsTr("Simulation")'
  ''}
  patchShebangs $out/lib/spaces/scripts
  makeWrapper $out/lib/spaces/scripts/spaces-session $out/bin/spaces-session \
    --prefix QML_IMPORT_PATH : "${import ./file-transfer.nix { inherit pkgs; }}" \
    --set SPACES_DOCK_DEVSHELL 1 \
    --set SPACES_TAPPING_CONFIG "${import ./tapping.nix { inherit pkgs; }}" \
    --set SPACES_IDLE_TIMER "${lock.timer}/bin/swayidle" \
    --set SPACES_LOCKER "${lock.locker}/bin/swaylock" \
    --set SPACES_LOCK_WALLPAPERS "${lock.wallpapers}" \
    --set SPACES_FRAME_THEMES "${import ./window-controls { inherit pkgs; }}" \
    --set SPACES_CURSOR_PATH "${pkgs.adwaita-icon-theme}/share/icons" \
    --set SPACES_NESTED_LABWC "${import ./compositor.nix { inherit pkgs; nested = true; }}/bin/labwc" \
    --set SPACES_POLKIT_AGENT "${pkgs.polkit_gnome}/libexec/polkit-gnome-authentication-agent-1" \
    --prefix PATH : "${pkgs.lib.makeBinPath paths}" \
    --prefix GI_TYPELIB_PATH : "${import ./typelib-path.nix pkgs}"
  makeWrapper $out/lib/spaces/scripts/chat $out/bin/spaces-chat \
    --prefix PATH : "${pkgs.lib.makeBinPath paths}"
''
