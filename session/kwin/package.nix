{pkgs, session, src}:
pkgs.writeShellApplication {
  name = "spaces-kwin";
  runtimeInputs = with pkgs; [
    (python3.withPackages (p: [ p.pygobject3 p.cryptography ])) quickshell gjs glib gtk3 coreutils bash
    sway wf-recorder ffmpeg-headless libxkbcommon wayland-utils grim dbus adwaita-icon-theme librsvg
  ];
  text = ''
    export GI_TYPELIB_PATH="${import ../typelib-path.nix pkgs}:${pkgs.librsvg.out}/lib/girepository-1.0:${pkgs.vte.out}/lib/girepository-1.0"
    export XDG_DATA_DIRS="${pkgs.adwaita-icon-theme}/share:${pkgs.shared-mime-info}/share"
    export SPACES_CURSOR_PATH="${pkgs.adwaita-icon-theme}/share/icons"
    export XCURSOR_PATH="${import ./cursors.nix { inherit pkgs; }}:$SPACES_CURSOR_PATH"
    export TZDIR="${pkgs.tzdata}/share/zoneinfo"
    export QML_IMPORT_PATH="${import ../file-transfer.nix { inherit pkgs; }}:${import ../world-time.nix { inherit pkgs; }}:${pkgs.qt6.qtmultimedia}/lib/qt-6/qml"
    export SPACES_POINTER=${src}/experiments/blur
    exec python3 -B ${session}/lib/spaces/session/kwin/run.py "$@"
  '';
}
