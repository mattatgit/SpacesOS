# Run inside an isolated NixOS VM. No host user, display, PAM service or bus.
{ spaces, resume ? false, firstEdit ? null, manual ? false, landscape ? null, panelSleep ? false }:
assert !panelSleep || builtins.elem firstEdit [ "range" "drift" "off" ];
assert landscape == null || (manual && builtins.elem landscape [ "range" "drift" ]);
assert !manual || (!resume && firstEdit == null);
assert firstEdit == null || (!resume && builtins.elem firstEdit [ "drift-off" "off" "range" "drift" "cancel" ]);
let
  system = "x86_64-linux";
  pkgs = spaces.inputs.nixpkgs.legacyPackages.${system};
  lock = builtins.fromJSON (builtins.readFile ../../experiments/blur/flake.lock);
  compositorPkgs = import (builtins.fetchTree lock.nodes.nixpkgs.locked) { inherit system; };
  kde = compositorPkgs.kdePackages;
  loginKwin = import ../../session/kwin/locker.nix { pkgs = compositorPkgs; };
  # Virtio has no internal connector. Model the VM panel and enable the
  # same diagnostics as the headless checks in two VM-only plugin builds.
  # Keep the packaged KWin, locker, timing and DRM input path.
  virtualPanel = plugin: plugin.overrideAttrs (old: {
    postPatch = old.postPatch + "\n" + ''
      substituteInPlace homebinding.h \
        --replace-fail '!panel->isInternal()' 'connector != "Virtual-1"' \
        --replace-fail 'if (guest) qWarning()' 'qWarning()'
      for source in saver.cpp capture.cpp; do
        if test -f "$source"; then
          substituteInPlace "$source" --replace-fail 'if (binding.guest) qWarning()' 'qWarning()'
        fi
      done
    '';
  });
  trial = import ../../session/package.nix {
    inherit pkgs;
    src = spaces;
    player = spaces.inputs.moyo.packages.${system}.default;
    loginKwin = loginKwin // {
      saver = virtualPanel loginKwin.saver;
      capture = virtualPanel loginKwin.capture;
    };
  };
  stock = import ../../session/package.nix {
    inherit pkgs;
    src = spaces;
    loginKwin = kde // { inherit (loginKwin) capture shadows corners; };
  };
  fixed = spaces.packages.${system}.kwin-login;
  # Keep the exact production paths and Python dependencies of the login check.
  driver = login: pkgs.runCommand "spaces-auth-driver" {} ''
    substitute ${login}/libexec/check-kwin-login "$out" \
      --replace-fail "${login}/lib/spaces/session/kwin/check_login.py" "${./guest.py}"
    chmod +x "$out"
  '';
  run = pkgs.writeShellScript "check-lock" ''
    set -euo pipefail
    cd "$HOME"
    export GTK_A11Y=none NO_AT_BRIDGE=1
    # Only the password worker's result codes. Greeter and worker debug
    # logging stay disabled so both retain their normal ptrace protection.
    export QT_LOGGING_RULES='kscreenlocker.worker.pam-kde.warning=true'
    exercise() {
      PYTHONPATH="$1/lib/spaces/session/kwin" \
        dbus-run-session --config-file=${../../session/kwin/bus.conf} -- "$2" "$3" ${./editor.js} >"$3.log" 2>&1
      touch "$3.done"
    }
    ${if landscape != null then ''
      exercise ${trial} ${driver trial} primary-live-${landscape}
    '' else if firstEdit != null then ''
      exercise ${trial} ${driver trial} primary-edit-${firstEdit}
    '' else if resume then ''
      exercise ${trial} ${driver trial} primary-resume
    '' else ''
      exercise ${fixed} ${driver fixed} primary-dock
      for screen in primary fallback; do
        exercise ${fixed} ${driver fixed} "$screen-first"
        exercise ${fixed} ${driver fixed} "$screen-retry"
      done
      ${pkgs.lib.optionalString manual "exercise ${fixed} ${driver fixed} primary-reduced-retry"}
      # A stalled stock greeter leaves logind locked. Always run it last.
      exercise ${stock} ${driver stock} reproduce
    ''}
  '';
in pkgs.testers.runNixOSTest {
  name = "spaces-kwin-lock";
  extraPythonPackages = ps: [ ps.pillow ];
  nodes.machine = {
    virtualisation = {
      memorySize = 5120;
      cores = 4;
      # Use a panel with integral logical dimensions at 150%.
      qemu.options = [ "-vga virtio" ] ++ pkgs.lib.optionals (manual || resume || firstEdit != null) [
        "-global virtio-vga.xres=1920" "-global virtio-vga.yres=1200"
      ];
    };
    hardware.graphics.enable = true;
    boot.kernelModules = [ "virtio_gpu" "udmabuf" ];
    users.users.locktest = { isNormalUser = true; extraGroups = [ "render" ]; };
    services.getty = { autologinUser = "locktest"; autologinOnce = true; };
    security.pam.services.kde = { fprintAuth = false; p11Auth = false; };
    environment.etc."spaces-panel-test".text = if panelSleep then "timed" else "normal";
    environment.etc."spaces-lock-test".text = "disposable guest";
    environment.etc."spaces-manual-test" = pkgs.lib.mkIf manual { text = "manual"; };
    environment.systemPackages = with pkgs; [ dbus kbd shadow python3 procps ];
    programs.bash.loginShellInit = ''
      if [ "$(tty)" = /dev/tty1 ] && [ "$USER" = locktest ]; then
        ${run} || touch "$HOME/failed"
      fi
    '';
  };
  testScript = if landscape != null then
    builtins.replaceStrings [ "@study@" ] [ landscape ] (builtins.readFile ./test_landscape.py)
  else if firstEdit != null then
    builtins.replaceStrings [ "@sequence@" "@timed@" ] [ firstEdit (if panelSleep then "yes" else "no") ] (builtins.readFile ./test_edit.py)
  else builtins.readFile (if resume then ./test_resume.py else ./test.py);
}
