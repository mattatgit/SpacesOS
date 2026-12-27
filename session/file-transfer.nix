{ pkgs }:
pkgs.stdenv.mkDerivation {
  pname = "spaces-file-transfer";
  version = "1";
  dontUnpack = true;
  nativeBuildInputs = [ pkgs.pkg-config pkgs.qt6.qtbase ];
  buildInputs = [ pkgs.qt6.qtbase pkgs.qt6.qtdeclarative ];
  dontWrapQtApps = true;
  buildPhase = ''
    cp ${./file-transfer.cpp} transfer.cpp
    cp ${./media.h} media.h
    substituteInPlace media.h --replace-fail '@ffmpeg@' '${pkgs.ffmpeg-headless}/bin/ffmpeg'
    ${pkgs.qt6.qtbase}/libexec/moc $(pkg-config --cflags-only-I Qt6Quick) media.h -o moc_media.cpp
    ${pkgs.qt6.qtbase}/libexec/moc $(pkg-config --cflags-only-I Qt6Quick) transfer.cpp -o transfer.moc
    $CXX -std=c++20 -shared -fPIC transfer.cpp moc_media.cpp -o libtransfer.so $(pkg-config --cflags --libs Qt6Quick)
  '';
  installPhase = ''
    mkdir -p $out/Spaces/Transfer
    cp libtransfer.so $out/Spaces/Transfer/
    printf 'module Spaces.Transfer\nplugin transfer\n' > $out/Spaces/Transfer/qmldir
  '';
}
