import QtQuick
import Quickshell
import Quickshell.Io

QtObject {
    id: arlo
    required property bool personal
    property bool loginSession: false
    property bool kwinHome: false
    signal openPage(string page, int task)
    onOpenedChanged: if (!opened && online && personal && kwinHome) send("dismiss", {})
    property var pins: null
    property int pinRevision: -1
    property bool reduceMotion: false
    property int clockFormat: 12
    property bool confirming: false
    property bool pinUndo: false
    signal contextReady()
    property bool cloud: false
    property bool connected: false
    property bool connecting: false
    property bool registered: false
    property bool matching: false
    property string notice: ""
    property bool opened: false
    property bool online: false
    property int epoch: 0
    property int serial: 0
    property int draftSerial: 0
    property int selectionSerial: 0
    property bool pendingNew: false
    property int threadId: 0
    property string draft: ""
    property string error: ""
    property bool stopped: false
    readonly property string offlineMessage: qsTr("The settings service stopped. Reconnect to recover your activity.")
    property var tasks: []
    property var threads: []
    readonly property var latest: tasks.length ? tasks[tasks.length - 1] : null
    readonly property bool busy: tasks.some(task => task.state === "working")
    signal heightConfirmed(int height)

    function send(action: string, args: var): int {
        if (!online) return 0;
        const message = Object.assign({action, epoch, thread: threadId, serial: ++serial}, args || {});
        process.write(JSON.stringify(message) + "\n");
        return serial;
    }
    function changeContext(): void {
        ++epoch;
        pins = null;
        pinRevision = -1;
        pinUndo = false;
        confirming = false;
        opened = false;
        cloud = connected = connecting = registered = matching = false;
        notice = "";
        pendingNew = false;
        tasks = []; threads = []; draft = ""; threadId = 0;
        error = personal && stopped ? offlineMessage : "";
        send("context", {space: personal ? "home" : "unavailable", login: loginSession, kwin: kwinHome});
        if (personal && online) contextReady();
    }
    onPersonalChanged: changeContext()
    function selectConversation(id: int, chat = false) {
        if (!personal) return;
        // Clear the old exchange before the first visible frame. Ignore
        // snapshots from earlier edits until this selection is acknowledged.
        threadId = 0;
        draft = "";
        tasks = [];
        pendingNew = !online && !id;
        if (!online) return;
        error = "";
        selectionSerial = id ? send("open", {thread: id}) : send("new", {cloud: chat});
    }
    function edit(text: string): void {
        draft = text;
        draftSerial = send("draft", {text});
    }
    function ask(): void {
        if (personal && draft.trim() && !busy) send("ask", {text: draft});
    }
    function reconnect(): void {
        if (!process.running) {
            stopped = false;
            error = qsTr("Reconnecting to the settings service…");
            process.running = true;
        }
    }
    readonly property Timer handshake: Timer {
        interval: 6000
        running: arlo.personal && process.running && (!arlo.online || !arlo.threadId)
        onTriggered: process.running = false
    }
    function receive(line: string): void {
        const data = JSON.parse(line);
        heightConfirmed(data.height);
        clockFormat = data.clock;
        reduceMotion = data.reduceMotion;
        if (!online) {
            online = true;
            send("context", {space: personal ? "home" : "unavailable", login: loginSession, kwin: kwinHome});
            if (personal) contextReady();
            if (pendingNew) selectConversation(0);
            return;
        }
        if (data.epoch !== epoch || !personal || data.thread === undefined || data.serial < selectionSerial) return;
        if (data.pinRevision !== pinRevision) {
            pins = data.pins;
            pinRevision = data.pinRevision;
        }
        pinUndo = data.pinUndo;
        confirming = data.confirming;
        cloud = data.cloud;
        connected = data.connected;
        connecting = data.connecting;
        matching = data.matching;
        registered = data.registered;
        notice = data.notice;
        threadId = data.thread;
        if (data.serial >= draftSerial) draft = data.draft;
        if (JSON.stringify(tasks) !== JSON.stringify(data.tasks)) tasks = data.tasks;
        if (JSON.stringify(threads) !== JSON.stringify(data.threads)) threads = data.threads;
        error = data.error;
        if (data.navigate && kwinHome && latest?.id === data.navigationTask && !cloud) {
            if (opened) openPage(data.navigate, data.navigationTask);
            else send("navigated", {id:data.navigationTask, page:data.navigate, shown:false});
        }
    }
    readonly property Process process: Process {
        command: ["python3", "-B", Quickshell.shellPath("../arlo/service.py")]
        stdinEnabled: true
        running: true
        stdout: SplitParser { onRead: line => arlo.receive(line) }
        onExited: {
            arlo.online = false;
            arlo.selectionSerial = arlo.draftSerial = 0;
            arlo.draft = "";
            arlo.tasks = []; arlo.threads = []; arlo.threadId = 0;
            arlo.stopped = true;
            arlo.error = arlo.personal ? arlo.offlineMessage : "";
        }
    }
}
