{ pkgs, protocols }:
pkgs.runCommand "spaces-display-power" {
  nativeBuildInputs = [ pkgs.stdenv.cc pkgs.pkg-config pkgs.wayland-scanner ];
  buildInputs = [ pkgs.wayland ];
} ''
  protocol=${protocols}/share/plasma-wayland-protocols/dpms.xml
  wayland-scanner client-header "$protocol" dpms-client.h
  wayland-scanner private-code "$protocol" dpms.c
  mkdir -p "$out/bin"
  $CC -O2 -Wall -I. ${./display-power.c} dpms.c $(pkg-config --cflags --libs wayland-client) -o "$out/bin/spaces-display-power"
''
