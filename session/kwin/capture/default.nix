{ pkgs }:
let
  kde = pkgs.kdePackages;
in
assert kde.kwin.version == "6.8.4";
pkgs.stdenv.mkDerivation {
  pname = "spaces-f11";
  version = kde.kwin.version;
  src = ./.;
  nativeBuildInputs = [ pkgs.cmake pkgs.pkg-config kde.extra-cmake-modules ];
  buildInputs = with pkgs; [
    kde.kwin qt6.qtbase qt6.qtdeclarative kde.kconfig kde.kcoreaddons kde.kwindowsystem
    wayland libepoxy libdrm vulkan-headers vulkan-loader
  ];
  dontWrapQtApps = true;
  # Reuse only KWin's single-output renderer and its offscreen layer.
  # Never compile the D-Bus adaptor, plugin entry, window or area methods.
  postPatch = ''
    cp ${../homebinding.h} homebinding.h
    tar -xf ${kde.kwin.src} --strip-components=4 --wildcards '*/src/plugins/screenshot/screenshot.cpp' '*/src/plugins/screenshot/screenshotlayer.*'
    sed -n '1,9p; /^static bool shouldFilterWindowFromCapture/,/^}/p; /^std::optional<QImage> ScreenShotManager::takeScreenShot(LogicalOutput/,/^}/p' screenshot.cpp > renderer.inc
    substituteInPlace renderer.inc \
      --replace-fail 'ScreenShotManager::takeScreenShot' 'renderOutput' \
      --replace-fail 'sceneView.prePaint();' 'const auto corners = excludeDisplayCorners(sceneView, screen); sceneView.prePaint();' \
      --replace-fail 'window->pid() == *pidToHide' '(window->isOnScreenDisplay() && window->pid() == *pidToHide)'
    grep -q 'return snapshot;' renderer.inc
  '';
}
