# Open Studio 04 · two desktops, one local Ithos

[Build handoff #115](https://github.com/mattatgit/SpacesOS/issues/115) combines the approved [Framed 02 desktop](https://github.com/mattatgit/SpacesOS/pull/110) at `bce1493` with [Core's local service](../../../core/openstudio/README.md) at `6ccec12`. It runs on one Wayland machine. There is no network listener, account sign-in or installation step.

## Try the review build

From the repository root on the review branch, run one of these commands.

| Command | Participants |
| --- | --- |
| `scripts/spaces-kwin --open-studio-core` | Iris owns Ithos. Leo can edit. |
| `scripts/spaces-kwin --open-studio-core-viewer` | Iris owns Ithos. Leo can navigate and see changes. |

The two outer KWin windows can overlap. Use the parent window switcher to move between them. The top bar identifies each desktop. **Exit both desktops** in either window, closing either outer window, or `scripts/spaces-kwin --stop` from another terminal in the parent session ends the entire study. This discards its temporary identities, homes and database. Going to personal Home in the dock keeps the study running.

1. On Iris’s desktop, click **All** at lower left. Open Files and close it. The prints stay fixed. Click the distant pink Folds print, then drag it.
2. On Leo’s desktop, type a sleeve title and hover over a swatch. The draft and preview stay local. Press Return and click a swatch to share the changes. The two cameras remain independent.
3. In All, click the other portrait to visit once at 100%. Right-click it for **Follow**. Escape stops following. The house recentres Ithos at 100%. Backspace retrieves the previous view.
4. Right-click a print, choose **Pick up** and move the pointer. Use Spaces in the dock to go Home without placing the print. The other participant sees it return and can keep editing. Re-enter Ithos through the dock to see the changes.
5. In the Viewer run, try dragging a print at 100%. The view pans. The sleeve shows **View only**. Leo can still use All and visit Iris.

The earlier [standalone desktop and two-window study](README.md) are still available under their original commands.

## Reproduce the isolated checks

Use the nested candidate’s [virtual display requirements](../README.md). Each desktop gets its own private 1920 × 1200 parent at 150%, KWin process, Quickshell, bus, runtime directory and Home. The check sends input only to those virtual displays. Keep captures private.

```sh
nix develop --command python3 -B -m unittest core.openstudio.test_service session.kwin.openstudio.test_core_link
nix develop --command python3 -B session/kwin/openstudio/test_room.py
nix develop --command env QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software qmltestrunner -input session/kwin/openstudio/tests
review=$(mktemp -d)
scripts/spaces-kwin --check-open-studio-core "$review/normal"
SPACES_REDUCED_MOTION=1 scripts/spaces-kwin --check-open-studio-core "$review/reduced"
```

Add `SPACES_RECORD_UI=1` to a check to record each virtual parent. Interactive launches do not record. The check moves Folds, edits the sleeve, visits once, leaves mid-move, breaks an active Follow by dropping a client, then interrupts Core during a second move. It holds recovery until personal Home opens, checks the restored board, removes Leo and verifies denied re-entry before granting a fresh Viewer membership.

## Connection boundary

- [The disposable runner](local_core.py) registers two temporary devices before launching the unchanged Core service. Each client runs Core’s own probe with its own anonymous pipes and device proof. The owner invites Leo through Core and Leo accepts. Only the automated check has an inherited control pipe for interruption and membership tests.
- [The desktop adapter](core_link.py) consumes authenticated streams. It matches replies by sequence, processes interleaved events, and forwards only board operations from the canvas. The KWin selection channel controls entry and device-wide Home. Both users start at 100% and can move independently. The sample seat selects portrait art and colours. Core supplies membership, role, presence IDs, names, holds and committed state.
- On loss, both the adapter and scene discard live state. A fresh proof, status check and snapshot precede resumed editing. No offline changes are queued. Core’s SQLite store survives service restarts within the run. The local service accepts pipe descriptors at launch. Two spare connections allow individual reconnects, after which the runner restarts the host against the same store to replenish them.
- The local fixture trusts one OS user and its disposable launcher. Network transport, actual accounts, invitation UI and physical trials remain separate. No host work or login change is needed.
