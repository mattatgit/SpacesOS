// Runs in the private KWin process. Desktop IDs and launch records survive
// loss of the QML adapter. Never reconstruct ownership from a caption.
const bus = "org.spacesos.Candidate";
const keys = ["home", "ithos", "overview"];
const names = ["Home", "Ithos Studio", "Overview"];
while (workspace.desktops.length < 3) {
    const i = workspace.desktops.length;
    workspace.createDesktop(i, names[i]);
}
const ids = workspace.desktops.slice(0, 3).map(d => d.id);
const launches = {};
let shellPid = -1;
const owned = {};
const lastFocused = {};
function restoreFocus() {
    const key = here();
    if (!key || background || active()) return;
    const win = windows().find(w => id(w) === lastFocused[key] && !w.minimized && describe(w).space === key);
    if (win) workspace.activeWindow = win;
}
const restore = new QTimer();
restore.singleShot = true;
restore.interval = 35;
restore.timeout.connect(restoreFocus);
let background = false;
let sequence = 0;
function here() {
    // There is no per-output privacy policy in this prototype.
    if (workspace.screens.length !== 1) return "";
    return keys[ids.indexOf(workspace.currentDesktop.id)] || "";
}
function desktop(key) {
    return workspace.desktops.find(d => d.id === ids[keys.indexOf(key)]);
}
function id(w) { return String(w.internalId); }
function correct(w, entry) {
    const target = desktop(entry.space);
    if (!target) { w.minimized = true; return; }
    if (w.desktops.length !== 1 || w.desktops[0].id !== target.id)
        w.desktops = [target];
}
function windows() {
    return workspace.windowList().filter(w => w.normalWindow && !w.deleted);
}
function describe(w) {
    const entry = owned[id(w)];
    const space = entry && w.desktops.length === 1 && w.desktops[0].id === ids[keys.indexOf(entry.space)]
        ? entry.space : "";
    return {id:id(w), pid:w.pid, space, app:entry ? entry.app : "", minimized:w.minimized,
        geometry:[w.x,w.y,w.width,w.height], desktop:w.desktops.length === 1 ? w.desktops[0].id : ""};
}
function active() {
    const w = workspace.activeWindow;
    if (background || !w || !w.normalWindow || w.minimized || !here()) return "";
    return describe(w).space === here() ? id(w) : "";
}
function report(ack) {
    const data = {space:here(), desktop:workspace.currentDesktop.id, focused:active(),
        windows:windows().filter(w => owned[id(w)]).map(describe), ack:ack || "", serial:++sequence};
    callDBus(bus, "/Candidate", bus, "Report", JSON.stringify(data));
}
function watch(w) {
    if (!w.normalWindow) return;
    // Only the editor is a normal, desktop-bound shell toplevel. Layer
    // surfaces have no desktop membership. Never identify it by its text.
    const editor = w.pid === shellPid && w.desktops.length === 1 && !w.popupWindow;
    const entry = editor ? {space:"home", app:"Materials"} : launches[w.pid];
    if (entry) {
        owned[id(w)] = entry;
        if (entry.space !== here()) restore.start();
        else lastFocused[entry.space] = id(w);
        correct(w,entry);
        if (editor) w.frameGeometry = {x:12, y:58, width:w.width, height:w.height};
        // KWin centres a client-initiated resize. Anchor the Notes title
        // when it crosses the collapsed-height boundary in either direction.
        if (entry.app === "org.spacesos.Notes") {
            let top = w.y, folded = w.height < 60;
            w.frameGeometryChanged.connect(() => {
                if (!w.resize && folded !== (w.height < 60)) {
                    folded = !folded;
                    w.frameGeometry = {x:w.x, y:top, width:w.width, height:w.height};
                    report();
                }
                top = w.y;
            });
        }
        w.desktopsChanged.connect(() => { correct(w,entry); report(); });
    }
    w.minimizedChanged.connect(() => report());
    w.moveResizedChanged.connect(() => report());
    report();
}
workspace.windowAdded.connect(watch);
workspace.windowRemoved.connect(w => {
    if (owned[id(w)]) delete launches[w.pid];
    delete owned[id(w)];
    report();
});
workspace.windowActivated.connect(w => {
    if (w) background = false;
    if (active()) lastFocused[here()] = active();
    report();
});
workspace.currentDesktopChanged.connect(() => {
    background = false;
    if (!active()) restore.start();
    report();
});
workspace.desktopsChanged.connect(() => report());
workspace.screensChanged.connect(() => report());
windows().forEach(watch);

function execute(cmd) {
    const w = windows().find(w => id(w) === cmd.id);
    if (cmd.op === "shell") shellPid = cmd.pid;
    if (cmd.op === "switch" && desktop(cmd.space)) workspace.currentDesktop = desktop(cmd.space);
    if (cmd.op === "register" && desktop(cmd.space)) launches[cmd.pid] = {space:cmd.space,app:cmd.app};
    if (cmd.op === "forget") delete launches[cmd.pid];
    if (cmd.op === "background") { background = true; workspace.activeWindow = null; }
    if (w && owned[id(w)] && describe(w).space === here()) {
        if (cmd.op === "activate") {
            background = false;
            w.minimized = false;
            workspace.activeWindow = w;
            workspace.raiseWindow(w);
        }
        if (cmd.op === "verify" && active() === cmd.id) { report(cmd.token); return; }
        if (cmd.op === "close") w.closeWindow();
        if (cmd.op === "minimize") w.minimized = true;
        if (cmd.op === "moveTest") w.desktops = [desktop(cmd.space)];
        if (cmd.op === "place") w.frameGeometry = cmd.rect;
    }
    report(cmd.op === "verify" ? "" : cmd.token);
}
// A blocking request on the bus is asynchronous to KWin's render loop.
// Renew it after adapter loss even if the previous call never returned.
let ticket = 0, since = 0;
function next() {
    const generation = ++ticket;
    since = Date.now();
    callDBus(bus, "/Candidate", bus, "Next", value => {
        if (generation !== ticket || !value) return;
        execute(JSON.parse(value));
        next();
    });
}
const watchdog = new QTimer();
watchdog.interval = 1000;
watchdog.timeout.connect(() => { if (Date.now() - since > 2200) next(); });
watchdog.start();
report();
next();
