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

// A Wayland client can request a new size but cannot choose its origin.
// KWin centres a client resize. Keep the top edge for the Notes WindowShade
// transition only, just as the registered Notes bridge does in the candidate.
workspace.windowAdded.connect(w => {
    if (!w.normalWindow || w.transient || String(w.resourceClass) !== "org.spacesos.Notes") return;
    const bar = h => h >= 40 && h <= 42; // 40 px + GTK's minimum content allocation
    let top = w.y, height = w.height, width = w.width;
    w.frameGeometryChanged.connect(() => {
        const anchor = !w.resize && !w.fullScreen && w.width === width
            && bar(w.height) !== bar(height) && Math.max(w.height, height) >= 60;
        height = w.height;
        width = w.width;
        if (anchor) w.frameGeometry = {x:w.x, y:top, width, height};
        top = w.y;
    });
});
