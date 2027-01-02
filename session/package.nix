{ pkgs, src, simulated ? false, loginKwin ? null, player ? null }:
let
  # A local host flake can supply a path input without Git metadata. Its
  # bundled recovery copy still needs an identity. Finish requires an exact SHA.
  revision = src.rev or ("source-" + builtins.substring 0 32 (builtins.baseNameOf (toString src)));
  lock = import ./lock { inherit pkgs; };
  python = pkgs.python3.withPackages (p: [ p.pyjwt p.cryptography p.pygobject3 ]);
  realKwin = loginKwin != null;
  lockShell = loginKwin.lockShell or loginKwin.plasma-desktop;
  entry = if realKwin then "spaces-kwin-login" else "spaces-session";
  paths = with pkgs; [ bash coreutils dbus gjs glib gtk3 gtk3.dev
    (import ./compositor.nix { inherit pkgs; }) nautilus quickshell nix util-linux
    python (import ../arlo/model.nix { inherit pkgs; })
    brightnessctl gnome-console kanshi libsecret networkmanager pipewire pavucontrol swayidle wlopm
    systemd upower wdisplays wireplumber grim slurp wlr-randr xdg-user-dirs libnotify wl-clipboard xdg-utils zenity gawk ] ++ pkgs.lib.optional realKwin pkgs.wayland-utils ++ pkgs.lib.optional (!realKwin) pkgs.mako;
in
assert !(realKwin && simulated);
pkgs.runCommand (if realKwin then "spaces-kwin-login" else "spaces-wayland-session") {
  passthru.providedSessions = pkgs.lib.optional realKwin "spaces-kwin";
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
    cp -R ${src}/core $out/lib/spaces/
    substituteInPlace $out/lib/spaces/dock/ArloController.qml --replace-fail arlo/service.py arlo/demo.py
    substituteInPlace $out/lib/spaces/dock/ArloInput.qml --replace-fail 'qsTr("ChatGPT")' 'qsTr("Simulation")'
  ''}
  patchShebangs $out/lib/spaces/scripts
  ${pkgs.lib.optionalString realKwin ''
    # These resources are discovered at runtime, independently of QML imports.
    test -r ${lockShell}/share/plasma/shells/org.kde.plasma.desktop/contents/lockscreen/LockScreen.qml
    wallpaper="$out/share/plasma/wallpapers/org.spacesos.lock"
    mkdir -p "$wallpaper"
    cp -R ${src}/session/kwin/wallpaper/. "$wallpaper/"
    chmod u+w "$wallpaper/contents/ui"
    for space in home ithos; do
      ln -s "${lock.wallpapers}/$space.png" "$wallpaper/contents/ui/"
    done
    ${pkgs.lib.optionalString (player != null) ''
      # Reuse redistributable Moyo samples, never the private Settings study.
      chmod u+w "$out/lib/spaces/dock/assets"
      mkdir -p "$out/lib/spaces/dock/assets/screensaver"
      cp "${src}/moyo/docs/ridgeline/atmosphere/61s-1350x900.png" "$out/lib/spaces/dock/assets/screensaver/range.png"
      for study in pulse drift; do
        ln -s "$wallpaper/contents/ui/$study.png" "$out/lib/spaces/dock/assets/screensaver/"
      done
      # Control-free frames from the local Moyo player source.
      for study in range pulse drift; do
        cp "${src}/moyo/docs/ridgeline/native/$study.png" "$wallpaper/contents/ui/"
      done
    ''}
    mkdir -p $out/share/wayland-sessions
    cat > $out/share/wayland-sessions/spaces-kwin.desktop <<ENTRY
[Desktop Entry]
Name=Spaces · KWin
Comment=Opt-in Spaces Home session
Type=Application
DesktopNames=SpacesKWin;
Exec=$out/bin/spaces-kwin-login
ENTRY
    makeWrapper ${pkgs.python3}/bin/python3 $out/bin/spaces-kwin-recover \
      --add-flags "-B $out/lib/spaces/session/kwin/rescue.py"
  ''}
  wrapSpacesSession() {
    makeWrapper "$@" \
    ${pkgs.lib.optionalString realKwin ''
      --prefix PATH : "${import ./kwin/display-power.nix { inherit pkgs; protocols = loginKwin.plasma-wayland-protocols; }}/bin" \
      --prefix GI_TYPELIB_PATH : "${pkgs.librsvg.out}/lib/girepository-1.0" \
      ${pkgs.lib.optionalString (player != null) "--set SPACES_SAVER_PLAYER ${player}/bin/still"} \
      ${pkgs.lib.optionalString (player != null && loginKwin ? motion) "--set SPACES_LOCK_WORKER ${(loginKwin.motion player).worker}/bin/still"} \
      --set SPACES_KWIN_BINARY "${loginKwin.kwin}/bin/kwin_wayland" \
      --set SPACES_KWIN_OUTPUTS "${loginKwin.libkscreen}/bin/kscreen-doctor" \
      --set SPACES_KWIN_CURSORS "${import ./kwin/cursors.nix { inherit pkgs; }}" \
      --set SPACES_LOCK_QML "${pkgs.lib.makeSearchPath "lib/qt-6/qml" (with loginKwin; [ plasma-desktop plasma-workspace libplasma kdeclarative kirigami ksvg kscreenlocker kcmutils ki18n ] ++ pkgs.lib.optional (player != null && loginKwin ? motion) (loginKwin.motion player))}" \
      --set SPACES_LOCK_PLUGINS "${pkgs.lib.optionalString (player != null) "${loginKwin.saver}/lib/qt-6/plugins:"}${loginKwin.shadows}/lib/qt-6/plugins:${loginKwin.capture}/lib/qt-6/plugins:${loginKwin.plasma-workspace}/lib/qt-6/plugins" \
      --set SPACES_LOCK_DATA "$out/share:${pkgs.lib.makeSearchPath "share" (with loginKwin; [ lockShell plasma-workspace breeze breeze-icons libplasma ])}" \
      --set SPACES_KWIN_GREETER "${loginKwin.kscreenlocker}/libexec/kscreenlocker_greet" \
      --prefix SPACES_LOCK_PLUGINS : "${loginKwin.corners}/lib/qt-6/plugins" \
    ''}\
    --set-default TZDIR "${pkgs.tzdata}/share/zoneinfo" \
    --prefix QML_IMPORT_PATH : "${import ./file-transfer.nix { inherit pkgs; }}:${import ./world-time.nix { inherit pkgs; }}:${pkgs.qt6.qtmultimedia}/lib/qt-6/qml" \
    --prefix QT_PLUGIN_PATH : "${pkgs.qt6.qtmultimedia}/lib/qt-6/plugins" \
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
  }
  wrapSpacesSession $out/lib/spaces/scripts/${entry} $out/bin/${entry}
  ${pkgs.lib.optionalString realKwin ''
    mkdir -p $out/libexec
    wrapSpacesSession ${python}/bin/python3 $out/libexec/check-kwin-login \
      --add-flags "-B $out/lib/spaces/session/kwin/check_login.py" \
      --set SPACES_POINTER "${src}/experiments/blur" \
      --prefix PATH : "${pkgs.lib.makeBinPath (with pkgs; [ sway libxkbcommon wf-recorder ffmpeg-headless pulseaudio ])}" \
      --prefix PATH : "$out/lib/spaces/scripts"
  ''}
  makeWrapper $out/lib/spaces/scripts/chat $out/bin/spaces-chat \
    --prefix PATH : "${pkgs.lib.makeBinPath paths}"
''
