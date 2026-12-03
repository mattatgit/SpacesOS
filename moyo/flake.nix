{
  description = "Still, a native procedural animation player for Linux";

  inputs.nixpkgs.url = "github:NixOS/nixpkgs/nixos-26.05";

  outputs = { nixpkgs, ... }:
    let
      forLinux = nixpkgs.lib.genAttrs [ "x86_64-linux" "aarch64-linux" ];
      runtimePath = pkgs: pkgs.lib.makeLibraryPath [
        pkgs.libxkbcommon
        pkgs.vulkan-loader
        pkgs.wayland
      ];
    in {
      packages = forLinux (system:
        let pkgs = nixpkgs.legacyPackages.${system};
        in {
          default = pkgs.rustPlatform.buildRustPackage {
            pname = "still";
            version = "0.1.0";
            src = pkgs.lib.fileset.toSource {
              root = ./.;
              fileset = pkgs.lib.fileset.unions [ ./Cargo.toml ./Cargo.lock ./src ];
            };
            cargoLock.lockFile = ./Cargo.lock;
            nativeBuildInputs = [ pkgs.makeWrapper ];

            postFixup = ''
              wrapProgram "$out/bin/still" --prefix LD_LIBRARY_PATH : "${runtimePath pkgs}"
            '';

            meta.mainProgram = "still";
          };
        });

      devShells = forLinux (system:
        let pkgs = nixpkgs.legacyPackages.${system};
        in {
          default = pkgs.mkShell {
            packages = with pkgs; [ cargo clippy rustc rustfmt time vulkan-tools ];
            shellHook = ''
              export LD_LIBRARY_PATH="${runtimePath pkgs}''${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
            '';
          };
        });
    };
}
