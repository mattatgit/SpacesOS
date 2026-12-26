// Runs in the private KWin process. Desktop IDs and launch records survive
// loss of the QML adapter. Never reconstruct ownership from a caption.
const bus = "org.spacesos.Candidate";
const keys = ["home", "ithos", "overview"];
const names = ["Home", "Ithos Studio", "Overview"];
while (workspace.desktops.length < 3) {
    const i = workspace.desktops.length;
    workspace.createDesktop(i, names[i]);
}
const originals = workspace.desktops.slice(0, 3);
const ids = originals.map(d => d.id);
const launches = {};
let shellPid = -1;
let inspectLayers = false;
const owned = {};
const lastFocused = {};
// Never derive a fresh target from whatever happens to be active at timeout.
let scheduled = null;
function deferRestore() {
    const space = here();
    const target = windows().find(w => id(w) === lastFocused[space]);
    scheduled = null;
    if (!space || !target || background || workspace.activeWindow || target.minimized) return;
    scheduled = {space, desktop:workspace.currentDesktop, target};
    restore.start();
}
function restoreFocus() {
    const job = scheduled;
    scheduled = null;
    if (!job || background || workspace.activeWindow || here() !== job.space
        || workspace.currentDesktop !== job.desktop || !windows().includes(job.target)) return;
    const win = job.target;
    const info = describe(win);
    if (info.space === job.space && !info.ambiguous && !win.minimized
        && !win.dialog && !win.popupWindow && lastFocused[job.space] === id(win))
        workspace.activeWindow = win;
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
    const key = keys[ids.indexOf(workspace.currentDesktop.id)];
    return key && desktop(key) === workspace.currentDesktop ? key : "";
}
function desktop(key) {
    const i = keys.indexOf(key);
    if (i < 0 || !ids[i] || ids.lastIndexOf(ids[i]) !== i) return null;
    const matches = workspace.desktops.filter(d => d.id === ids[i]);
    return matches.length === 1 && matches[0] === originals[i] ? matches[0] : null;
}
function id(w) { return String(w.internalId); }
// Keep the window alive. Never substitute a same-named desktop or let
// activation, unminimise or KWin's own desktop migration expose the window.
function correct(w, entry) {
    if (entry.correcting || w.deleted) return;
    entry.correcting = true;
    try {
        const target = desktop(entry.space);
        if (!target || entry.retired || entry.pending) {
            if (!entry.hidden) {
                entry.flags = [w.skipSwitcher, w.skipPager, w.skipTaskbar];
                entry.hidden = true;
            }
            w.skipSwitcher = w.skipPager = w.skipTaskbar = true;
            if (!w.minimized) w.minimized = true;
            if (workspace.activeWindow === w) workspace.activeWindow = null;
            deferRestore();
            return;
        }
        if (w.desktops.length !== 1 || w.desktops[0] !== target) w.desktops = [target];
        if (entry.hidden) {
            entry.hidden = false;
            w.skipSwitcher = entry.flags[0];
            w.skipPager = entry.flags[1];
            w.skipTaskbar = entry.flags[2];
        }
    } finally {
        entry.correcting = false;
    }
}
function reconcile() {
    for (const w of windows()) if (owned[id(w)]) correct(w, owned[id(w)]);
}
function windows() {
    return workspace.windowList().filter(w => w.normalWindow && !w.deleted);
}
function describe(w) {
    const entry = owned[id(w)];
    const space = entry && !entry.hidden && !entry.pending && !entry.retired && w.desktops.length === 1 && w.desktops[0] === desktop(entry.space)
        ? entry.space : "";
    return {id:id(w), pid:w.pid, space, app:space ? entry.app : "", minimized:w.minimized, fullscreen:!!w.fullScreen,
        transient:!!(entry && entry.parent),
        ambiguous:!!(entry && (entry.parent || (entry.instance && entry.instance.multiple))),
        geometry:[w.x,w.y,w.width,w.height], desktop:w.desktops.length === 1 ? w.desktops[0].id : ""};
}
function active() {
    const w = workspace.activeWindow;
    if (background || !w || !w.normalWindow || !owned[id(w)] || w.minimized || !here()) return "";
    return describe(w).space === here() ? id(w) : "";
}
function report(ack, registered) {
    const data = {space:here(), desktop:workspace.currentDesktop.id, focused:active(),
        windows:windows().filter(w => owned[id(w)]).map(describe),
        instances:Object.keys(launches).map(pid => launches[pid]),
        pending:windows().filter(w => owned[id(w)] && owned[id(w)].pending)
            .map(w => ({id:id(w), pid:w.pid, token:owned[id(w)].instance.token})),
        registered:registered || null, ack:ack || "", serial:++sequence};
    if (inspectLayers) data.layers = workspace.windowList().filter(w =>
        w.pid === shellPid && !w.deleted && !w.desktops.length).map(w => [w.width, w.height]);
    callDBus(bus, "/Candidate", bus, "Report", JSON.stringify(data));
}
function watch(w) {
    if (w.dialog || w.popupWindow || w.normalWindow) scheduled = null;
    if (!w.normalWindow) return;
    // Only the editor is a normal, desktop-bound shell toplevel. Layer
    // surfaces have no desktop membership. Never identify it by its text.
    const editor = w.pid === shellPid && w.desktops.length === 1 && !w.popupWindow;
    const instance = launches[w.pid];
    const entry = editor ? {space:"home", app:"Materials"} : instance ? {instance, space:instance.space, app:instance.app, pending:true} : null;
    // A transient belonging to an admitted document is never a new
    // document or a menu owner. Do not poison its parent after dismissal.
    const parent = w.transientFor && owned[id(w.transientFor)];
    if (instance && parent && parent.instance === instance && !parent.pending && !parent.retired) {
        entry.parent = id(w.transientFor);
    } else if (instance) {
        if (instance.first && instance.first !== id(w)) instance.multiple = true;
        else instance.first = id(w);
    }
    if (entry) {
        owned[id(w)] = entry;

        correct(w,entry);
        if (editor) w.frameGeometry = {x:12, y:58, width:w.width, height:w.height};
        // KWin centres a client-initiated resize. Anchor the Notes title
        // when it crosses the collapsed-height boundary in either direction.
        if (!entry.parent && entry.app === "org.spacesos.Notes") {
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
    w.minimizedChanged.connect(() => { if (entry) correct(w, entry); report(); });
    if (w.fullScreenChanged) w.fullScreenChanged.connect(() => report());
    w.moveResizedChanged.connect(() => report());
    report();
}
workspace.windowAdded.connect(watch);
workspace.windowRemoved.connect(w => {
    // Instance lifetime is independent of any individual document.
    delete owned[id(w)];
    report();
});
workspace.windowActivated.connect(w => {
    scheduled = null;
    if (w && owned[id(w)]) correct(w, owned[id(w)]);
    if (w && workspace.activeWindow === w) background = false;
    if (active()) lastFocused[here()] = active();
    report();
});
workspace.currentDesktopChanged.connect(() => {
    background = false;
    deferRestore();
    report();
});
workspace.desktopsChanged.connect(() => { scheduled = null; reconcile(); report(); });
workspace.screensChanged.connect(() => { scheduled = null; report(); });
windows().forEach(watch);

function execute(cmd) {
    if (["background","switch","activate","close","minimize","closeFocused","register"].includes(cmd.op))
        scheduled = null;
    const w = windows().find(w => id(w) === cmd.id);
    if (cmd.op === "shell") {
        shellPid = cmd.pid;
        inspectLayers = !!cmd.inspectLayers;
    }
    if (cmd.op === "switch" && desktop(cmd.space)) workspace.currentDesktop = desktop(cmd.space);
    if (cmd.op === "register") {
        const target = desktop(cmd.space);
        const ok = target && target.id === cmd.desktop && workspace.screens.length === 1
            && cmd.token && cmd.pid > 0 && !launches[cmd.pid];
        if (ok) launches[cmd.pid] = {space:cmd.space, desktop:cmd.desktop,
            pid:cmd.pid, token:cmd.token, app:cmd.app};
        report(cmd.token, ok ? launches[cmd.pid] : null);
        return;
    }
    const instance = launches[cmd.pid];
    if (cmd.op === "forget" && instance && instance.token === cmd.instance) {
        delete launches[cmd.pid];
        for (const entry of Object.values(owned)) {
            if (entry.instance === instance) {
                entry.retired = true;
                entry.pending = false;
            }
        }
        reconcile();
    }
    if (cmd.op === "admit" && w && instance && instance.token === cmd.instance
            && owned[cmd.id] && owned[cmd.id].instance === instance && owned[cmd.id].pending) {
        const entry = owned[cmd.id];
        entry.pending = false;
        correct(w, entry);
        if (!entry.hidden) {
            w.minimized = false;
            lastFocused[entry.space] = cmd.id;
            if (here() === entry.space) workspace.activeWindow = w;
            else deferRestore();
        }
    }
    if (cmd.op === "background") { background = true; workspace.activeWindow = null; }
    if (w && here() && owned[id(w)] && describe(w).space === here()) {
        if (cmd.op === "returnFocus") {
            const current = workspace.activeWindow;
            // A layer-shell dock can report normalWindow on KWin. A managed
            // editor is owned, a layer surface is not. Never take a dialog.
            const layer = current && current.pid === shellPid && !owned[id(current)]
                && !current.dialog && !current.popupWindow;
            if (!background && (!current || layer) && !w.minimized && !describe(w).ambiguous
                && lastFocused[here()] === cmd.id) workspace.activeWindow = w;
        }
        if (cmd.op === "activate") {
            background = false;
            w.minimized = false;
            workspace.activeWindow = w;
            workspace.raiseWindow(w);
        }
        if (cmd.op === "verify" && active() === cmd.id) { report(cmd.token); return; }
        if (cmd.op === "close" || (cmd.op === "closeFocused" && active() === cmd.id)) w.closeWindow();
        if (cmd.op === "restoreFullscreen" && active() === cmd.id && w.fullScreen) w.fullScreen = false;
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
