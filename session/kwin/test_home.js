// Exercise the actual KWin snapshot and one-shot dispatch without a desktop.
const fs = require("node:fs");
const vm = require("node:vm");
const assert = require("node:assert/strict");
const source = name => fs.readFileSync(__dirname + "/" + name + ".js", "utf8");
const home = {id:"home"};
const panel = {name:"panel"};
let closed = 0;
const client = {managed:true, normalWindow:true, pid:8, desktopFileName:"editor", resourceClass:"Editor",
    desktops:[home], activities:[], internalId:"original", closeable:true, minimized:true,
    closeWindow() { closed++; }};
let group = [client];
const workspace = {screens:[panel], currentDesktop:home, desktops:[home], currentActivity:"work",
    windowList:() => group, get stackingOrder() { return group; }, raiseWindow() {}};
let reply;
const context = vm.createContext({workspace, HOME_ID:home.id, PANEL_NAME:panel.name,
    destination:":test", callDBus(...args) { reply = args.at(-1); }});
const run = code => vm.runInContext(code, context);
run(source("home_windows"));
const snapshot = run("homeWindows()[0]");
assert.equal(snapshot.id, client.internalId);
context.request = ["front", snapshot];
run(source("window_action"));
assert.equal(reply, "requested");
assert.equal(workspace.activeWindow, client);
assert.equal(client.minimized, false);
function close(expected) {
    assert.equal(run('perform("quit",request[1])'), expected);
}
for (const changes of [{pid:10},{internalId:"replacement"},{desktopFileName:"other"},
    {resourceClass:"other"},{activities:["other"]},{closeable:false},{desktops:[]},
    {skipTaskbar:true},{deleted:true},{modal:true},{transient:true},{managed:false}]) {
    group = [{...client,...changes}];
    close(false);
}
group = [client, {modal:true,transientFor:client}];
close(false);
group = [client, {...client,internalId:"second"}];
close(false);
group = [client];
workspace.screens = [{name:"different"}];
close(false);
workspace.screens = [panel];
workspace.desktops.push({id:"other"});
close(false);
workspace.desktops.pop();
workspace.currentDesktop = {id:"other"};
close(false);
workspace.currentDesktop = home;
assert.equal(closed, 0);
close(true);
assert.equal(closed, 1);
console.log("PASS exact identity, Home, output, activity, stale window, modal and normal close");
