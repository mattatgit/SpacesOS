{ pkgs, demo ? false }:

pkgs.localsend.overrideAttrs (old: {
  pname = "file-drop";
  src = builtins.path {
    name = "file-drop-source";
    path = ./.;
    filter = path: type:
      pkgs.lib.cleanSourceFilter path type
      && !(builtins.elem (baseNameOf path) [ ".dart_tool" ".flutter-plugins" ".flutter-plugins-dependencies" "build" "ephemeral" ]);
  };
  sourceRoot = "file-drop-source/app";
  postPatch = pkgs.lib.optionalString demo ''
    substituteInPlace linux/CMakeLists.txt \
      --replace-fail 'org.spacesos.filedrop' 'org.spacesos.filedrop.Demo'
  '';
  preBuild = ''
    jq '(.packages[] | select(.name == "common").rootUri) = "../../common/"' \
      .dart_tool/package_config.json > .dart_tool/local-config.json
    mv .dart_tool/local-config.json .dart_tool/package_config.json
  '';
  flutterBuildFlags = old.flutterBuildFlags ++ pkgs.lib.optionals demo [ "--target=lib/file_drop_demo.dart" ];
  desktopItems = [
    (pkgs.makeDesktopItem {
      name = if demo then "org.spacesos.filedrop.Demo" else "org.spacesos.filedrop";
      exec = "file_drop";
      icon = "org.spacesos.filedrop";
      desktopName = if demo then "Wormhole Demo" else "Wormhole";
      categories = [ "Utility" "FileTransfer" ];
    })
  ];
  postInstall = ''
    install -Dm644 ${./app/linux/wormhole.svg} \
      "$out/share/icons/hicolor/scalable/apps/org.spacesos.filedrop.svg"
  '';
  extraWrapProgramArgs = ''
    ''${gappsWrapperArgs[@]} --prefix LD_LIBRARY_PATH : $out/app/file-drop/lib
  '';
  meta = old.meta // {
    description = "Send files and text to your paired computer";
    mainProgram = "file_drop";
  };
})
