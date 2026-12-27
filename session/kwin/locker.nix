# Confine the locker fixes to this login. KWin loads libKScreenLocker
# directly, so changing a PATH entry or just the greeter check is insufficient.
{ pkgs }:
let
  kde = pkgs.kdePackages;
  locker = kde.kscreenlocker.overrideAttrs (old: {
    patches = (old.patches or []) ++ [ ./prompt-before-notify.patch ./immediate-lock.patch ];
  });
in
assert kde.kscreenlocker.version == "6.8.4" && kde.plasma-desktop.version == "6.8.4";
kde // {
  # Keep the packaged Plasma modules intact. Only the login's lock screen
  # consumes this copy of the shell data.
  lockShell = pkgs.runCommand "spaces-plasma-desktop-lock-${kde.plasma-desktop.version}" {} ''
    mkdir -p $out/share/plasma
    cp -R ${kde.plasma-desktop}/share/plasma/shells $out/share/plasma/
    cd $out/share/plasma/shells/org.kde.plasma.desktop/contents/lockscreen
    chmod u+w . LockScreenUi.qml
    patch --fuzz=0 -p1 < ${./lockscreen-delay.patch}
  '';
  corners = import ./corners { inherit pkgs; };
  kscreenlocker = locker;
  shadows = import ./shadows { inherit pkgs; };
  saver = import ./saver { inherit pkgs locker; };
  capture = import ./capture { inherit pkgs; };
  kwin = pkgs.replaceDirectDependencies {
    drv = kde.kwin;
    replacements = [{ oldDependency = kde.kscreenlocker; newDependency = locker; }];
  };
}
