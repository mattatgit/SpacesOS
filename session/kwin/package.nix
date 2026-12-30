{pkgs, session, src}:
let
  studioPython = pkgs.python3.withPackages (p: [ p.pygobject3 p.cryptography ]);
  imports = "${import ../file-transfer.nix { inherit pkgs; }}:${import ../world-time.nix { inherit pkgs; }}:${pkgs.qt6.qtmultimedia}/lib/qt-6/qml";
in pkgs.writeShellApplication {
  name = "spaces-kwin";
  runtimeInputs = with pkgs; [
    studioPython quickshell gjs glib gtk3 coreutils bash
    sway wf-recorder ffmpeg-headless libxkbcommon wayland-utils grim dbus adwaita-icon-theme librsvg
  ];
  text = ''
    export GI_TYPELIB_PATH="${import ../typelib-path.nix pkgs}:${pkgs.librsvg.out}/lib/girepository-1.0:${pkgs.vte.out}/lib/girepository-1.0"
    export XDG_DATA_DIRS="${pkgs.adwaita-icon-theme}/share:${pkgs.shared-mime-info}/share"
    export SPACES_CURSOR_PATH="${pkgs.adwaita-icon-theme}/share/icons"
    export XCURSOR_PATH="${import ./cursors.nix { inherit pkgs; }}:$SPACES_CURSOR_PATH"
    export TZDIR="${pkgs.tzdata}/share/zoneinfo"
    export QML_IMPORT_PATH="${imports}"
    export SPACES_POINTER=${src}/experiments/blur
    exec python3 -B ${session}/lib/spaces/session/kwin/run.py "$@"
  '';
  # Exercise the runner's native dependencies without a GPU or an active login.
  passthru.tests.open-studio = pkgs.runCommand "check-open-studio" {
    QML_IMPORT_PATH = "${imports}:${pkgs.qt6.qtdeclarative}/lib/qt-6/qml";
    QT_QPA_PLATFORM = "offscreen";
    QT_QUICK_BACKEND = "software";
    LANG = "C.UTF-8";
    FONTCONFIG_FILE = "${pkgs.fontconfig.out}/etc/fonts/fonts.conf";
  } ''
    export XDG_CACHE_HOME="$TMPDIR/cache"
    cd ${session}/lib/spaces
    grep -q 'arlo/demo.py' dock/ArloController.qml
    ${studioPython}/bin/python3 -B -c 'from session.kwin.openstudio.network_client import NetworkDesktop'
    ${pkgs.qt6.qtdeclarative}/bin/qmltestrunner -input session/kwin/openstudio/tests
    touch "$out"
  '';
}
