import QtQuick
import Quickshell
import Quickshell.Io

Process {
    id: saver
    required property DesktopState desktop
    readonly property bool available: desktop.kwinLogin && desktop.personal && desktop.oneOutput && desktop.loginFocus.safe
    readonly property var choices: ["off", "range", "pulse", "drift"]
    readonly property var names: [qsTr("Off"), qsTr("Range II"), qsTr("Pulse"), qsTr("Drift")]
    property string current: "off"
    property int corners: 0
    property var minutes: [2, 5, 1]
    property var activeMinutes: null
    property bool checking: false
    readonly property bool confirmed: !!activeMinutes && minutes.every((m,i) => m === activeMinutes[i])
    function checkTiming(): void {
        if (running) { checkAfterExit = true; return; }
        run(["status"]);
    }
    property bool checkAfterExit: false
    function retryTiming(): void { run(["times"].concat(minutes.map(String))); }
    property var options: []
    readonly property var cornerNames: ["top-left", "top-right", "bottom-left", "bottom-right"]
    function corner(i: int): void {
        const mask = corners ^ (1 << i);
        run(["corners"].concat(mask ? cornerNames.filter((_, n) => mask & (1 << n)) : ["none"]));
    }
    function timing(i: int, value: int): void {
        const next = minutes.slice();
        next[i] = value;
        run(["times"].concat(next.map(String)));
    }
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
        run(option === "read" ? [] : [option]);
    }
    function run(args: var): void {
        if (running || !desktop.kwinLogin || (args.length && !available)) return;
        checking = ["times","status"].includes(args[0]);
        command = ["python3", "-B", Quickshell.shellPath("../session/kwin/screensaver.py"), "settings"].concat(args);
        running = true;
    }
    Component.onCompleted: if (desktop.kwinLogin) request("read")
    stdout: SplitParser {
        onRead: line => {
            const data = JSON.parse(line);
            if (saver.current !== "off" && data.current === "off") {
                saver.desktop.preferences.setValue("settings/art", saver.current);
                saver.desktop.preferences.sync();
            }
            saver.current = data.current;
            saver.corners = data.corners;
            if (data.activeMinutes !== undefined) saver.activeMinutes = data.activeMinutes;
            saver.minutes = data.minutes;
            saver.options = data.options;
        }
    }
    onExited: exitCode => {
        failed = exitCode !== 0;
        if (checking && failed) activeMinutes = null;
        checking = false;
        if (checkAfterExit) {
            checkAfterExit = false;
            Qt.callLater(checkTiming);
        }
    }
}
