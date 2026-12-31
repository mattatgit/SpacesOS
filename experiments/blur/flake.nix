{
  description = "Isolated compositor probes for #27";
  inputs.nixpkgs.url = "github:NixOS/nixpkgs/23bf3288d87fd6d46b0f2ef6e7050b770839f5d6";
  outputs = { self, nixpkgs }:
  let
    compositor = pkgs: {
      kscreen = pkgs.kdePackages.libkscreen;
      kwin = assert pkgs.lib.versionAtLeast pkgs.kdePackages.kwin.version "6.7"; pkgs.kdePackages.kwin;
    };
    pkgs = nixpkgs.legacyPackages.x86_64-linux;
  in {
    packages.aarch64-linux = compositor nixpkgs.legacyPackages.aarch64-linux;
    packages.x86_64-linux = compositor pkgs // {
      scene = pkgs.labwc.overrideAttrs (old: {
        version = "0.20.3";
        src = pkgs.fetchFromGitHub {
          owner = "grigio";
          repo = "labwc";
          rev = "0cb14d0fb21c20fb659964f4ae5869599680ca2d";
          hash = "sha256-MHVU9ZfMCSflGZyTNaN9BC3zZ3uS5NTYX0/nfoITejA=";
        };
        buildInputs = [ pkgs.scenefx pkgs.libGL ] ++ old.buildInputs;
      });
    };
  };
}
