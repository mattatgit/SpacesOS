import QtQuick
import Quickshell
import Quickshell.Io
import "PersonalTools.js" as Tools

Process {
    id: catalogue
    required property DesktopState desktop
    property var snapshot: ({ entries: [], revision: "" })
    readonly property var installed: desktop.personal
        ? Tools.installed(snapshot.entries, desktop.loginSession) : []
    // Home defaults are local to this user. An explicit empty order is valid.
    property var pinOrder: null
    readonly property var pins: desktop.personal ? Tools.pins(installed,
        pinOrder ?? Tools.homeDefaults(installed, desktop.loginSession), desktop.loginSession) : []
    readonly property bool ready: !!snapshot.revision
    command: ["gjs", Quickshell.shellPath("../session/catalogue.js")]
    stdinEnabled: true
    running: desktop.personal && desktop.initialized
    function retry(): void {
        if (desktop.personal && !running) running = Qt.binding(() => desktop.personal && desktop.initialized);
    }
    function launch(id: string): void {
        if (!running || !desktop.personal || !ready || !installed.some(a => a.id === id)) return;
        write(JSON.stringify({id, revision: snapshot.revision}) + "\n");
    }
    stdout: SplitParser {
        onRead: line => {
            if (!catalogue.desktop.personal) return;
            const data = JSON.parse(line);
            if (data.failed) catalogue.desktop.launchFailed();
            else catalogue.snapshot = data;
        }
    }
    onExited: {
        snapshot = { entries: [], revision: "" };
        if (desktop.personal) desktop.launchFailed();
    }
}
