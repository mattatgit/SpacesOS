# Personal Files

Use the [everyday desktop](daily-session.md#files-and-apps) or run `scripts/spaces-session nested --disposable` from the development shell. The second option has its own Home. For an everyday update, follow the [verified build workflow](build.md). No host change is needed for Files.

## One catalogue

The shell owns a single LocalFolder and one private GJS worker. Sidebar and manager share its current collection, folder, query, selection and preview. Grid and list positions are in memory. Visible folders refresh automatically. F5 repeats a search to discover new matches. Existing search hits are rechecked while visible. Searches walk readable names without following symlinks, skip hidden files and stop after 500 results. Closing Files cancels the search.

Only references, favourite order and personal usage times persist in the owner-only XDG state file `SpacesOS/files.json`. References combine storage, relative path, device, inode and creation time where available. File contents stay at source. A moved or replaced file can require a new favourite. Stale references stay hidden.

- **Recent** records the last 100 files used via an image or text preview, successful local launch request or accepted file drag. It cannot observe arbitrary activity in other applications. Scans and stars do not count.
- **Shared** uses explicit contributions by others. It is normally empty. Only the opt-in Ithos fixture supplies this data. Home aggregates accessible contributions. Ithos shows its own. Local modification times never create contributions.
- **Favourites** is personal and ordered. Access is checked independently on each use. Removing a star leaves the file intact.

Quick view supports common raster images up to 64 MB and the first 16 KiB of text. Other files show details. Opening depends on a visible default desktop handler. There is no content index, distributed storage or destructive operation.

## Private boundaries

These are local labwc workspaces in one Unix account. Files appears on the shell layer only in a confirmed context. There is no remote shared surface, process isolation or screen-capture protection. Do not enable personal overlays on a future broadcast output without an independently private surface.

In Home, a deliberate drag offers one local file URI to a compatible local client with a copy action. The drag image is generic. The Qt helper rechecks the gesture token, canonical path, device, inode and readability at data retrieval. Switching Spaces invalidates the offer. A receiving local application can retain a URI it already received. Never use this mechanism for a shared destination. External open and drag are disabled outside Home and for fixture items. A future shared transfer needs a separate permission and delivery mechanism.

## Disposable checks

Run `python3 -B session/test_manager.py` from the development shell. The suite creates a temporary Home and a second storage root, exercises the worker across restarts, simulates contributions and revocation, and checks that replacement files, links and disallowed offers fail.

For an interactive fixture, set `SPACES_FILES_FIXTURE=1` only for a disposable shell. In that profile’s XDG state directory create `SpacesOS/files-fixture`, put a disposable `Studio.png` there and give its hidden `.access.json` this content.

```json
{"access":true,"contributions":[{"id":"Studio.png","by":"Guest","when":1721337333000}]}
```

Preview and star the image in Shared. Check its independent presence in Recent and Favourites. Switch to Ithos, reopen the sidebar and try an empty scoped search. Dragging out should report the Home restriction. Remove the fixture grant while previewing to check that the preview and results disappear. Discard the test profile afterwards. Do not enable this fixture in a normal login.

## Image quick view and navigation

Click an image from Overview, any collection, search or a folder. Left and Right follow the originating image order captured before Recent changes. Escape closes quick view. From an expanded sidebar detail, Escape again returns to the sidebar. Use the slider, Ctrl++ and Ctrl+- to zoom. Manual zoom starts at 25%. Fit may go smaller. Drag to pan. The transition uses the visible thumbnail’s painted bounds for 225 ms on entry and 175 ms on return. If the thumbnail has left the viewport, the viewer fades. Reduce Motion skips both. Preview controls have accessible names and suppress underlying tile tooltips. Click the percentage for actual pixels (Ctrl+1) or Fit (Ctrl+0). Information (Ctrl+I) includes a native Show in folder action. Alt+Left, Alt+Right and Alt+Up navigate the browser. Hover or focus a tile to show its star.

The worker checks image headers at preview time. Images over 100 megapixels or 64 MB fall back to details. The asynchronous decode is bounded to 4096 pixels per side, so large images can be soft at actual size. Unsupported formats show details. There is no implicit sharing or editable file operation.

**External launch audit.** Native navigation, reveal and preview do not invoke a desktop launcher. Open ↗ explicitly asks the validated local default handler to open a Home file. GNOME Files ↗ opens the current Home folder and Bin ↗ opens the system wastebasket. Apps and any saved Nautilus pin remain deliberate application launches. No file association changes.

**Design follow-up.** Define contextual actions and range selection, rename and new folder, copy, move and duplicate with conflict resolution, extended properties, Open With, trash and restore, and PDF, media and richer text previews. Review actual-size controls, sidebar detail, keyboard focus and the unavailable state. Keep sharing disabled until a permission-aware destination exists.
