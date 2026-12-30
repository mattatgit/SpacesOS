import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Wayland

// Owned by the everyday shell. The runner and its private KWin child may
// both be unresponsive when the host receives the return shortcut.
Process {
    id: studio
    required property DesktopState desktop
    property bool starting: false
    property bool hidden: false
    property bool stopping: false
    property string error: ""
    property string peer: ""
    property var outer: null
    readonly property bool verified: running && !!outer && outer.appId === peer
    command: ["spaces-materials"]
    stdinEnabled: true

    function present(): void {
        if (!desktop.loginSession || !desktop.personal || stopping) return;
        error = "";
        hidden = false;
        if (running) {
            if (verified) showWindow();
            if (!starting) write("open\n");
            return;
        }
        starting = true;
        running = true;
    }
    function showWindow(): void {
        if (!verified) return;
        if (!outer.fullscreen) outer.fullscreen = true;
        if (hidden || !desktop.personal) {
            recover();
            return;
        }
        if (outer.minimized) outer.minimized = false;
        if (!outer.activated) outer.activate();
    }
    function recover(): void {
        if (!running || stopping) return;
        hidden = true;
        // Minimise on the parent. Never wait for an inner IPC reply here.
        if (verified) outer.minimized = true;
    }
    readonly property Connections focus: Connections {
        target: studio.outer
        function onActivatedChanged(): void {
            if (studio.outer?.activated && !studio.outer.minimized && !studio.starting)
                studio.hidden = false;
        }
    }
    function confirmStop(): void {
        if (!running || !hidden || stopping || confirmation.running) return;
        confirmation.instance = processId;
        confirmation.running = true;
    }
    readonly property Process confirmation: Process {
        property int instance: -1
        command: ["zenity", "--question", "--title=Stop Materials Studio?",
            "--text=Unsaved Studio edits will be lost. Saved presets and other applications will stay open.",
            "--ok-label=Stop Studio", "--cancel-label=Cancel", "--default-cancel"]
        onExited: (code, status) => {
            if (code !== 0 || status !== 0 || !studio.hidden || !studio.running || instance !== studio.processId) return;
            studio.stopping = true;
            studio.signal(15);
        }
    }
    // Match only the Wayland peer PID from this launcher's own pipe. Map
    // once, before editor layout. A late ready message must never unhide it.
    readonly property Timer findWindow: Timer {
        interval: 40; repeat: true
        running: studio.running && !!studio.peer && !studio.outer
        onTriggered: {
            const match = ToplevelManager.toplevels.values.find(w => w.appId === studio.peer);
            if (!match) return;
            studio.outer = match;
            studio.showWindow();
        }
    }
    stdout: SplitParser {
        onRead: line => {
            if (/^window [1-9][0-9]*$/.test(line))
                studio.peer = "org.spacesos.StudioPeer." + line.slice(7);
            else if (line === "ready") studio.starting = false;
            else if (line === "stalled") studio.recover();
        }
    }
    onExited: (code, status) => {
        if (!stopping) {
            if (code === 78) error = qsTr("Studio needs preparation. Ask Install to run spaces-materials --prepare.");
            else if (starting || code !== 0) error = qsTr("Materials Studio couldn’t start. Check the display and try again.");
        }
        peer = "";
        outer = null;
        hidden = starting = stopping = false;
    }
}
