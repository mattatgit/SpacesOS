// Always use a fresh Home snapshot and the exact selected window. No
// matching by caption, no forced termination and no retry on client refusal.
function perform(action, request) {
    const {selected, catalogue} = request;
    if (!selected || !selected.appId || !catalogue || !Array.isArray(catalogue.entries)) return false;
    if (!confirmedHome()) return false;
    const live = workspace.windowList();
    const windows = homeWindows(live).map(w => identify(w, catalogue));
    const current = target(windows, selected.appId);
    if (!current || current.id !== selected.id || current.pid !== selected.pid
            || current.activity !== selected.activity || current.desktop !== selected.desktop
            || current.app !== selected.app) return false;
    const w = live.find(win => String(win.internalId) === current.id);
    if (!w || w.deleted) return false;
    if (action === "front") {
        if (w.minimized) w.minimized = false;
        workspace.activeWindow = w;
        workspace.raiseWindow(w);
    } else if (action === "quit" && selected.closeable && current.closeable && w.closeable) {
        w.closeWindow();
    } else return false;
    return true;
}
callDBus(destination, "/SessionCheck", "org.spacesos.SessionCheck", "Report",
    perform(request[0], request[1]) ? "requested" : "blocked");
