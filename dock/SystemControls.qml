import QtQuick
import Quickshell
import Quickshell.Io

// Display clients receive typed readings and request a finite set of actions.
// Only the short-lived worker talks to host services.
Process {
    id: service
    property var readings: ({})
    property var prompt: null
    property string status: ""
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
    readonly property var connected: networks.find(n => n.active) ?? null
    function setVolume(value: int): void { send("volume", value); }
    function setBrightness(value: int): void { send("brightness", Math.max(1, value)); }
    function mute(): void { send("mute"); }
    function output(id: string): void { send("output", id); }
    function wifiPower(value: bool): void { send("wifi", value); }
    function scan(): void { send("scan"); }
    function join(id: string, password: string): void { send("join", id, password); }
    function disconnectWifi(id: string): void { send("disconnect", id); }
    function bluetoothPower(value: bool): void { send("bluetooth", value); }
    function discover(value: bool): void { send("discover", value); }
    function device(id: string): void { send("device", id); }
    function answer(allowed: bool, pin: string): void { send("answer", allowed, pin); }
    function send(op, value, secret) {
        if (!running) return;
        status = "";
        write(JSON.stringify({op,value,secret}) + "\n");
    }
    command: ["python3", "-B", Quickshell.shellPath("../session/system_controls.py")]
    running: true
    stdinEnabled: true
    stdout: SplitParser {
        onRead: line => {
            const data = JSON.parse(line);
            if ("prompt" in data) service.prompt = data.prompt;
            else if ("status" in data) service.status = data.status;
            else {
                // Keep list delegates and focus when an unrelated sensor changes.
                for (const name of Object.keys(data))
                    if (JSON.stringify(data[name]) === JSON.stringify(service.readings[name])) delete data[name];
                if (Object.keys(data).length) service.readings = Object.assign({}, service.readings, data);
            }
        }
    }
    onExited: { readings = {}; prompt = null; status = qsTr("Controls unavailable"); }
}
