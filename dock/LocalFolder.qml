import QtQuick
import Quickshell
import Quickshell.Io

Process {
    id: folder
    property var snapshot: ({entries: [], places: [{name: qsTr("Home"), id: ""}], relative: ""})
    property string requested: ""
    property bool failed: false
    property bool loaded: false
    readonly property string path: snapshot.relative
    readonly property string parentPath: path.split("/").slice(0, -1).join("/")
    function visit(relative: string): void {
        if (running) return;
        requested = relative;
        failed = false;
        command = ["gjs", Quickshell.shellPath("../session/folder.js"), relative];
        running = true;
    }
    stdout: SplitParser {
        onRead: line => {
            const data = JSON.parse(line);
            if (folder.requested === data.relative) {
                folder.snapshot = data;
                folder.loaded = true;
            }
        }
    }
    onExited: (code, status) => failed = code !== 0 || status !== 0
}
