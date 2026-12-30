import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Wayland

QtObject {
    id: bridge
    // A layer popup can temporarily clear activated. Keep the exact window,
    // never a replacement with the same app ID, until the popup dismisses.
    property var menuOwner: null
    readonly property var active: ToplevelManager.activeToplevel?.activated ? ToplevelManager.activeToplevel : null
    readonly property var focused: active || (menuOwner && ToplevelManager.toplevels.values.includes(menuOwner) ? menuOwner : null)
    property var compositor: null
    property var loginFocus: null
    readonly property string verified: loginFocus ? (loginFocus.heading ? loginFocus.noteOwner : "")
        : compositor?.snapshot.owner || ""
    readonly property string appId: loginFocus ? (verified ? "org.spacesos.Notes" : "")
        : compositor ? compositor.snapshot.app : focused ? focused.appId : ""
    property var applications: []
    readonly property string identity: appId === "org.spacesos.Notes" ? qsTr("Notes")
        : appId === "chatgpt" || appId.startsWith("chatgpt (") ? qsTr("ChatGPT")
        : applications.find(app => app.id === appId)?.name || appId.split(".").pop()
    readonly property var menus: appId === "org.spacesos.Notes" ? (!compositor || (verified && verified === exported.owner) ? exported.menus : []) : []
    property var exported: ({ owner: "", menus: [] })

    onVerifiedChanged: {
        exported = { owner: "", menus: [] };
        if (watcher.running) watcher.running = false;
        else if (verified) Qt.callLater(startWatcher);
    }
    function startWatcher(): void {
        if (verified && !watcher.running) watcher.running = true;
    }
    readonly property Process watcher: Process {
        command: ["gjs", Quickshell.shellPath("../session/menu-export.js"),bridge.verified]
        running: !bridge.compositor && bridge.appId === "org.spacesos.Notes"
        stdout: SplitParser {
            onRead: line => bridge.exported = JSON.parse(line)
        }
        onExited: {
            bridge.exported = { owner: "", menus: [] };
            if (bridge.verified) Qt.callLater(startWatcher);
        }
    }
    function invoke(action: string): void {
        if (!exported.owner || !menus.some(menu => menu.items.some(item => item.action === action && item.enabled))) return;
        if (loginFocus && (!verified || verified !== exported.owner)) return;
        if (compositor && !loginFocus) {
            compositor.dispatch({op:"action", id:compositor.snapshot.focused, owner:verified, action});
            return;
        }
        Quickshell.execDetached(["gdbus", "call", "--session", "--dest", exported.owner,
            "--object-path", "/org/spacesos/Notes", "--method", "org.gtk.Actions.Activate", action, "[]", "{}"]);
    }
}
