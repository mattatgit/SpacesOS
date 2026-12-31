# Run inside an isolated NixOS VM. No host user, display, PAM service or bus.
{ spaces, resume ? false, firstEdit ? null, manual ? false, monitors ? false, drmTrace ? false, intervention ? false, forceQueue ? false }:
assert !forceQueue || intervention;
assert !intervention || drmTrace;
assert !drmTrace || monitors;
assert !monitors || (!manual && !resume && firstEdit == null);
assert !manual || (!resume && firstEdit == null);
assert firstEdit == null || (!resume && builtins.elem firstEdit [ "drift-off" "off" ]);
let
  system = "x86_64-linux";
  pkgs = spaces.inputs.nixpkgs.legacyPackages.${system};
  lock = builtins.fromJSON (builtins.readFile ../../experiments/blur/flake.lock);
  compositorPkgs = import (builtins.fetchTree lock.nodes.nixpkgs.locked) { inherit system; };
  kde = compositorPkgs.kdePackages;
  loginKwin = import ../../session/kwin/locker.nix { pkgs = compositorPkgs; };
  # Trace only the explicit VM variant. Use the same private locker as
  # the uninstrumented test and never replace the login package.
  traceKwin = compositorPkgs.replaceDirectDependencies {
    drv = import ./drm/kwin.nix { inherit kde intervention; };
    replacements = [{ oldDependency = kde.kscreenlocker; newDependency = loginKwin.kscreenlocker; }];
  };
  # Only this VM's build treats the first virtio connector as internal.
  virtualDisplays = plugin: plugin.overrideAttrs (_: {
    postPatch = ''
      ${pkgs.lib.optionalString drmTrace ''
      substituteInPlace displays.cpp \
        --replace-fail '        rememberFocus();' '        const auto notified = std::chrono::steady_clock::now();
        rememberFocus();' \
        --replace-fail '        locker->setProperty("_spacesDisplayFrame", {});' '        locker->setProperty("_spacesDisplayFrame", {});
        qWarning() << "TEST secure entry" << std::chrono::duration_cast<std::chrono::nanoseconds>(notified.time_since_epoch()).count();'
      ''}
      ${pkgs.lib.optionalString intervention ''
      substituteInPlace displays.cpp \
        --replace-fail '#include <QTimer>' '#include <QTimer>
#include <dlfcn.h>
static void fence(bool visible)
{
    static auto call = reinterpret_cast<void (*)(bool)>(dlsym(RTLD_DEFAULT, "spacesTestFence"));
    if (!call) qFatal("Missing VM queue experiment");
    call(visible);
}' \
        --replace-fail '            cover = std::make_unique<LockCover>();' '            fence(false);
            cover = std::make_unique<LockCover>();
            fence(true);'
      ''}
      ${pkgs.lib.optionalString monitors ''
      cp ${./panelprobe.h} panelprobe.h
      substituteInPlace displays.cpp \
        --replace-fail '#include <QTimer>' '#include <QTimer>
#include "panelprobe.h"' \
        --replace-fail 'QTimer settle;' 'PanelProbe probe;
    QTimer settle;'
      ''}
      substituteInPlace displays.cpp \
        --replace-fail 'output->isInternal()' 'output->name() == QStringLiteral("Virtual-1")' \
        --replace-fail 'QPromise<void> shown;' 'QPromise<void> shown;
    const std::chrono::steady_clock::time_point began = std::chrono::steady_clock::now();' \
        --replace-fail 'void presented(OutputFrame *, std::chrono::nanoseconds, PresentationMode,' 'void presented(OutputFrame *, std::chrono::nanoseconds flip, PresentationMode,' \
        --replace-fail 'cover->shown.finish();' 'qWarning() << "TEST protected panel presented" << flip.count()
                << std::chrono::duration_cast<std::chrono::microseconds>(cover->began.time_since_epoch()).count()
                << std::chrono::duration_cast<std::chrono::microseconds>(std::chrono::steady_clock::now().time_since_epoch()).count();
            cover->shown.finish();' \
        --replace-fail 'panel = output;' 'panel = output;
        qWarning() << "TEST panel bound";
        connect(output->renderLoop(), &RenderLoop::framePresented, this,
            [this, first = true](RenderLoop *, std::chrono::nanoseconds flip) mutable {
                if (first) qWarning() << "TEST first panel flip" << flip.count();
                first = false;
                if (cover && cover->isVisible()) qWarning() << "TEST pending flip" << flip.count();
            });' \
        --replace-fail 'if (o == panel) panel = nullptr;' 'if (o == panel) {
                qWarning() << "TEST panel lost";
                panel = nullptr;
            }' \
        --replace-fail 'output->renderLoop()->inhibit();' 'output->renderLoop()->inhibit();
            qWarning() << "TEST quarantined";
            connect(output->renderLoop(), &RenderLoop::frameRequested, this, [] {
                qCritical() << "TEST untrusted frame";
            });'
    '';
  });
  displays = virtualDisplays loginKwin.displays;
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
      inherit displays;
      saver = virtualPanel loginKwin.saver;
      capture = virtualPanel loginKwin.capture;
    } // pkgs.lib.optionalAttrs drmTrace {
      kwin = traceKwin;
    };
  };
  stock = import ../../session/package.nix {
    inherit pkgs;
    src = spaces;
    loginKwin = kde // {
      inherit (loginKwin) capture shadows corners;
      displays = virtualDisplays (import ../../session/kwin/displays {
        pkgs = compositorPkgs; locker = kde.kscreenlocker;
      });
    };
  };
  fixed = import ../../session/package.nix {
    inherit pkgs;
    src = spaces;
    player = spaces.inputs.moyo.packages.${system}.default;
    loginKwin = loginKwin // { inherit displays; };
  };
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
    ${if monitors then ''
      exercise ${trial} ${driver trial} primary-displays
      while ! test -e start-attached; do sleep 0.1; done
      exercise ${trial} ${driver trial} primary-attached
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
      qemu.options = if monitors then [
        "-vga none" "-device virtio-vga,id=panel,max_outputs=2,xres=1440,yres=900"
      ] else [ "-vga virtio" ] ++ pkgs.lib.optionals (manual || resume || firstEdit != null) [
        "-global virtio-vga.xres=1920" "-global virtio-vga.yres=1200"
      ];
    };
    hardware.graphics.enable = true;
    boot.kernelModules = [ "virtio_gpu" "udmabuf" ];
    users.users.locktest = { isNormalUser = true; extraGroups = [ "render" ]; };
    services.getty = { autologinUser = "locktest"; autologinOnce = true; };
    security.pam.services.kde = { fprintAuth = false; p11Auth = false; };
    environment.etc."spaces-force-queue" = pkgs.lib.mkIf forceQueue { text = "test"; };
    environment.etc."spaces-lock-test".text = "disposable guest";
    environment.etc."spaces-drm-trace.py" = pkgs.lib.mkIf drmTrace { source = ./drm/trace.py; };
    environment.etc."spaces-manual-test" = pkgs.lib.mkIf manual { text = "manual"; };
    environment.systemPackages = with pkgs; [ dbus kbd shadow python3 procps ];
    programs.bash.loginShellInit = ''
      if [ "$(tty)" = /dev/tty1 ] && [ "$USER" = locktest ]; then
        ${run} || touch "$HOME/failed"
      fi
    '';
  };
  testScript = if monitors then builtins.readFile ./test_displays.py else if firstEdit != null then
    builtins.replaceStrings [ "@sequence@" ] [ firstEdit ] (builtins.readFile ./test_edit.py)
  else builtins.readFile (if resume then ./test_resume.py else ./test.py);
}
