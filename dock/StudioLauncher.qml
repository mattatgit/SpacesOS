import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Wayland

// One pipe per login shell. Only the dedicated runner can answer through it.
Process {
    id: studio
    required property DesktopState desktop
    property bool starting: false
    property string error: ""
    property var previous: []
    property var outer: null
    command: ["spaces-materials"]
    stdinEnabled: true

    function present(): void {
        if (!desktop.loginSession || !desktop.personal || starting) return;
        starting = true;
        error = "";
        if (running) {
            write("open\n");
        } else {
            previous = ToplevelManager.toplevels.values.slice();
            running = true;
        }
    }
    // Let KWin receive the final output size before it maps the editor.
    readonly property Timer findWindow: Timer {
        interval: 40; repeat: true
        running: studio.starting && studio.running && !studio.outer
        onTriggered: studio.raiseWindow()
    }
    function raiseWindow(): void {
        if (!outer) {
            const added = ToplevelManager.toplevels.values.filter(w =>
                !previous.includes(w) && w.title.startsWith("KDE Wayland Compositor WL-0"));
            if (added.length === 1) outer = added[0];
        }
        if (outer && desktop.personal) {
            outer.minimized = false;
            outer.fullscreen = true;
            outer.activate();
        }
    }
    stdout: SplitParser {
        onRead: line => {
            if (line !== "ready") return;
            studio.raiseWindow();
            studio.previous = [];
            studio.starting = false;
        }
    }
    onExited: (code, status) => {
        if (code === 78) error = qsTr("Studio needs preparation. Ask Install to run spaces-materials --prepare.");
        else if (starting || code !== 0) error = qsTr("Materials Studio couldn’t start. Check the display and try again.");
        previous = [];
        outer = null;
        starting = false;
    }
}
