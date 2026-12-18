import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Wayland

QtObject {
    id: bridge
    required property SpaceManager manager
    readonly property var focused: ToplevelManager.activeToplevel
    readonly property string appId: focused ? focused.appId : ""
    readonly property bool guestNotes: manager.current === "development" && appId === "org.spacesos.Development"
    readonly property bool homeNotes: manager.current === "home" && appId === "org.spacesos.Notes"
    readonly property string identity: guestNotes || homeNotes ? qsTr("Notes")
        : manager.current === "home" ? appId.split(".").pop() : ""
    readonly property var menus: guestNotes
        ? [{label: qsTr("Edit"), items: [{label: qsTr("Insert Timestamp"), action: "guest-timestamp", enabled: manager.status.connected}]}]
        : homeNotes ? exported.menus : []
    property var exported: ({ owner: "", menus: [] })

    readonly property Process watcher: Process {
        command: ["gjs", Quickshell.shellPath("../session/menu-export.js")]
        running: bridge.homeNotes
        stdout: SplitParser {
            onRead: line => bridge.exported = JSON.parse(line)
        }
        onExited: bridge.exported = ({ owner: "", menus: [] })
    }
    function invoke(action: string): void {
        if (guestNotes && action === "guest-timestamp") {
            manager.send("development", "timestamp");
            return;
        }
        if (!homeNotes || !exported.owner || !menus.some(menu => menu.items.some(item => item.action === action && item.enabled))) return;
        Quickshell.execDetached(["gdbus", "call", "--session", "--dest", exported.owner,
            "--object-path", "/org/spacesos/Notes", "--method", "org.gtk.Actions.Activate", action, "[]", "{}"]);
    }
}
