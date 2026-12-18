import QtQuick
import Quickshell
import Quickshell.Io
import "PersonalTools.js" as PersonalTools

QtObject {
    id: manager
    required property DesktopState desktop
    readonly property string current: desktop.workspaceConfirmed && desktop.navigation.inside
        ? desktop.navigation.activeSpace.id : ""
    readonly property var environments: desktop.navigation.spaces
    property var status: ({state: "Unavailable", connected: false, busy: true})
    property bool ready: false
    property bool activityOpen: false
    readonly property var activity: desktop.personal ? status.task : null
    readonly property var personalTools: PersonalTools.catalogue(DesktopEntries.applications.values)
        .map(entry => ({id: entry.id, name: entry.name,
            icon: entry.icon.startsWith("/") ? "file://" + entry.icon : Quickshell.iconPath(entry.icon)}))

    function describe(id: string): var {
        const space = environments.find(item => item.id === id);
        if (!space) return null;
        const isolated = space.backend === "isolated";
        return {id, name: space.title, access: space.access, backend: space.backend,
            state: isolated ? status.state : "Running",
            connected: isolated ? status.connected : desktop.workspaceConfirmed,
            storage: space.storage, applications: applicationsFor(id),
            task: activity?.space === id ? activity : null};
    }
    function select(id: string): void {
        if (environments.some(space => space.id === id)) desktop.navigation.select(id);
    }
    function applicationsFor(id: string): var {
        if (id === "development") return [{id: "notes", name: qsTr("Notes"),
            icon: Qt.resolvedUrl("assets/files.png")}];
        if (id === "home" && desktop.personal) return personalTools;
        return [];
    }
    function launch(id: string, app: string): void {
        if (current !== id) return;
        if (id === "development" && app === "notes") {
            desktop.sidebarOpen = true;
            desktop.toolsOpen = false;
            send(id, "notes");
            return;
        }
        if (id !== "home" || !desktop.personal) return;
        if (app === "notes") Quickshell.execDetached(["gjs", Quickshell.shellPath("../session/notes.js")]);
        else if (personalTools.some(entry => entry.id === app)) {
            if (app === "firefox") Quickshell.execDetached(["firefox", "--new-window", "https://chatgpt.com/"]);
            else Quickshell.execDetached(["gtk-launch", app]);
        }
    }
    function send(id: string, action: string): void {
        if (!ready || status.busy || id !== "development") return;
        if (action === "check" ? current !== "home" : current !== id) return;
        service.write(JSON.stringify({space: id, action}) + "\n");
    }
    function context(): void {
        activityOpen = false;
        if (ready) service.write(JSON.stringify({action: "context", space: current}) + "\n");
    }
    onCurrentChanged: context()
    readonly property Process service: Process {
        command: ["python3", "-B", Quickshell.shellPath("../development/manager.py")]
        running: manager.desktop.independent
        stdinEnabled: true
        stdout: SplitParser {
            onRead: line => {
                const opening = manager.status.state === "Opening Notes";
                manager.status = JSON.parse(line);
                if (opening && manager.status.viewing && manager.current === "development")
                    manager.desktop.sidebarOpen = false;
                if (!manager.ready) {
                    manager.ready = true;
                    manager.context();
                }
                if (manager.status.error && manager.current === "development")
                    manager.desktop.sidebarOpen = true;
            }
        }
        onExited: {
            manager.ready = false;
            manager.status = {state: "Unavailable", connected: false, busy: true,
                error: qsTr("The Development helper stopped. Reopen Spaces to reconnect.")};
        }
    }
}
