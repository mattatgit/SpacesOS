# Keep the same input handling in the real login and the disposable desktop.
# Only nesting needs the fullscreen xdg_toplevel and fractional output patches.
{ pkgs, nested ? false }:
let
  base = if nested then pkgs.labwc.override {
    wlroots_0_19 = pkgs.wlroots_0_19.overrideAttrs (old: {
      patches = (old.patches or []) ++ [ ./nested-output.patch ];
    });
  } else pkgs.labwc;
in base.overrideAttrs (old: {
  patches = (old.patches or []) ++ [ ./title-drag.patch ./top-edge.patch ./frame-buttons.patch ./tools-identity.patch ./transient-layer.patch ]
    ++ pkgs.lib.optional (!nested) ./lock/cover.patch
    ++ pkgs.lib.optional nested ./nested-labwc.patch;
})
