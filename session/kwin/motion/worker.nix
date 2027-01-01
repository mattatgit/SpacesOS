# Recompile only the lock helper, using the flake's exact in-tree Moyo.
# Keep the standalone player, its CLI and its artwork unchanged.
{ player }:
player.overrideAttrs (old: {
  pname = "spaces-lock-frames";
  postPatch = (old.postPatch or "") + ''
    cp ${./frames.rs} src/frames.rs
    substituteInPlace src/main.rs \
      --replace-fail 'mod renderer;' 'mod renderer; mod frames;' \
      --replace-fail 'options.resolve_seed()?;' 'options.resolve_seed()?;
        if let Ok(size) = std::env::var("SPACES_LOCK_FRAME_SIZE") {
            return frames::run(&options, &size);
        }'
  '';
})
