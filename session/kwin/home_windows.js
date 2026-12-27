// Shared by the observer and the one-shot window check. No captions,
// documents, switcher labels or inferred cross-desktop ownership.
function confirmedHome() {
    return workspace.screens.length === 1 && workspace.screens[0].name === PANEL_NAME
        && workspace.desktops.length === 1 && workspace.currentDesktop.id === HOME_ID;
}
function homeWindows(snapshot) {
    if (!confirmedHome()) return [];
    const all = snapshot ?? workspace.windowList();
    // Stacking order runs from bottom to top. Restrict it to live clients.
    const stacking = workspace.stackingOrder;
    return all.filter(w => w.managed && w.normalWindow && !w.deleted && !w.popupWindow && !w.dialog
        && !w.modal && !w.transient && !w.skipTaskbar && !w.specialWindow
        && w.pid > 0 && w.desktops.length === 1 && w.desktops[0] === workspace.currentDesktop
        && (!w.activities.length || w.activities.includes(workspace.currentActivity)))
        .sort((a, b) => Number(a.minimized) - Number(b.minimized)
            || stacking.indexOf(b) - stacking.indexOf(a))
        .map(w => ({
            id: String(w.internalId), pid: w.pid, activity: workspace.currentActivity,
            desktop: String(w.desktopFileName || ""), app: String(w.resourceClass || ""),
            closeable: w.closeable,
            blocked: all.some(d => !d.deleted && (d.dialog || d.modal)
                && (d.transientFor === w || d.pid === w.pid))
        }));
}
