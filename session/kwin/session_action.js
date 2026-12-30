// One-shot KWin script, loaded only after the user confirms. Never close a
// dialog, dismiss a transient, kill a client or answer a save prompt.
const clients = workspace.windowList().filter(w => !w.deleted && !w.popupWindow
    && (w.normalWindow || w.dialog || w.modal));
let state = "empty";
if (clients.length) {
    state = "blocked";
    if (REQUEST_CLOSE && clients.every(w => w.normalWindow && w.closeable
            && !w.modal && !w.dialog && !w.transient)) {
        for (const w of clients) w.closeWindow();
        state = "closing";
    }
}
callDBus(REPORT_TO, "/SessionCheck", "org.spacesos.SessionCheck", "Report", state);
