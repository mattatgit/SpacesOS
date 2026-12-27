import QtQuick
import Quickshell
import Quickshell.Io

Process {
    id: saver
    required property DesktopState desktop
    readonly property bool available: desktop.kwinLogin && desktop.personal && desktop.oneOutput && desktop.loginFocus.safe
    readonly property var choices: ["off", "range", "pulse", "drift"]
    readonly property var names: [qsTr("Off"), qsTr("Range"), qsTr("Pulse"), qsTr("Drift")]
    property string current: "off"
    property bool failed: false
    readonly property var entries: [
        [failed ? qsTr("Try again") : current === "off" ? qsTr("Preview") : qsTr("Preview %1").arg(names[choices.indexOf(current)]),
            failed ? "read" : "preview", available && (failed || current !== "off")]
    ].concat(choices.map((choice, index) =>
        [names[index], "saver-" + choice, available, choice === current, true]))

    function request(action: string): void {
        if (!desktop.kwinLogin || running || (action !== "read" && !available)) return;
        const option = action.replace(/^saver-/, "");
        if (!choices.includes(option) && option !== "preview" && option !== "read") return;
        const args = ["python3", "-B", Quickshell.shellPath("../session/kwin/screensaver.py")];
        if (option !== "read") args.push(option);
        command = args;
        running = true;
    }
    Component.onCompleted: if (desktop.kwinLogin) request("read")
    stdout: SplitParser {
        onRead: line => { if (saver.choices.includes(line)) saver.current = line; }
    }
    onExited: (exitCode, exitStatus) => { failed = exitCode !== 0; }
}
