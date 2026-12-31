{ pkgs, player }:
let worker = import ./worker.nix { inherit player; };
in pkgs.runCommand "spaces-protected-landscape" {
  passthru = { inherit worker; };
  nativeBuildInputs = [ pkgs.stdenv.cc pkgs.pkg-config ];
  buildInputs = [ pkgs.qt6.qtbase pkgs.qt6.qtdeclarative ];
} ''
  dir="$out/lib/qt-6/qml/SpacesLandscape"
  mkdir -p "$dir"
  printf 'module SpacesLandscape\nplugin landscape\n' > "$dir/qmldir"
  cp ${./framepump.h} framepump.h
  substitute ${./landscape.cpp} landscape.cpp --replace-fail '@worker@' '${worker}/bin/still'
  ${pkgs.qt6.qtbase}/libexec/moc $(pkg-config --cflags Qt6Quick) landscape.cpp -o landscape.moc
  $CXX -std=c++20 -O2 -fPIC -shared landscape.cpp $(pkg-config --cflags --libs Qt6Quick) -o "$dir/liblandscape.so"
''
