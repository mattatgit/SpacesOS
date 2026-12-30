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
    property bool sidebarShowing: false
    readonly property bool showing: !!context && (sidebarShowing || desktop.managerMode === "files")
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
    property var openingRect: null
    // Only the single, confirmed Home login may own independent clients.
    // The nested two-desktop experiment has a different admission policy.
    readonly property bool viewersAllowed: desktop.kwinLogin && desktop.oneOutput && context === "home"
    property var viewers: []
    property var temporary: null
    property int viewerSerial: 0
    signal restoreSelection(string collection)
    readonly property Component viewerComponent: Component { QuickLook {} }
    function quickLook(row, collection) {
        if (!row || temporary) return;
        if (!viewersAllowed || row.space !== "home" || !(row.image || row.video)) {
            choose(row, collection);
            return;
        }
        selected = row.key;
        const order = rows(collection).filter(r => r.space === "home" && (r.image || r.video))
            .map(r => ({id:r.id, key:r.key, space:r.space}));
        const win = viewerComponent.createObject(files, {folder:files, collection, sequence:order});
        if (!win) return;
        viewerFavourites = favourites;
        viewers = viewers.concat([win]);
        temporary = win;
        win.request("preview",row);
    }
    function endViewers() {
        for (const win of viewers.slice()) win.finish(false);
    }
    onViewersAllowedChanged: if (!viewersAllowed) endViewers()
    readonly property Timer checkViewers: Timer {
        running: files.viewers.length > 0 && files.connected
        interval: 1450; repeat: true
        onTriggered: {
            for (const win of files.viewers)
                if (win.preview && !win.waiting) win.request("watch",win.preview);
        }
    }
    signal locateImage(string key, var result)
    function artwork(row) {
        if (!row) return "";
        if (row.note) return Qt.resolvedUrl("assets/manager/note.svg");
        const asset = row.directory ? "folder.svg" : ({
            "audio/mpeg":"mp3.png", "application/pdf":"pdf.png",
            "application/zip":"zip.png", "application/x-zip-compressed":"zip.png"
        })[row.mime];
        return asset ? Qt.resolvedUrl("assets/manager/" + asset) : row.icon;
    }
    property string selected: ""
    property var positions: ({})
    property var backward: []
    property var forward: []
    property var sequence: []
    readonly property int imageIndex: preview ? sequence.findIndex(r => r.key === preview.key) : -1
    function step(delta) {
        if (imageIndex < 0 || !sequence[imageIndex + delta]) return;
        request("preview", sequence[imageIndex + delta]);
    }
    function checkpoint() {
        return {section, path, location, selected, query, here, list, lastTab};
    }
    function remember() {
        backward = backward.concat([checkpoint()]).slice(-50);
        forward = [];
    }
    function travel(next) {
        const stack = next ? forward : backward;
        if (!stack.length) return;
        const point = stack[stack.length-1];
        if (next) { backward = backward.concat([checkpoint()]); forward = stack.slice(0,-1); }
        else { forward = forward.concat([checkpoint()]); backward = stack.slice(0,-1); }
        for (const key in point) files[key] = point[key];
        invalidate();
        request("view");
    }
    function reveal(row) {
        visit(row.id.split("/").slice(0,-1).join("/"), row.space);
        selected = row.key;
    }
    function closePreview() {
        preview = null;
        sequence = [];
        ++serial;
        awaiting = busy = false;
        request(searching ? "validate" : "refresh");
    }
    property string message: ""
    property bool limited: false
    property int serial: 0
    property bool busy: false
    property bool awaiting: false
    property bool connected: false
    property var pointer: null
    property string offerToken: ""
    readonly property PosterStore posters: PosterStore {}
    readonly property FileTransfer transfer: FileTransfer {}
    property var viewerFavourites: []
    readonly property var favourites: snapshot.favourites ?? viewerFavourites
    readonly property var places: snapshot.places ?? []
    readonly property string title: searching ? (limited ? qsTr("First 500 matches") : qsTr("Search"))
        : section === "All files" ? ((location === "home" ? qsTr("Home") : qsTr("Ithos Studio"))
            + (path ? "  /  " + path.split("/").join("  /  ") : "")) : section
    function rows(name) {
        if (searching) return results;
        if (name === "All files") return snapshot.entries ?? [];
        if (name === "Spaces" && desktop.kwin && context !== "home")
            return snapshot.fixture ? [{id:"", key:"ithos", space:"ithos", directory:true, name:qsTr("Ithos Studio"), detail:qsTr("Test storage"), icon:"assets/manager/drive.png"}] : [];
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
            ref:row, preview:preview ? {id:preview.id,key:preview.key,space:preview.space,poster:preview.poster,modified:preview.modified} : null}) + "\n");
    }
    function invalidate() {
        ++serial;
        pointer = null;
        if (offerToken) { offerToken = ""; transfer.cancel(); }
        busy = awaiting = false;
        openingRect = null;
        preview = null; sequence = [];
        debounce.stop();
    }
    function searchChanged() {
        invalidate();
        results = [];
        limited = false;
        // A property change handler can run before the derived searching
        // binding updates. A cleared search must release live Recent updates.
        busy = !!query.trim() || here;
        debounce.restart();
    }
    onQueryChanged: searchChanged()
    onHereChanged: searchChanged()
    function select(name, save = true) {
        if (save) remember();
        query = ""; here = false;
        invalidate();
        section = name;
        if (collections.includes(name)) lastTab = name;
        selected = ""; message = "";
        request("view");
    }
    function visit(relative, storage = location) {
        remember();
        path = relative;
        location = storage;
        select("All files", false);
    }
    function choose(row, collection = section, rect = null) {
        if (!row) return;
        selected = row.key;
        if (row.directory) { visit(row.id, row.space); return; }
        if (desktop.kwinLogin && context === "home" && row.space === "home"
                && (row.note || row.mime === "text/html")) { open(row); return; }
        openingRect = row.image ? rect : null;
        // Snapshot the source ordering before viewing an image bumps Recent.
        sequence = rows(collection).filter(r => r.image).map(r => ({id:r.id,key:r.key,space:r.space}));
        request("preview", row);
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
    // Keep the same private process subscribed while both views are closed.
    // Completion signals carry no file data across Space boundaries.
    property int saveToken: 0
    signal destinationReady(int token, string url)
    function attachmentDestination(name: string): int {
        if (!desktop.kwinLogin || context !== "home" || !connected) return 0;
        write(JSON.stringify({op:"destination", context, token:++saveToken, name}) + "\n");
        return saveToken;
    }
    function attachmentSaved(url: string): void {
        if (connected && desktop.kwinLogin && context === "home")
            write(JSON.stringify({op:"saved", context, url}) + "\n");
    }
    Component.onCompleted: if (desktop.kwinLogin) running = true
    signal screenshot(string result)
    function receive(data) {
        if (data.capture && desktop.kwinLogin && context === "home") screenshot(data.capture);
        if (data.capture && !data.downloadsChanged) return;
        if (data.downloadsChanged || data.notesChanged) {
            if (showing && context === "home" && !busy && !awaiting && !pointer && !offerToken)
                request(searching ? "validate" : "refresh");
            return;
        }
        if (data.destination) {
            if (context === "home") destinationReady(data.destination, data.url);
            return;
        }
        if (data.viewer) {
            const win = viewers.find(w => w.token === data.viewer);
            if (win && viewersAllowed) win.receive(data);
            return;
        }
        if (data.locked) {
            endViewers();
            if (viewers.length) viewerFavourites = favourites;
            invalidate();
            posters.clear();
            return;
        }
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
        if (data.error) { pointer = null; preview = null; sequence = []; notice(data.error); }
        if (data.clearPreview) { preview = null; sequence = []; }
        if (data.preview) preview = data.preview;
        if (data.offer) { busy = false; drag(data.offer); return; }
        if (data.opened) { desktop.managerMode = ""; desktop.sidebarOpen = false; return; }
        const next = {entries:data.entries, places:data.places, favourites:data.favourites,
            recent:data.recent, shared:data.shared, fixture:data.fixture, unavailable:data.unavailable};
        // Preserve each unaffected model reference, including the grid being
        // scrolled when only Recents changed.
        for (const key of Object.keys(next))
            if (JSON.stringify(next[key]) === JSON.stringify(snapshot[key])) next[key] = snapshot[key];
        if (Object.keys(next).some(key => next[key] !== snapshot[key])) snapshot = next;
    }
    onContextChanged: {
        viewerFavourites = [];
        posters.clear();
        invalidate();
        snapshot = {}; results = []; message = ""; selected = "";
        backward = []; forward = []; positions = {};
        if (desktop.kwin) {
            path = query = "";
            here = false;
            location = context === "ithos" ? "ithos" : "home";
            lastTab = context === "ithos" ? "Shared" : "Recent";
            section = context === "ithos" ? "Shared" : "Overview";
        }
        if (showing) request("view");
    }
    onShowingChanged: {
        if (showing) {
            if (!running) running = true;
            request("view");
        } else {
            invalidate();
            posters.clear();
            if (connected) write(JSON.stringify({op:"pause"}) + "\n");
            snapshot = {}; results = [];
        }
    }
    command: ["gjs", Quickshell.shellPath("../session/folder.js"), "--serve"]
    stdinEnabled: true
    onStarted: { connected = true; request("view"); }
    stdout: SplitParser { onRead: line => files.receive(JSON.parse(line)) }
    onExited: {
        endViewers(); connected = false; invalidate(); snapshot = {}; results = [];
        if (showing) notice(qsTr("Reopen Files to reconnect."));
    }
}
