# Only the explicitly requested two-head VM uses this KWin build.
{ kde }:
assert kde.kwin.version == "6.8.4";
kde.kwin.overrideAttrs (old: {
  patches = (old.patches or []) ++ [ ./kwin.patch ];
  postPatch = (old.postPatch or "") + ''
    cp ${./trace.h} src/displaytrace.h
  '';
})
