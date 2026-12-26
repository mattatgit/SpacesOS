// A single real Home. No candidate registration protocol, desktop creation,
// title matching, cross-desktop moves or close operations in this script.
const original = workspace.currentDesktop;
function cover() {
    callDBus("org.freedesktop.ScreenSaver", "/ScreenSaver",
             "org.freedesktop.ScreenSaver", "Lock");
}
function checkHome() {
    if (workspace.desktops.length !== 1 || original !== workspace.currentDesktop) cover();
}
workspace.screensChanged.connect(cover);
workspace.currentDesktopChanged.connect(checkHome);
workspace.desktopsChanged.connect(checkHome);
checkHome();
if (workspace.screens.length !== 1) cover();
