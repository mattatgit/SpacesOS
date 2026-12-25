import QtQuick
import Quickshell
import Quickshell.Io

Process {
    id: bridge
    required property DesktopState desktop
    property var snapshot: ({windows:[], owner:"", focused:"", app:""})
    property string pending: ""
    property int failures: 0
    property string launchError: ""
    readonly property Timer clearError: Timer {
        interval: 5500
        onTriggered: bridge.launchError = ""
    }
    command: ["python3","-B",Quickshell.shellPath("../session/kwin/adapter.py")]
    running: desktop.kwin && desktop.initialized
    stdinEnabled: true
    function dispatch(message: var): void {
        if (running) write(JSON.stringify(message) + "\n");
    }
    function launch(app: string, delay = 0): void {
        if (!desktop.workspaceConfirmed || !desktop.navigation.inside) return;
        dispatch({op:"launch", app, delay, space:desktop.navigation.activeSpace.id});
    }
    function invalidate(): void {
        desktop.workspaceConfirmed = false;
        desktop.homeWindowIds = [];
        snapshot = {windows:[],owner:"",focused:"",app:""};
    }
    readonly property Connections selection: Connections {
        target: bridge.desktop.navigation
        enabled: bridge.desktop.kwin
        function onSelectionRequested(id: string): void {
            bridge.invalidate();
            bridge.pending = id;
            bridge.dispatch({op:"switch",space:id});
        }
    }
    readonly property Timer retry: Timer {
        interval: 350
        onTriggered: bridge.running = true
    }
    onExited: {
        invalidate();
        pending = "";
        if (++failures < 4) retry.restart();
    }
    stderr: SplitParser { onRead: line => console.warn(line) }
    stdout: SplitParser {
        onRead: line => {
            const data = JSON.parse(line);
            if (data.launchError) {
                bridge.launchError = data.launchError;
                bridge.clearError.restart();
                return;
            }
            if (bridge.pending && !data.selected && bridge.pending !== data.space) return;
            bridge.pending = "";
            bridge.failures = 0;
            const d = bridge.desktop;
            const known = d.navigation.spaces.some(s => s.id === data.space);
            if (!known || !d.workspaceConfirmed || d.navigation.activeSpace.id !== data.space) {
                bridge.invalidate();
                if (known) {
                    d.navigation.enter(data.space);
                    d.workspaceConfirmed = true;
                } else d.navigation.leave();
            }
            bridge.snapshot = data;
            d.homeWindowIds = d.personal ? data.windows.filter(w => w.space === "home").map(w => w.app) : [];
        }
    }
}
