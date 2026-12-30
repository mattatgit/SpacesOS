import QtQuick
import Quickshell
import Quickshell.Io
import "PersonalTools.js" as Tools

Process {
    id: catalogue
    required property DesktopState desktop
    readonly property bool studies: desktop.kwin && !desktop.kwinLogin
    // Launch keys for the private adapter, never desktop files on the host.
    readonly property var examples: [
        { id:"org.spacesos.Notes", name:"Notes", icon:"text-x-generic", categories:["TextEditor"] },
        { id:"terminal", name:"Terminal study", icon:"text-x-script", categories:["Utility"] },
        { id:"colour", name:"Colour study", icon:"image-x-generic", categories:["Graphics"] }
    ]
    readonly property var defaults: studies ? examples.map(e => e.id) : Tools.homeDefaults(installed, desktop.loginSession)
    property var snapshot: studies ? { entries: examples, revision: "studies-1" } : { entries: [], revision: "" }
    readonly property var installed: desktop.personal
        ? Tools.installed(snapshot.entries, desktop.loginSession) : []
    // Home defaults are local to this user. An explicit empty order is valid.
    readonly property var pinOrder: desktop.arlo.pins
    function publish(): void {
        if (!desktop.independent || !desktop.personal || !desktop.arlo?.online) return;
        desktop.arlo.send("catalogue", {generation: snapshot.revision,
            entries: installed.map(app => ({id: app.id, name: app.name})),
            defaults: defaults});
    }
    onSnapshotChanged: Qt.callLater(publish)
    readonly property Connections serviceEvents: Connections {
        target: catalogue.desktop.arlo
        function onContextReady(): void { Qt.callLater(catalogue.publish); }
    }
    readonly property var pins: desktop.personal ? Tools.pins(installed,
        pinOrder ?? defaults, desktop.loginSession) : []
    readonly property var items: Tools.withRunning(pins, installed, id => desktop.hasWindow(id))
    readonly property bool ready: !!snapshot.revision
    command: ["gjs", Quickshell.shellPath("../session/catalogue.js")]
    stdinEnabled: true
    running: !studies && desktop.personal && desktop.initialized
    function retry(): void {
        if (!studies && desktop.personal && !running) running = Qt.binding(() => desktop.personal && desktop.initialized);
    }
    function commit(token, id, remove, before) {
        if (!desktop.personal || !ready || !desktop.arlo.online || token !== editToken
            || !installed.some(a => a.id === id)) return;
        desktop.arlo.send("pin", {generation: snapshot.revision, revision: desktop.arlo.pinRevision,
            app: id, edit: remove ? "remove" : "place", before});
        desktop.managerMode = "";
        desktop.toolsOpen = true;
    }
    readonly property string editToken: snapshot.revision + "/" + desktop.arlo.epoch + "/" + desktop.arlo.pinRevision
    function undo(): void {
        if (desktop.personal && ready && desktop.arlo.pinUndo)
            desktop.arlo.send("undoPin", {generation: snapshot.revision, revision: desktop.arlo.pinRevision});
    }
    function launch(id: string): void {
        if (!running || !desktop.personal || !ready || !installed.some(a => a.id === id)) return;
        if (desktop.launches.pending(id) && !desktop.runningMark(id)) return;
        const ticket = desktop.launches.begin(id, "catalogue");
        write(JSON.stringify({id, revision: snapshot.revision, ticket}) + "\n");
    }
    stdout: SplitParser {
        onRead: line => {
            const data = JSON.parse(line);
            if (data.failed) {
                catalogue.desktop.launches.finish(data.ticket ?? 0);
                if (catalogue.desktop.personal) catalogue.desktop.launchFailed();
            } else if (catalogue.desktop.personal) catalogue.snapshot = data;
        }
    }
    onExited: {
        desktop.launches.clear("catalogue");
        snapshot = { entries: [], revision: "" };
        if (desktop.personal) desktop.launchFailed();
    }
}
