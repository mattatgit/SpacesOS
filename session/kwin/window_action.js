// Always use a fresh Home snapshot and the exact selected window. No
// matching by caption, no forced termination and no retry on client refusal.
function perform(action, selected) {
    const candidates = homeWindows().filter(w =>
        (w.desktop && w.desktop === selected.desktop) || (w.app && w.app === selected.app));
    if (!candidates.length || candidates.some(w => w.blocked)) return false;
    if (action === "quit" && candidates.length !== 1) return false;
    const current = candidates[0];
    if (current.id !== selected.id || current.pid !== selected.pid
            || current.desktop !== selected.desktop || current.app !== selected.app) return false;
    const w = workspace.windowList().find(win => String(win.internalId) === current.id);
    if (!w || w.deleted) return false;
    if (action === "front") {
        if (w.minimized) w.minimized = false;
        workspace.activeWindow = w;
        workspace.raiseWindow(w);
    } else if (action === "quit" && selected.closeable && w.closeable) {
        w.closeWindow();
    } else return false;
    return true;
}
callDBus(destination, "/SessionCheck", "org.spacesos.SessionCheck", "Report",
    perform(request[0], request[1]) ? "requested" : "blocked");
