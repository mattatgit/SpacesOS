# Files playback and Quick Look · #78

The playback change can be reviewed at `5572a7c` on its own. The full branch adds independent windows to the confirmed single-Home KWin login. The multi-desktop development experiment keeps its original in-panel route.

- Activate a completed local MP4 in Files or Sidebar Recents. Use Play, Pause, the time slider and Mute. Grids never start a player. A missing poster leaves Play available. A silent recording has a disabled Silent control.
- Use Down from search, navigate with the arrow keys or Control-click to select. Space on a selected image or video opens a native Quick Look window. Left and Right walk the original order of eligible media. Space or Escape returns to the original selection. Search and chat retain normal typing. Click and Return retain the existing opening routes.
- Keep Open releases the temporary slot and closes the originating panel. The same client remains movable, resizable and available to the switcher. Ctrl+W or the window close button closes it. A new Quick Look leaves kept windows alone. Independent viewers are restricted to confirmed Home. Files drops them on loss of that context, lock or an invalidated source.

## Boundaries

The packaged Qt Multimedia FFmpeg backend handles playback through a pinned local descriptor. Files checks the identity, version, regular file type and path beneath Home without following links. The separate poster worker reads one descriptor at a time with a forced MOV demuxer, external references disabled, a time limit and one small JPEG result. It samples up to ten seconds, skips nearly black frames and honours display rotation. A changed version cannot reuse an earlier poster. Withdrawn rows lose their presentation and the bounded in-memory cache is cleared on context change. Browsing alone never writes Recents.

The first target is ordinary H.264/AAC MP4 and silent H.264 recordings. Unusual containers, audio-only files, DRM, HDR accuracy and codec combinations outside that set have no compatibility guarantee. The first playable frame may differ from the poster. Confirm sound hardware, actual Alt+Tab and touchpad feel separately if approved.

## Reproduce privately

Use the [KWin login test prerequisites](LOGIN.md) and a clean checkout. This runs a disposable session with a private null audio sink under a headless parent. It uses generated media, simulated keyboard and pointer input and a 1920 × 1200 output at 150%. The fixture adds probes to a temporary shell copy only.

```sh
login=$(nix build --no-link --print-out-paths .#kwin-login)
test "$(cat "$login/spaces-revision")" = "$(git rev-parse HEAD)"
evidence=$(mktemp -d)
SPACES_RECORD_UI=1 "$login/libexec/check-kwin-login" --media "$evidence/media"
```

Omit the recording flag for stills only. Use `--look` with a fresh output directory for the window checks alone. Use `--scroll` to preview a selection several rows down in a 36-item folder and in both Recent grids. Space and Escape restore the selected item and preserve the offset if it remains visible. An ordinary refresh preserves a deliberately scrolled-away position. Keep all evidence off the public repository.
