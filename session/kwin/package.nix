{pkgs, session, src}:
pkgs.writeShellApplication {
  name = "spaces-kwin";
  runtimeInputs = with pkgs; [
    (python3.withPackages (p: [ p.pygobject3 ])) quickshell gjs glib gtk3 coreutils bash
    sway wayland-utils grim dbus adwaita-icon-theme librsvg
  ];
  text = ''
    export GI_TYPELIB_PATH="${import ../typelib-path.nix pkgs}:${pkgs.librsvg.out}/lib/girepository-1.0:${pkgs.vte.out}/lib/girepository-1.0"
    export XDG_DATA_DIRS="${pkgs.adwaita-icon-theme}/share:''${XDG_DATA_DIRS:-/run/current-system/sw/share}"
    export XCURSOR_PATH="${pkgs.adwaita-icon-theme}/share/icons"
    export SPACES_POINTER=${src}/experiments/blur
    exec python3 -B ${session}/lib/spaces/session/kwin/run.py "$@"
  '';
}
