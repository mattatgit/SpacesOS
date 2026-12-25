{ pkgs }:
let
  assets = ../../dock/assets;
  face = pkgs.replaceVars ./face.h {
    tight = builtins.path { path = ../../dock/assets/fonts/InterTight-Variable.ttf; };
    inter = builtins.path { path = ../../file-drop/app/assets/wormhole/Inter-Medium.ttf; };
  };
  graphics = with pkgs; [ cairo pango fontconfig ];
  wallpapers = pkgs.runCommand "spaces-lock-wallpapers" {
    nativeBuildInputs = [ (pkgs.python3.withPackages (p: [ p.pillow ])) ];
  } ''
    mkdir "$out"
    python3 - "$out" <<'PY'
    from PIL import Image, ImageEnhance, ImageFilter
    import sys
    for name, image in [
        ("home", Image.open("${assets}/space-1.png").crop((46,94,1874,1313))),
        ("ithos", Image.open("${assets}/ithos-wallpaper.jpg")),
    ]:
        image = image.convert("RGB")
        image.thumbnail((1024,1024))
        blurred = image.filter(ImageFilter.GaussianBlur(28))
        ImageEnhance.Brightness(blurred).enhance(0.47).save(f"{sys.argv[1]}/{name}.png")
    PY
  '';
  renderer = pkgs.runCommand "spaces-lock-samples" {
    nativeBuildInputs = [ pkgs.pkg-config pkgs.stdenv.cc ];
    buildInputs = graphics;
  } ''
    mkdir -p $out/bin
    cp ${face} face.h
    cp ${./geometry.h} geometry.h
    $CC -O2 -I. ${./preview.c} $(pkg-config --cflags --libs pangocairo fontconfig) -lm -o $out/bin/render
  '';
in {
  inherit wallpapers face graphics;
  # The separate timer has no logind connection. Only the always-on
  # sleep/lock listener should use the system bus and its delay inhibitor.
  timer = pkgs.swayidle.overrideAttrs (old: {
    mesonFlags = (old.mesonFlags or []) ++ [ "-Dlogind=disabled" ];
  });
  locker = pkgs.swaylock.overrideAttrs (old: {
    patches = (old.patches or []) ++ [ ./swaylock.patch ];
    buildInputs = old.buildInputs ++ graphics;
    postPatch = (old.postPatch or "") + ''
      cp ${face} face.h
      cp ${./geometry.h} geometry.h
      cp ${./pointer.h} pointer.h
      cp ${./spaces.h} spaces.h
    '';
  });
  preview = pkgs.writeShellApplication {
    name = "spaces-lock-preview";
    text = ''
      dir=$(mktemp -d ./lock-preview.XXXXXX)
      echo "Writing dummy samples to $dir"
      cd "$dir"
      exec ${renderer}/bin/render ${wallpapers}
    '';
  };
}
