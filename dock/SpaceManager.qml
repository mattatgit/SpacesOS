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
    readonly property bool recovery: Quickshell.env("SPACES_DEVELOPMENT_RECOVERY") === "1"
    property int epoch: 0
    property var personalTask: null
    readonly property var activity: desktop.personal && current === "home" ? personalTask : null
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
        if (!["notes", "timestamp", "check"].includes(action) && !(recovery && action === "stop")) return;
        service.write(JSON.stringify({space: id, action, epoch}) + "\n");
    }
    function context(): void {
        // A synchronous guest request can still be running when the compositor
        // switches. Invalidate queued replies before requesting the new context.
        ++epoch;
        personalTask = null;
        activityOpen = false;
        status = {state: "", busy: !ready, connected: false, viewing: false};
        if (ready) service.write(JSON.stringify({action: "context", space: current, epoch}) + "\n");
    }
    function receive(data: var): void {
        if (!ready) {
            ready = true;
            context();
            return;
        }
        if (data.epoch !== epoch || (current !== "home" && current !== "development")) return;
        const opening = status.state === "Opening Notes";
        personalTask = current === "home" ? data.task ?? null : null;
        status = {state: data.state, connected: data.connected, viewing: data.viewing,
                  busy: data.busy, error: data.error};
        if (current === "development") {
            if (status.error) desktop.sidebarOpen = true;
            else if (opening && status.viewing) desktop.sidebarOpen = false;
        }
    }
    onCurrentChanged: context()
    readonly property Process service: Process {
        command: ["python3", "-B", Quickshell.shellPath("../development/manager.py")]
        running: manager.desktop.independent
        stdinEnabled: true
        stdout: SplitParser { onRead: line => manager.receive(JSON.parse(line)) }
        onExited: {
            manager.ready = false;
            manager.personalTask = null;
            manager.status = {state: "Unavailable", connected: false, busy: true,
                error: qsTr("The Development helper stopped. Reopen Spaces to reconnect.")};
        }
    }
}
