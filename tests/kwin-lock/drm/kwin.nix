# Only the explicitly requested two-head VM uses this KWin build.
{ kde, intervention ? false }:
assert kde.kwin.version == "6.8.4";
kde.kwin.overrideAttrs (old: {
  patches = (old.patches or []) ++ [ ./kwin.patch ] ++ (if intervention then [ ./barrier.patch ] else []);
  postPatch = (old.postPatch or "") + ''
    cp ${./trace.h} src/displaytrace.h
  '' + (if intervention then "cp ${./barrier.h} src/barrier.h\n" else "");
})
