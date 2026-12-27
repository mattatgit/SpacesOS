// Execute the menu's resolver and actual one-shot KWin script without a desktop.
const fs = require("node:fs");
const vm = require("node:vm");
const assert = require("node:assert/strict");
const source = name => fs.readFileSync(__dirname + "/" + name + ".js", "utf8");
const home = {id:"home"};
const panel = {name:"panel"};
const closed = [], raised = [];
const client = {managed:true, normalWindow:true, pid:8, desktopFileName:"editor", resourceClass:"Editor",
    desktops:[home], activities:[], internalId:"original", closeable:true, minimized:true,
    closeWindow() { closed.push(this.internalId); }};
let group = [client];
const workspace = {screens:[panel], currentDesktop:home, desktops:[home], currentActivity:"work",
    windowList:() => group, get stackingOrder() { return group; }, raiseWindow(w) { raised.push(w.internalId); }};
let reply;
const context = vm.createContext({workspace, HOME_ID:home.id, PANEL_NAME:panel.name,
    destination:":test", callDBus(...args) { reply = args.at(-1); }});
const run = code => vm.runInContext(code, context);
run(source("home_windows"));
run(source("../../dock/WindowIdentity"));
function select(id, entries) {
    const catalogue = context.catalogue(entries, "/test");
    const windows = context.homeWindows().map(w => context.identify(w, catalogue));
    // Match the wire boundary. No live references to the menu's selection.
    return JSON.parse(JSON.stringify({selected:context.target(windows, id), catalogue}));
}
const snapshot = select("editor", [{id:"editor"}]);
context.request = ["front", snapshot];
run(source("window_action"));
assert.equal(reply, "requested");
assert.equal(workspace.activeWindow, client);
assert.equal(client.minimized, false);
assert.deepEqual(raised, ["original"]);
function refuse() {
    assert.equal(context.perform("quit", snapshot), false);
}
for (const changes of [{pid:10},{internalId:"replacement"},{desktopFileName:"other"},
    {resourceClass:"other"},{activities:["other"]},{closeable:false},{desktops:[]},
    {skipTaskbar:true},{deleted:true},{modal:true},{transient:true},{managed:false}]) {
    group = [{...client,...changes}];
    refuse();
}
group = [client, {modal:true,transientFor:client}];
refuse();
group = [client, {...client,internalId:"second"}];
refuse();
assert.equal(context.perform("front", snapshot), false);
assert.deepEqual(raised, ["original"]);
group = [client];
workspace.currentActivity = "elsewhere";
refuse();
workspace.currentActivity = "work";
workspace.screens = [{name:"different"}];
refuse();
workspace.screens = [panel];
workspace.desktops.push({id:"other"});
refuse();
workspace.desktops.pop();
workspace.currentDesktop = {id:"other"};
refuse();
workspace.currentDesktop = home;
assert.deepEqual(closed, []);
assert.equal(context.perform("quit", snapshot), true);
assert.deepEqual(closed, ["original"]);
console.log("PASS exact identity, Home, output, activity, stale window, modal and normal close");

// A second Console can appear after the menu recheck. Keep the first
// window on top too, so an ordering change alone cannot make this pass.
closed.length = 0;
const id = "org.gnome.Console";
const apps = [{id, wmClass:"kgx"}, {id:"other"}];
const first = {...client, desktopFileName:id, resourceClass:""};
group = [first];
const pending = select(id, apps);
assert.equal(pending.selected.closeable, true);
for (const [desktopFileName, resourceClass] of [
    ["", id], [id, ""], ["", "KGX"], ["", id + ".desktop"], ["other", id], ["", ""]
]) {
    const second = {...client, internalId:"second", pid:desktopFileName || resourceClass ? 11 : first.pid,
        desktopFileName, resourceClass};
    for (const order of [[first, second], [second, first]]) {
        group = order;
        assert.equal(select(id, apps).selected.closeable, false);
        assert.equal(context.perform("quit", pending), false);
    }
}
assert.deepEqual(closed, []);
console.log("PASS pending Quit refused for late, split, aliased and conflicting identities");

// An unmapped class shared by two separately identified apps grants
// neither application ownership of the other, regardless of stacking.
const a = {...client, internalId:"a", desktopFileName:"app.a", resourceClass:"Runtime"};
const b = {...client, internalId:"b", pid:9, desktopFileName:"app.b", resourceClass:"Runtime"};
group = [a, b];
workspace.activeWindow = b;
const selectedA = select("app.a", [{id:"app.a"}, {id:"app.b"}]);
assert.equal(selectedA.selected.closeable, true);
assert.equal(context.perform("front", selectedA), true);
assert.equal(workspace.activeWindow, a);
assert.deepEqual(raised, ["original", "a"]);
assert.equal(context.perform("quit", selectedA), true);
assert.deepEqual(closed, ["a"]);
console.log("PASS distinct desktop IDs sharing an unmapped class activate and close only the chosen app");

// The packaged single-Home guard also sees unrelated applications. Only a
// Notes client resize across the title-only boundary can re-anchor a frame.
{
    let attach;
    const noop = {connect() {}};
    vm.runInNewContext(source("home"), {workspace: {
        screens:[panel], currentDesktop:home, desktops:[home], screensChanged:noop,
        currentDesktopChanged:noop, desktopsChanged:noop,
        windowAdded:{connect(cb) { attach = cb; }}
    }});
    const notes = {normalWindow:true, resourceClass:"org.spacesos.Notes",
        x:60, y:130, width:480, height:360};
    function watch(fields) {
        const doc = {...notes, ...fields, frameGeometryChanged:{connect(cb) { doc.changed = cb; }}};
        attach(doc);
        return doc;
    }
    assert.equal(watch({resourceClass:"Other"}).changed, undefined);
    assert.equal(watch({transient:true}).changed, undefined);
    const doc = watch({});
    doc.y = 290;
    doc.height = 41;
    doc.changed();
    assert.equal(doc.frameGeometry.y, 130);
    doc.y = 215;
    doc.changed();
    doc.y = 55;
    doc.height = 360;
    doc.changed();
    assert.equal(doc.frameGeometry.y, 215);
    for (const fields of [{resize:true}, {fullScreen:true}, {}]) {
        const other = watch(fields);
        other.height = 41;
        if (!fields.resize && !fields.fullScreen) other.width = 390;
        other.changed();
        assert.equal(other.frameGeometry, undefined);
    }
    console.log("PASS only Notes Fold and Unfold retain the last top edge");
}
