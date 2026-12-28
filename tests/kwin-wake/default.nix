# A private Wayland parent normally supplies absolute positions with zero
# delta. Feed relative motion and touchpad holds through KWin's input stack
# in this test build only. Never add the adapter to the login plugin.
{ spaces }:
let
  system = "x86_64-linux";
  pkgs = spaces.inputs.nixpkgs.legacyPackages.${system};
  lock = builtins.fromJSON (builtins.readFile ../../experiments/blur/flake.lock);
  kde = import ../../session/kwin/locker.nix {
    pkgs = import (builtins.fetchTree lock.nodes.nixpkgs.locked) { inherit system; };
  };
  probe = kde.saver.overrideAttrs (old: {
    postPatch = old.postPatch + "\n" + ''
      cp ${./relative.inc} relative.inc
      substituteInPlace saver.cpp --replace-fail 'const QByteArray value(packet, n);' \
        'const QByteArray value(packet, n);
        #include "relative.inc"'
    '';
  });
  login = import ../../session/package.nix {
    inherit pkgs;
    src = spaces;
    player = spaces.inputs.moyo.packages.${system}.default;
    loginKwin = kde // { saver = probe; };
  };
in login.overrideAttrs (old: {
  buildCommand = old.buildCommand + ''
    cd "$out/lib/spaces/session/kwin"
    chmod u+w . check_saver.py notes.js
    cp ${./gestures.py} gestures.py
    # Observe complete button pairs only in the synthetic Notes editor.
    substituteInPlace notes.js --replace-fail 'Gtk.main();' \
      'let clicks = "";
       for (const [signal, code] of [["button-press-event", "D"], ["button-release-event", "U"]]) {
           editor.connect(signal, () => {
               clicks += code;
               GLib.file_set_contents(GLib.get_home_dir() + "/clicks", clicks);
               return false;
           });
       }
       Gtk.main();'
    substituteInPlace check_saver.py --replace-fail 'return self.caret()' \
      'from gestures import exercise
                return exercise(self)'
  '';
})
