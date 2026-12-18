# The authenticated user resolves the profile. GDM only knows this launcher.
{ pkgs, session }:
pkgs.runCommand "spaces-login" {
  nativeBuildInputs = [ pkgs.makeWrapper ];
  passthru.providedSessions = [ "spaces" ];
} ''
  mkdir -p $out/bin $out/share/wayland-sessions
  makeWrapper ${pkgs.python3}/bin/python3 $out/bin/spaces-everyday \
    --add-flags "-B ${./everyday.py} --fallback ${session}" \
    --prefix PATH : "${pkgs.lib.makeBinPath [ pkgs.git pkgs.nix ]}"
  makeWrapper ${pkgs.python3}/bin/python3 $out/bin/spaces-login \
    --add-flags "-B ${./everyday.py} --fallback ${session} login"
  cat > $out/share/wayland-sessions/spaces.desktop <<ENTRY
[Desktop Entry]
Name=Spaces OS
Comment=Spaces desktop
Type=Application
DesktopNames=Spaces;
Exec=$out/bin/spaces-login
ENTRY
''
