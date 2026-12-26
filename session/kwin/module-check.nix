# Evaluate both modules together without a host configuration or switch.
{ spaces }:
let
  evaluate = modules: (spaces.inputs.nixpkgs.lib.nixosSystem {
    system = "x86_64-linux";
    modules = [ spaces.nixosModules.session { system.stateVersion = "26.05"; } ] ++ modules;
  }).config;
  previous = evaluate [];
  candidate = evaluate [ spaces.nixosModules.kwin ];
  names = config: builtins.concatMap (pkg: pkg.providedSessions) config.services.displayManager.sessionPackages;
in assert names candidate == names previous ++ [ "spaces-kwin" ];
   assert candidate.services.displayManager.defaultSession == previous.services.displayManager.defaultSession;
   assert candidate.xdg.portal.config.spaces == previous.xdg.portal.config.spaces;
   assert candidate.xdg.portal.config.spaceskwin."org.freedesktop.impl.portal.ScreenCast" == "none";
   assert !candidate.security.pam.services.kde.allowNullPassword;
   assert !candidate.security.pam.services.kde.fprintAuth;
   assert builtins.stringLength candidate.security.pam.services.kde.text > 0;
   names candidate
