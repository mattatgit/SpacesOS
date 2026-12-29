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

### Focused adapter regressions

Run `nix develop --command python3 -B -m unittest -v session.kwin.openstudio.test_core_link.TimingTests` for the [two review corrections](https://github.com/mattatgit/SpacesOS/issues/115#issuecomment-8182656177).

- **Release and Home.** An Owner moves Folds from x=1642 to x=1702 with 60 moves and 30 views in one second. Home follows the release by 150 ms. With both immediate receipts and a 20 ms delay per successful call, the Editor must see exactly one committed settlement at x=1702. The returning snapshot must agree. Leaving without releasing must restore x=1642.
- **Idle and return.** One publisher pauses for nine seconds while the other continues. The first view after expiry triggers a check of the existing membership before requesting a new snapshot on the same connection. The native check also pauses only the disposable shell while it is following, edits from the peer and verifies the resumed desktop with Follow off. A stationary pointer still publishes heartbeats.
- **Safety checks.** A blocked receipt must not delay hiding Ithos. Already accepted actions keep their order on that connection. A disconnect discards pending actions. Resumed publications cannot undo Home, membership removal or device revocation.

## Connection boundary

- [The disposable runner](local_core.py) registers two temporary devices before launching the unchanged Core service. Each client runs Core’s own probe with its own anonymous pipes and device proof. The owner invites Leo through Core and Leo accepts. Only the automated check has an inherited control pipe for interruption and membership tests.
- [The desktop adapter](core_link.py) consumes authenticated streams. It matches replies by sequence, processes interleaved events, and forwards only board operations from the canvas. The KWin selection channel controls entry and device-wide Home. Both users start at 100% and can move independently. The sample seat selects portrait art and colours. Core supplies membership, role, presence IDs, names, holds and committed state.
- The adapter keeps at most one unsent sample of each kind (camera view, move and lease renewal). A release supplies its own final position. Home hides the scene immediately, drops unsent samples and sends the device-wide Home command after earlier explicit actions on the same healthy connection.
- On loss, both the adapter and scene discard live state. A fresh proof, status check and snapshot precede resumed editing. No offline changes are queued. Core’s SQLite store survives service restarts within the run. The local service accepts pipe descriptors at launch. Two spare connections allow individual reconnects, after which the runner restarts the host against the same store to replenish them.
- The local fixture trusts one OS user and its disposable launcher. Network transport, actual accounts, invitation UI and physical trials remain separate. No host work or login change is needed.
