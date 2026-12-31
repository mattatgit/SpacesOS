{ pkgs }:
pkgs.runCommand "check-spaces-card-composition" {
  nativeBuildInputs = [ pkgs.stdenv.cc pkgs.pkg-config ];
  buildInputs = [ pkgs.qt6.qtbase pkgs.qt6.qtdeclarative ];
  QT_QPA_PLATFORM = "offscreen";
  QT_QUICK_BACKEND = "software";
  QML_IMPORT_PATH = "${pkgs.qt6.qtdeclarative}/lib/qt-6/qml";
  FONTCONFIG_FILE = "${pkgs.fontconfig.out}/etc/fonts/fonts.conf";
} ''
  export HOME="$TMPDIR"
  cp ${../../session/kwin/lock/PasswordCard.qml} PasswordCard.qml
  cat >Fixture.qml <<'QML'
  import QtQuick
  Item {
      width: 300; height: 300
      property string kscreenlocker_userImage: ""
      property string kscreenlocker_userName: "Test"
      Item { id: background }
      PasswordCard {
          objectName: "card"
          artwork: background; family: "sans-serif"; Component.onCompleted: focusField()
          revealed: false; blocked: false; rejected: false
          caps: false; reduced: true; solid: true
          onRevealRequested: revealed = true
          onEdited: revealed = true
          onDismissed: { clear(); revealed = false; }
      }
  }
  QML
  $CXX -std=c++20 -fPIC ${./compose.cpp} $(pkg-config --cflags --libs Qt6Quick Qt6Test) -o check
  ./check
  touch "$out"
''
