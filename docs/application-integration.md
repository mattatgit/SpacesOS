# Application integration review

## Window and application actions

Spaces offers Quit from the current application name and the context menu of a running Home tool. A menu retains its original target through a temporary Wayland popup focus change. The workspace bridge checks Home and the observed window set again before dispatch. It never treats the title as an identity, signals application processes or cascades through windows. An existing app menu remains available.

Notes supplies an opt-in GTK quit action. The single-window fallback sends an ordinary close request, allowing the app to ask about unsaved changes or stay resident. GTK application IDs alone do not establish D-Bus ownership. Unverified, multi-window and cross-Space targets need an unambiguous app-owned quit contract. Materials Studio keeps its separate confirmed stop and return path. Pinning changes only the shortcut layout. Sign out remains a separate session action.

## Fullscreen and client headers

The centre frame slot invokes the same fullscreen action as Super+F11. The top edge reveals a single Restore button on the active fullscreen window's output. It holds no keyboard focus, checks the exact toplevel again on release and leaves the Studio wrapper alone. The rest of the frame returns on restore.

The installed ChatGPT Electron client requests a hidden Linux title bar with an overlay and declares its own draggable header regions. An application can still request maximisation there. The Spaces title double-click setting applies to compositor frames. Avoid suppressing client requests by app name. For KWin, verify the same ownership boundaries, output-local edge reveal, restore geometry, folded windows and lock stacking before changing the everyday session.

## Modal regression

An XDG transient mapped into the normal scene tree could receive keyboard focus while the document remained in the always-on-top tree above it. Raising the dialog within its own tree could not cross that boundary. The labwc change keeps same-workspace transients with the raised parent, including when the parent changes layer after mapping. It does not force a global topmost window or move the family into another Space.

Use a disposable document and the title context menu’s Always on Top action. Edit, close once and check that Save, Discard and Cancel are visible. Escape must return to the same document. Repeat with an ordinary window. The isolated check reproduced the occlusion with a pinned parent. Normal placement also passed after a simulated lock and output cycle on the earlier version. There is no evidence that sleep alone caused the original report. Check the real lid case separately.

## Architecture and Design note on the generated client

The compositor supplies the outer title, drag area, Fold, Fullscreen and Close. The installed runtime hides its GTK title widget while retaining decorations. Inkpad draws a white canvas with independent rounded upper corners. A compositor overlay cannot remove that inner inset reliably.

If generated apps are retained, offer a reusable presentation convention for a server-decorated window. Give the content a flush, square upper edge with matching colour, no extra shadow or inset and exactly one title and control row. Preserve document dirty state, resize, drag, Fold, deliberate fullscreen and restore. Prefer a normal parented, modal, keyboard-accessible native dialog with Save, Discard and Cancel. Map Escape to Cancel and run a pending close only after successful save or explicit discard. Keep file chooser cancellation and I/O errors non-destructive. The present app already owns these decisions. The visual dialog redesign belongs with its generated UI or runtime.

The desktop has no new editor dependency. No external project or runtime edits are assumed. Before everyday KWin adoption, repeat the parent-layer and wake regression, establish verified app/window/Space ownership and quit routing, and check focus handback, keyboard shortcuts, private panel visibility, the independent greeter and recovery path on the candidate.
