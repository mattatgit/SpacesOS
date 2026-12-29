let
  lock = builtins.fromJSON (builtins.readFile ../../flake.lock);
  input = lock.nodes.${lock.root}.inputs.nixpkgs;
  pkgs = import (builtins.fetchTree lock.nodes.${input}.locked) {};
in
pkgs.mkShellNoCC {
  packages = [ (pkgs.python3.withPackages (ps: [ ps.cryptography ])) ];
}
