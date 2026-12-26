# Confine both locker fixes to this login. KWin loads libKScreenLocker
# directly, so changing a PATH entry or just the greeter check is insufficient.
{ pkgs }:
let
  kde = pkgs.kdePackages;
  locker = kde.kscreenlocker.overrideAttrs (old: {
    patches = (old.patches or []) ++ [ ./prompt-before-notify.patch ./immediate-lock.patch ];
  });
in
assert kde.kscreenlocker.version == "6.8.4";
kde // {
  kscreenlocker = locker;
  kwin = pkgs.replaceDirectDependencies {
    drv = kde.kwin;
    replacements = [{ oldDependency = kde.kscreenlocker; newDependency = locker; }];
  };
}
