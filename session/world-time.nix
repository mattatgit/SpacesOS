{ pkgs }:
pkgs.stdenv.mkDerivation {
  pname = "spaces-time";
  version = "1";
  dontUnpack = true;
  nativeBuildInputs = [ pkgs.pkg-config pkgs.qt6.qtbase ];
  buildInputs = [ pkgs.qt6.qtbase pkgs.qt6.qtdeclarative ];
  dontWrapQtApps = true;
  buildPhase = ''
    substitute ${./world-time.cpp} time.cpp --replace-fail '@zonetab@' '${pkgs.tzdata}/share/zoneinfo/zone.tab'
    ${pkgs.qt6.qtbase}/libexec/moc $(pkg-config --cflags-only-I Qt6Qml) time.cpp -o time.moc
    $CXX -std=c++20 -shared -fPIC time.cpp -o libspacestime.so $(pkg-config --cflags --libs Qt6Qml)
  '';
  installPhase = ''
    mkdir -p $out/Spaces/Time
    cp libspacestime.so $out/Spaces/Time/
    printf 'module Spaces.Time\nplugin spacestime\n' > $out/Spaces/Time/qmldir
  '';
}
