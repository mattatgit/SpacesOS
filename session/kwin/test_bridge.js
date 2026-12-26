// Execute the real script against synchronous compositor signals.
const assert = require("node:assert/strict");
const vm = require("node:vm");
function signal() {
    const slots = [];
    return {connect: f => slots.push(f), emit: (...args) => slots.forEach(f => f(...args))};
}
const [home, shared, overview] = ["Home","Ithos Studio","Overview"].map((name,i) => ({id:"uuid"+i,name}));
let state;
const clients = [];
const workspace = {
    desktops:[home, shared, overview], currentDesktop:shared, screens:[{}],
    windowAdded:signal(), windowRemoved:signal(), windowActivated:signal(),
    currentDesktopChanged:signal(), desktopsChanged:signal(), screensChanged:signal(),
    windowList:() => clients, raiseWindow() {}
};
const timers = [];
const env = vm.createContext({
    workspace,
    QTimer:class { constructor() { this.timeout = signal(); timers.push(this); } start() { this.armed = true; } },
    callDBus(bus,path,iface,op,json) { if (op === "Report") state = JSON.parse(json); }
});
vm.runInContext(require("fs").readFileSync(__dirname+"/bridge.js","utf8"), env);
const command = (op, args={}) => env.execute({op,...args});
const registration = {token:"one",pid:42,app:"test",space:"home",desktop:home.id};
function desktops(list) {
    workspace.desktops = list;
    workspace.desktopsChanged.emit();
}
function add(internalId, instance="one", transientFor=null) {
    const w = {internalId, transientFor, pid:42, normalWindow:true, desktops:[shared], minimized:false,
        minimizedChanged:signal(), desktopsChanged:signal(), moveResizedChanged:signal()};
    clients.push(w);
    workspace.windowAdded.emit(w);
    assert(w.minimized);
    command("admit",{id:internalId,pid:42,instance});
    return w;
}
function inaccessible(w) {
    w.minimized = false;
    w.minimizedChanged.emit();
    assert(w.minimized);
    w.minimized = false;
    workspace.activeWindow = w;
    workspace.windowActivated.emit(w);
    assert(w.minimized && w.skipSwitcher && !workspace.activeWindow);
    command("activate",{id:w.internalId});
    assert(w.minimized && !state.focused);
    assert(!state.windows.some(x => x.id === w.internalId && x.space));
}
for (const list of [[shared], [{...home},shared], [home,{...home},shared], [{id:"other",name:"Home"},shared]]) {
    desktops(list);
    command("register", registration);
    assert(!state.registered && !state.instances.length);
}
desktops([home,shared,overview]);
command("register",registration);
assert.deepEqual(state.registered,registration);
desktops([shared,overview]);
const first = add("first");
inaccessible(first);
desktops([{name:"Home",id:"other"},shared]);
inaccessible(first);
desktops([home,shared,overview]);
assert.equal(first.desktops[0],home);
workspace.currentDesktop = home;
command("activate",{id:"first"});
const dialog = add("dialog", "one", first);
assert(state.windows.find(w => w.id === "dialog").transient);
assert(!state.windows.find(w => w.id === "first").ambiguous);
clients.splice(clients.indexOf(dialog),1);
workspace.windowRemoved.emit(dialog);
command("activate",{id:"first"});
assert(!state.windows[0].ambiguous);
workspace.windowActivated.emit(first);
command("shell",{pid:100});
workspace.activeWindow = {pid:100, normalWindow:true, dialog:true};
command("returnFocus", {id:"first"});
assert(workspace.activeWindow.dialog);
workspace.activeWindow = {pid:100, normalWindow:true};
command("returnFocus", {id:"first"});
assert.equal(workspace.activeWindow, first);
const timer = timers.find(t => t.interval === 35);
function pendingRestore() {
    workspace.activeWindow = first;
    workspace.windowActivated.emit(first);
    workspace.activeWindow = null;
    workspace.currentDesktopChanged.emit();
    assert(timer.armed && timer.singleShot);
    timer.armed = false;
}
for (const visitor of [{dialog:true},{popupWindow:true},{normalWindow:true}]) {
    pendingRestore();
    workspace.activeWindow = visitor;
    timer.timeout.emit();
    assert.equal(workspace.activeWindow, visitor);
    pendingRestore();
    workspace.windowActivated.emit(visitor);
    workspace.windowActivated.emit(null);
    timer.timeout.emit();
    assert.equal(workspace.activeWindow, null);
}
pendingRestore();
workspace.windowAdded.emit({popupWindow:true});
timer.timeout.emit();
assert.equal(workspace.activeWindow,null);
pendingRestore();
command("background");
timer.timeout.emit();
assert.equal(workspace.activeWindow,null);
pendingRestore();
workspace.currentDesktop = shared;
timer.timeout.emit();
assert.equal(workspace.activeWindow,null);
workspace.currentDesktop = home;
pendingRestore();
first.minimized = true;
timer.timeout.emit();
assert.equal(workspace.activeWindow,null);
first.minimized = false;
pendingRestore();
timer.timeout.emit();
assert.equal(workspace.activeWindow,first);
const second = add("second");
assert.equal(state.focused,"second");
assert(state.windows.every(w => w.ambiguous && w.space==="home"));
clients.splice(0,1);
workspace.windowRemoved.emit(first);
workspace.currentDesktop = shared;
const focus = workspace.activeWindow = {internalId:"other",normalWindow:false};
const third = add("third");
assert.equal(workspace.activeWindow,focus);
assert.equal(third.desktops[0],home);
assert(state.windows.length === 2 && state.windows.every(w => w.space==="home" && w.ambiguous));
desktops([shared]);
inaccessible(second);
inaccessible(third);
command("forget",{pid:42,instance:"one"});
desktops([home,shared]);
command("register",{...registration,token:"two",space:"ithos",desktop:shared.id});
command("forget",{pid:42,instance:"one"});
assert.equal(state.instances[0].token,"two");
const reused = add("reused","one");
assert(reused.minimized);
command("admit",{id:"reused",pid:42,instance:"two"});
assert.equal(state.focused,"reused");
assert(second.minimized && third.minimized);
console.log("PASS desktop loss, identity replacement, multi-window placement, blocked restore, stale PID messages");
