// Read-only script for a single Home. Never request activation or inspect
// document titles. A popup belongs to its existing top-level window.
const home = workspace.currentDesktop;
function reportFocus() {
    const confirmed = workspace.screens.length === 1 && workspace.desktops.length === 1
        && workspace.currentDesktop === home;
    let w = confirmed ? workspace.activeWindow : null;
    if (w && (w.dialog || w.popupWindow) && w.transientFor) w = w.transientFor;
    if (w && (!w.normalWindow || w.deleted || w.minimized)) w = null;
    callDBus(FOCUS_DESTINATION, "/Focus", "org.spacesos.Focus", "Observe",
        confirmed, w ? String(w.desktopFileName || "") : "", w ? String(w.resourceClass || "") : "");
}
workspace.windowActivated.connect(reportFocus);
workspace.screensChanged.connect(reportFocus);
workspace.desktopsChanged.connect(reportFocus);
workspace.currentDesktopChanged.connect(reportFocus);
reportFocus();
