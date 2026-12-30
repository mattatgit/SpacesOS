import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Wayland
import "WindowIdentity.js" as Identity

Process {
    id: client
    required property DesktopState desktop
    property int ticket: 0
    property string error: ""
    readonly property string config: Quickshell.env("XDG_CONFIG_HOME") || Quickshell.env("HOME") + "/.config"
    // labwc masks non-Home clients and rechecks workspace on activation.
    readonly property var windows: ToplevelManager.toplevels.values.filter(
        w => Identity.isClient(w.appId, config))
    readonly property bool elsewhere: ToplevelManager.toplevels.values.some(
        w => w.appId === "org.spacesos.ChatElsewhere")
    readonly property bool available: !desktop.kwinLogin && windows.length > 0
    command: ["python3", "-B", Quickshell.shellPath("../session/chatgpt.py")]

    function present(): void {
        if (!desktop.loginSession || !desktop.personal) return;
        error = "";
        if (desktop.kwinLogin) {
            // The installed single-instance client owns activation. No
            // inference from titles, app IDs or a saved window handle.
            if (!running && !desktop.launches.pending("chatgpt")) {
                ticket = desktop.launches.begin("chatgpt");
                running = true;
            }
            return;
        }
        if (available) {
            const target = windows.find(w => w.activated) || windows[0];
            target.activate();
        } else if (elsewhere) {
            error = qsTr("ChatGPT is open in another Space.");
        } else if (!running && !pending.running) {
            pending.start();
            running = true;
        }
    }
    readonly property Timer pending: Timer {
        interval: 15000
        onTriggered: client.error = qsTr("No ChatGPT window appeared in Home.")
    }
    onAvailableChanged: if (available) {
        pending.stop();
        error = "";
    }
    onExited: (code, status) => {
        if (!available && (code !== 0 || status !== 0)) {
            desktop.launches.finish(ticket);
            pending.stop();
            error = qsTr("The installed ChatGPT app is unavailable.")
        }
    }
}
