# Run inside an isolated NixOS VM. No host user, display, PAM service or bus.
{ spaces }:
let
  system = "x86_64-linux";
  pkgs = spaces.inputs.nixpkgs.legacyPackages.${system};
  lock = builtins.fromJSON (builtins.readFile ../../experiments/blur/flake.lock);
  kde = (import (builtins.fetchTree lock.nodes.nixpkgs.locked) { inherit system; }).kdePackages;
  stock = import ../../session/package.nix { inherit pkgs; src = spaces; loginKwin = kde; };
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
    exercise ${fixed} ${driver fixed} primary-dock
    for screen in primary fallback; do
      exercise ${fixed} ${driver fixed} "$screen-first"
      exercise ${fixed} ${driver fixed} "$screen-retry"
    done
    # A stalled stock greeter leaves logind locked. Always run it last.
    exercise ${stock} ${driver stock} reproduce
  '';
in pkgs.testers.runNixOSTest {
  name = "spaces-kwin-lock";
  extraPythonPackages = ps: [ ps.pillow ];
  nodes.machine = {
    virtualisation = { memorySize = 5120; cores = 4; qemu.options = [ "-vga virtio" ]; };
    hardware.graphics.enable = true;
    boot.kernelModules = [ "virtio_gpu" "udmabuf" ];
    users.users.locktest = { isNormalUser = true; extraGroups = [ "render" ]; };
    services.getty = { autologinUser = "locktest"; autologinOnce = true; };
    security.pam.services.kde = { fprintAuth = false; p11Auth = false; };
    environment.etc."spaces-lock-test".text = "disposable guest";
    environment.systemPackages = with pkgs; [ dbus kbd shadow python3 procps ];
    programs.bash.loginShellInit = ''
      if [ "$(tty)" = /dev/tty1 ] && [ "$USER" = locktest ]; then
        ${run} || touch "$HOME/failed"
      fi
    '';
  };
  testScript = builtins.readFile ./test.py;
}
