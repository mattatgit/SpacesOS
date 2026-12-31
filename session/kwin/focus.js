// Read-only script for a single Home. Never request activation or inspect
// document titles. A popup belongs to its existing top-level window.
let last = "";
// Only the coordinates of covered shell tiles leave KWin. Never publish
// client geometry or refresh the app catalogue while a client is moving.
let covered = "[]";
let widgetsPresent = false;
function reportCover() {
    if (!widgetsPresent && covered === "[]") return;
    const windows = workspace.windowList();
    // KWin BelowLayer (1) houses the shell's compact desktop surfaces and
    // a separate, one-pixel work-area reservation. Both skip the switcher.
    const tiles = windows.filter(w => !w.deleted && w.pid === SHELL_PID && w.skipTaskbar
        && w.layer === 1 && w.height > 1);
    widgetsPresent = tiles.length > 0;
    const hidden = tiles.filter(t => windows.some(w =>
        // An opacity animation or a translucent client can leave the face
        // readable. Unknown opacity must also keep it running.
        w.normalWindow && !w.deleted && !w.hidden && !w.minimized && w.opacity === 1 && w.layer > t.layer
        && (w.fullScreen || !w.skipTaskbar) && w.pid !== t.pid
        && (!w.desktops.length || w.desktops.includes(workspace.currentDesktop))
        && (!w.activities.length || w.activities.includes(workspace.currentActivity))
        && w.x <= t.x && w.y <= t.y && w.x + w.width >= t.x + t.width && w.y + w.height >= t.y + t.height));
    const next = JSON.stringify([...new Set(hidden.map(t => t.x + "," + t.y))].sort());
    if (next === covered) return;
    covered = next;
    callDBus(FOCUS_DESTINATION, "/Focus", "org.spacesos.Focus", "Covered", covered);
}
function reportFocus() {
    reportCover();
    const confirmed = confirmedHome();
    let w = confirmed ? workspace.activeWindow : null;
    if (w && (w.dialog || w.popupWindow) && w.transientFor) w = w.transientFor;
    if (w && (!w.normalWindow || w.deleted || w.minimized)) w = null;
    const desktop = w ? String(w.desktopFileName || "") : "";
    const app = w ? String(w.resourceClass || "") : "";
    const rows = homeWindows();
    const clients = JSON.stringify(rows);
    const editor = app === "org.spacesos.Notes" && w === workspace.activeWindow
        ? rows.find(row => row.id === String(w.internalId) && !row.blocked) : null;
    const notePid = editor ? editor.pid : 0;
    const snapshot = JSON.stringify([confirmed, desktop, app, clients, notePid]);
    if (snapshot === last) return;
    last = snapshot;
    callDBus(FOCUS_DESTINATION, "/Focus", "org.spacesos.Focus", "Observe",
        confirmed, desktop, app, clients, notePid);
}
function watch(w) {
    if (w.pid === SHELL_PID && w.layer === 1 && w.height > 1) widgetsPresent = true;
    for (const name of ["frameGeometryChanged", "hiddenChanged", "fullScreenChanged", "opacityChanged"]) {
        if (w[name]) w[name].connect(reportCover);
    }
    for (const name of ["desktopFileNameChanged", "windowClassChanged", "minimizedChanged",
        "activitiesChanged", "desktopsChanged", "skipTaskbarChanged", "closeableChanged",
        "modalChanged", "transientChanged"]) {
        if (w[name]) w[name].connect(reportFocus);
    }
}
for (const w of workspace.windowList()) watch(w);
workspace.windowAdded.connect(w => { watch(w); reportFocus(); });
workspace.windowRemoved.connect(reportFocus);
workspace.currentActivityChanged.connect(reportFocus);
workspace.windowActivated.connect(reportFocus);
workspace.screensChanged.connect(reportFocus);
workspace.desktopsChanged.connect(reportFocus);
workspace.currentDesktopChanged.connect(reportFocus);
reportFocus();
