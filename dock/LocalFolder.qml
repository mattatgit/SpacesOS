import QtQuick
import Quickshell
import Quickshell.Io
import Spaces.Transfer 1.0

// One shell-private session for both presentations. A view change invalidates
// old replies, including an outstanding drag offer or recursive search.
Process {
    id: files
    required property DesktopState desktop
    readonly property string context: desktop.filesAvailable ? desktop.navigation.activeSpace.id : ""
    readonly property bool showing: !!context && (desktop.sidebarOpen || desktop.managerMode === "files")
    property string section: "Overview"
    property string lastTab: "Recent"
    readonly property var collections: ["Recent", "Shared", "Favourites"]
    property string path: ""
    property string location: "home"
    readonly property string parentPath: path.split("/").slice(0, -1).join("/")
    property bool list: false
    property bool here: false
    property string query: ""
    readonly property bool searching: !!query.trim() || here
    property var snapshot: ({})
    property var results: []
    property var preview: null
    property string selected: ""
    property var positions: ({})
    property string message: ""
    property bool limited: false
    property int serial: 0
    property bool busy: false
    property bool awaiting: false
    property bool connected: false
    property var pointer: null
    property string offerToken: ""
    readonly property FileTransfer transfer: FileTransfer {}
    readonly property var favourites: snapshot.favourites ?? []
    readonly property var places: snapshot.places ?? []
    readonly property string title: searching ? (limited ? qsTr("First 500 matches") : qsTr("Search"))
        : section === "All files" ? ((location === "home" ? qsTr("Home") : qsTr("Ithos Studio"))
            + (path ? "  /  " + path.split("/").join("  /  ") : "")) : section
    function rows(name) {
        if (searching) return results;
        if (name === "All files") return snapshot.entries ?? [];
        if (name === "Spaces") return [{id:"", key:"home", space:"home", directory:true, name:qsTr("Home"), detail:qsTr("Personal"), icon:"assets/manager/drive.png"}]
            .concat(snapshot.fixture ? [{id:"", key:"ithos", space:"ithos", directory:true, name:qsTr("Ithos Studio"), detail:qsTr("Test storage"), icon:"assets/manager/drive.png"}] : []);
        return snapshot[name.toLowerCase()] ?? [];
    }
    function starred(row) { return !!row && favourites.some(f => f.key === row.key); }
    function notice(text) { message = text; clear.restart(); }
    readonly property Timer clear: Timer { interval: 3800; onTriggered: files.message = "" }
    readonly property Timer debounce: Timer { interval: 180; onTriggered: files.request("refresh") }
    readonly property Timer refresh: Timer {
        interval: 1450
        running: files.showing && files.connected
        repeat: true
        onTriggered: if (!files.awaiting && !files.busy && !files.offerToken && !files.pointer && !files.debounce.running)
            files.request(files.searching ? "validate" : "refresh")
    }
    function request(op, row = null) {
        if (!connected || !showing) return;
        awaiting = true;
        if (searching && op !== "validate" && op !== "offer") busy = true;
        write(JSON.stringify({op, serial: ++serial, context, relative:path, location,
            browse:section === "All files", search:searching, here, query:query.trim(),
            validate:op === "validate" ? results.map(r => ({id:r.id, key:r.key, space:r.space})) : undefined,
            ref:row, preview:preview ? {id:preview.id,key:preview.key,space:preview.space,modified:preview.modified} : null}) + "\n");
    }
    function invalidate() {
        ++serial;
        pointer = null;
        if (offerToken) { offerToken = ""; transfer.cancel(); }
        busy = awaiting = false;
        preview = null;
        debounce.stop();
    }
    function searchChanged() {
        invalidate();
        results = [];
        limited = false;
        busy = searching;
        debounce.restart();
    }
    onQueryChanged: searchChanged()
    onHereChanged: searchChanged()
    function select(name) {
        query = ""; here = false;
        invalidate();
        section = name;
        if (collections.includes(name)) lastTab = name;
        selected = ""; message = "";
        request("view");
    }
    function visit(relative, storage = location) {
        path = relative;
        location = storage;
        select("All files");
    }
    function choose(row) {
        selected = row.key;
        if (row.directory) visit(row.id, row.space);
        else request("preview", row);
    }
    function open(row) {
        if (context !== "home" || row.space !== "home") notice(qsTr("Open local files in Home. Shared transfers are unavailable."));
        else request("open",row);
    }
    function offer(area, row) {
        if (!desktop.personal || row.space !== "home" || row.directory) {
            notice(qsTr("Only individual Home files can be dragged into local apps in Home."));
            return;
        }
        pointer = area;
        request("offer",row);
    }
    function drag(row) {
        const area = pointer;
        pointer = null;
        if (!area?.pressed || !desktop.personal || !showing || row.space !== "home") return;
        const token = context + ":" + serial;
        offerToken = token;
        const success = transfer.start(area, files, token, row.uri, row.identity);
        if (success && offerToken === token) request("used",row);
        offerToken = "";
    }
    function receive(data) {
        if (data.serial !== serial || !showing) return;
        awaiting = false;
        if (data.failed) {
            snapshot = {}; results = []; invalidate();
            notice(qsTr("Files unavailable. Try refreshing.")); return;
        }
        if (data.results) {
            if (JSON.stringify(results) !== JSON.stringify(data.results)) results = data.results;
            limited = data.limited; busy = false; return;
        }
        if (data.validated && JSON.stringify(results) !== JSON.stringify(data.validated)) results = data.validated;
        if (data.error) { pointer = null; preview = null; notice(data.error); }
        if (data.clearPreview) preview = null;
        if (data.preview) preview = data.preview;
        if (data.offer) { busy = false; drag(data.offer); return; }
        if (data.opened) { desktop.managerMode = ""; desktop.sidebarOpen = false; return; }
        const next = {entries:data.entries, places:data.places, favourites:data.favourites,
            recent:data.recent, shared:data.shared, fixture:data.fixture, unavailable:data.unavailable};
        if (JSON.stringify(next) !== JSON.stringify(snapshot)) snapshot = next;
    }
    onContextChanged: {
        invalidate();
        snapshot = {}; results = []; message = ""; selected = "";
        if (showing) request("view");
    }
    onShowingChanged: {
        if (showing) {
            if (!running) running = true;
            request("view");
        } else {
            invalidate();
            if (connected) write(JSON.stringify({op:"pause"}) + "\n");
            snapshot = {}; results = [];
        }
    }
    command: ["gjs", Quickshell.shellPath("../session/folder.js"), "--serve"]
    stdinEnabled: true
    onStarted: { connected = true; request("view"); }
    stdout: SplitParser { onRead: line => files.receive(JSON.parse(line)) }
    onExited: {
        connected = false; invalidate(); snapshot = {}; results = [];
        if (showing) notice(qsTr("Reopen Files to reconnect."));
    }
}
