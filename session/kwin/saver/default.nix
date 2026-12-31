{ pkgs, locker }:
let
  kde = pkgs.kdePackages;
in
assert kde.kwin.version == "6.8.4";
pkgs.stdenv.mkDerivation {
  pname = "spaces-ridgeline";
  version = kde.kwin.version;
  src = ./.;
  postPatch = "cp ${../homebinding.h} homebinding.h; cp ${../motion/framepump.h} framepump.h";
  nativeBuildInputs = [ pkgs.cmake pkgs.pkg-config kde.extra-cmake-modules ];
  buildInputs = with pkgs; [
    kde.kwin locker kde.kidletime qt6.qtbase qt6.qtdeclarative kde.kconfig kde.kcoreaddons kde.kwindowsystem
    wayland libepoxy libdrm vulkan-headers vulkan-loader
  ];
  dontWrapQtApps = true;
}
