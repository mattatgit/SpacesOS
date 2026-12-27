// Read-only script for a single Home. Never request activation or inspect
// document titles. A popup belongs to its existing top-level window.
let last = "";
function reportFocus() {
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
