import QtQuick
import Quickshell
import Quickshell.Io

// Display clients receive typed readings and request a finite set of actions.
// The Home listener only handles connection edges. Discovery and control
// queries belong to the short-lived panel worker.
Process {
    id: service
    required property bool active
    required property bool home
    required property bool watchHeadphones
    property bool routeFailed: false
    property Process headphones: Process {
        command: ["python3", "-B", Quickshell.shellPath("../session/headphones.py")]
        running: service.watchHeadphones
        stdinEnabled: true
        stdout: SplitParser {
            onRead: line => {
                service.routeFailed = service.home && line === "failed";
                if (service.active && line === "unavailable") service.status = qsTr("Output no longer available");
            }
        }
    }
    function retryAudio(): void {
        if (headphones.running && home) { routeFailed = false; headphones.write("retry\n"); }
    }
    property var current: ({})
    property bool delayed: false
    property Timer grace: Timer {
        interval: 650
        onTriggered: service.delayed = true
    }
    function forget(): void {
        readings = {}; current = {}; routeFailed = false;
        wifiSummary = bluetoothSummary = "";
    }
    property bool stopping: false
    property int serial: 0
    property int lastDisplay: 0
    property int lastAudio: 0
    property string wifiSummary: ""
    property string bluetoothSummary: ""
    property var readings: ({})
    property var prompt: null
    property string status: ""
    signal actionRejected()
    readonly property int volume: readings.volume ?? -1
    readonly property int brightness: readings.brightness ?? -1
    readonly property bool muted: !!readings.muted
    readonly property bool wifi: !!readings.wifi
    readonly property bool bluetooth: !!readings.bluetooth
    readonly property bool wifiAvailable: !!readings.wifiAvailable
    readonly property bool bluetoothAvailable: !!readings.bluetoothAvailable
    readonly property bool discovering: !!readings.discovering
    readonly property var networks: wifi ? readings.networks ?? [] : []
    readonly property var devices: bluetooth ? readings.devices ?? [] : []
    readonly property var outputs: readings.outputs ?? []
    readonly property string outputId: outputs.find(s => s.active)?.id ?? ""
    readonly property var connected: networks.find(n => n.active) ?? null
    function state(name: string): string {
        if (!current[name]) return delayed ? "delayed" : "refresh";
        return readings[name+"State"] ?? "loading";
    }
    function caption(name: string, value: string): string {
        switch (state(name)) {
        case "ready": return value;
        case "unavailable": return qsTr("Unavailable");
        case "failed": return qsTr("Retrying…");
        case "delayed": return qsTr("Taking longer…");
        default: return value || qsTr("Loading…");
        }
    }
    function setVolume(value: int): void { send("volume", value); }
    function setBrightness(value: int): void { send("brightness", Math.max(1, value)); }
    function mute(): void { send("mute"); }
    function output(id: string): void {
        if (!active || stopping || !running || state("audio") !== "ready" || !outputs.some(s => s.id === id)) return;
        status = "";
        if (headphones.running) headphones.write(JSON.stringify({output:id}) + "\n");
        else send("output", id);
    }
    function wifiPower(value: bool): void { send("wifi", value); }
    function scan(): void { send("scan"); }
    function join(id: string, password: string): void { send("join", id, password); }
    function disconnectWifi(id: string): void { send("disconnect", id); }
    function bluetoothPower(value: bool): void { send("bluetooth", value); }
    function discover(value: bool): void { send("discover", value); }
    function device(id: string): void { send("device", id); }
    function answer(allowed: bool, pin: string): void { send("answer", allowed, pin); }
    function send(op, value, secret) {
        if (!active || stopping || !running) { actionRejected(); return; }
        if (op === "volume") lastAudio = ++serial;
        if (op === "brightness") lastDisplay = ++serial;
        status = "";
        write(JSON.stringify({op,value,secret,sequence:serial,target:outputId}) + "\n");
    }
    command: ["python3", "-B", Quickshell.shellPath("../session/system_controls.py")]
    // Retain only display summaries in Home. A fresh worker must validate
    // each list before it can be used. Drain the final drag on dismissal.
    function startPanel(): void {
        if (!stopping && active && !running) {
            lastAudio = lastDisplay = 0;
            running = true;
        }
    }
    onActiveChanged: {
        delayed = false;
        current = {};
        if (active) { grace.restart(); startPanel(); }
        else {
            if (running && !stopping) { stopping = true; write("close\n"); }
            prompt = null;
            status = "";
            grace.stop();
            if (!home) forget();
        }
    }
    Component.onCompleted: startPanel()
    property Timer expiry: Timer {
        running: !service.active; interval: 30000
        onTriggered: { service.readings = {}; service.wifiSummary = service.bluetoothSummary = ""; }
    }
    stdinEnabled: true
    stdout: SplitParser {
        onRead: line => {
            if (!service.active || service.stopping) return;
            const data = JSON.parse(line);
            if (data.displaySequence < service.lastDisplay || data.audioSequence < service.lastAudio) return;
            for (const key of ["display","audio","wifi","bluetooth"])
                if (key+"State" in data && !service.current[key])
                    service.current = Object.assign({}, service.current, {[key]:true});
            if ("prompt" in data) service.prompt = data.prompt;
            else if ("status" in data) {
                service.status = data.status;
                // A failed request must not lend its animation to the next
                // unsolicited device update, even if the same error repeats.
                if (data.status) service.actionRejected();
            }
            else {
                if (data.wifiState === "ready") service.wifiSummary = !data.wifi ? qsTr("Off")
                    : data.networks.find(n => n.active)?.name ?? qsTr("Not connected");
                if (data.bluetoothState === "ready") service.bluetoothSummary = data.bluetooth ? qsTr("On") : qsTr("Off");
                // Keep list delegates and focus when an unrelated sensor changes.
                for (const name of Object.keys(data))
                    if (JSON.stringify(data[name]) === JSON.stringify(service.readings[name])) delete data[name];
                if (Object.keys(data).length) service.readings = Object.assign({}, service.readings, data);
            }
        }
    }
    onExited: {
        if (stopping) {
            stopping = false;
            Qt.callLater(startPanel);
        } else if (active) {
            prompt = null;
            current = { wifi:true, bluetooth:true, display:true, audio:true };
            readings = { wifiState: "failed", bluetoothState: "failed", audioState: "failed", displayState: "failed" };
            status = qsTr("Controls stopped. Reopen to retry.");
        }
    }
}
