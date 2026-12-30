import QtQuick
import Quickshell
import Quickshell.Io

Process {
    id: bridge
    required property DesktopState desktop
    property var snapshot: ({windows:[], owner:"", focused:"", app:""})
    property string pending: ""
    // Layers temporarily replace the active client. Restore only the
    // original target, and never over another focused window or dialog.
    property bool traversing: false
    readonly property bool holding: desktop.toolsNavigating || desktop.spacesOpen || traversing
        || desktop.arloOpen || desktop.quickOpen || desktop.sidebarOpen || !!desktop.managerMode
    property string lastClient: ""
    property string lastDesktop: ""
    onSnapshotChanged: {
        if (!snapshot.space || snapshot.desktop !== lastDesktop) lastClient = "";
        if (snapshot.focused) {
            lastDesktop = snapshot.desktop;
            lastClient = snapshot.focused;
        }
    }
    onHoldingChanged: if (!holding && desktop.kwin && lastClient) release.restart()
    readonly property Timer release: Timer {
        interval: 65
        onTriggered: {
            const s = bridge.snapshot;
            if (!bridge.holding && !s.focused && s.desktop === bridge.lastDesktop && bridge.lastClient)
                bridge.dispatch({op:"returnFocus", id:bridge.lastClient});
        }
    }
    property int failures: 0
    property string launchError: ""
    readonly property Timer clearError: Timer {
        interval: 5500
        onTriggered: bridge.launchError = ""
    }
    command: ["python3","-B",Quickshell.shellPath("../session/kwin/adapter.py")]
    running: desktop.kwin && !desktop.kwinLogin && desktop.initialized
    stdinEnabled: true
    function dispatch(message: var): void {
        if (running) write(JSON.stringify(message) + "\n");
    }
    function launch(app: string, delay = 0): void {
        if (!desktop.workspaceConfirmed || !desktop.navigation.inside) return;
        if (running) dispatch({op:"launch", app, delay, space:desktop.navigation.activeSpace.id,
            ticket:desktop.launches.begin(app, "adapter")});
    }
    // A running mark is a hint. Never pick a document from a group by app ID.
    function operate(id: string, operation: string): void {
        if (!desktop.personal || snapshot.space !== "home") return;
        const matches = snapshot.windows.filter(w => w.app === id && w.space === "home"
            && w.desktop === snapshot.desktop);
        if (matches.length !== 1 || matches[0].ambiguous) { desktop.ambiguousQuit(); return; }
        dispatch({op:operation, id:matches[0].id});
        desktop.yieldTools();
    }
    readonly property Connections tools: Connections {
        target: bridge.desktop
        enabled: bridge.desktop.kwin && !bridge.desktop.kwinLogin
        function onRunningRequested(id: string): void { bridge.operate(id, "activate"); }
        function onQuitRequested(id: string): void { bridge.operate(id, "close"); }
    }
    function invalidate(): void {
        desktop.workspaceConfirmed = false;
        desktop.homeWindowIds = [];
        snapshot = {windows:[],owner:"",focused:"",app:""};
    }
    readonly property Connections selection: Connections {
        target: bridge.desktop.navigation
        enabled: bridge.desktop.kwin && !bridge.desktop.kwinLogin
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
        desktop.launches.clear("adapter");
        pending = "";
        if (++failures < 4) retry.restart();
    }
    stderr: SplitParser { onRead: line => console.warn(line) }
    stdout: SplitParser {
        onRead: line => {
            const data = JSON.parse(line);
            if (data.launchError) {
                bridge.desktop.launches.finish(data.ticket ?? 0);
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
            const ids = d.personal ? [...new Set(data.windows.filter(w => w.space === "home").map(w => w.app))] : [];
            if (JSON.stringify(ids) !== JSON.stringify(d.homeWindowIds)) d.homeWindowIds = ids;
        }
    }
}
