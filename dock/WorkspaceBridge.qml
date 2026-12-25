import QtQuick
import Quickshell
import Quickshell.Io

Process {
    id: bridge
    required property DesktopState desktop
    command: ["gjs", Quickshell.shellPath("../session/workspaces.js")]
    running: desktop.initialized
    stdinEnabled: true
    property int retries: 0
    property string pending: ""
    property bool acknowledged: false
    readonly property Timer retry: Timer {
        interval: 500
        onTriggered: if (bridge.desktop.initialized) bridge.running = true
    }
    readonly property Timer startup: Timer {
        // Require both a live compositor bridge and a responsive QML event loop.
        interval: 650
        onTriggered: {
            if (!bridge.running || !bridge.desktop.workspaceConfirmed || bridge.acknowledged) return;
            const dir = bridge.desktop.loginSession ? Quickshell.env("SPACES_LOGIN_RUNTIME")
                : Quickshell.env("XDG_RUNTIME_DIR");
            if (!dir) return;
            bridge.acknowledged = true;
            Quickshell.execDetached(["touch", dir + (bridge.desktop.loginSession ? "/ready" : "/spaces-shell-ready")]);
        }
    }
    stdout: SplitParser {
        onRead: line => {
            if (line.startsWith("windows ")) {
                const ids = JSON.parse(line.substring(8)).sort();
                if (JSON.stringify(ids) !== JSON.stringify(bridge.desktop.homeWindowIds))
                    bridge.desktop.homeWindowIds = ids;
                return;
            }
            if (line === "ready") {
                bridge.write((bridge.pending || bridge.desktop.navigation.activeSpace.id) + "\n");
                bridge.pending = "";
                return;
            }
            const known = bridge.desktop.navigation.spaces.some(space => space.id === line);
            // A duplicate compositor notification must not close a focused composer.
            if (known && bridge.desktop.workspaceConfirmed && bridge.desktop.navigation.inside
                    && bridge.desktop.navigation.activeSpace.id === line) return;
            bridge.desktop.workspaceConfirmed = false;
            if (known) {
                bridge.desktop.navigation.enter(line);
                bridge.desktop.workspaceConfirmed = true;
                if (!bridge.acknowledged) bridge.startup.restart();
            } else {
                bridge.desktop.navigation.leave();
            }
        }
    }
    onExited: {
        desktop.homeWindowIds = [];
        desktop.workspaceConfirmed = false;
        if (desktop.initialized && ++retries <= 2) retry.restart();
    }
    readonly property Connections activations: Connections {
        target: bridge.desktop
        function onRunningRequested(id: string): void {
            if (bridge.running && bridge.desktop.personal && bridge.desktop.homeWindowIds.includes(id))
                bridge.write("activate " + JSON.stringify(id) + "\n");
        }
    }
    readonly property Connections selection: Connections {
        target: bridge.desktop.navigation
        function onSelectionRequested(id: string): void {
            bridge.desktop.workspaceConfirmed = false;
            bridge.desktop.sidebarOpen = false;
            if (bridge.running) bridge.write(id + "\n");
            else {
                bridge.pending = id;
                bridge.retry.stop();
                bridge.running = true;
            }
        }
    }
}
