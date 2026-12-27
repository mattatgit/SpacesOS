import QtQuick
import "PersonalTools.js" as Tools
import Quickshell
import Quickshell.Io

Process {
    id: feed
    required property DesktopState desktop
    property bool safe: false
    property bool ownsWormhole: false
    readonly property bool wormholeRunning: safe && desktop.kwinLogin && desktop.personal
        && desktop.oneOutput && ownsWormhole
    property var clients: []
    readonly property var windows: safe && desktop.kwinLogin && desktop.personal && desktop.oneOutput
        ? clients.map(w => ({client:w, app:Tools.homeId(w, desktop.catalogue.installed, desktop.chatClient.config)}))
            .filter(w => !!w.app) : []
    // Keep the exact frontmost Home target through the gesture. Only a
    // single unblocked toplevel can offer a normal close.
    function target(id: string): var {
        const group = windows.filter(w => w.app === id);
        if (!group.length || group.some(w => w.client.blocked)) return null;
        const client = group[0].client;
        return Object.assign({}, client, {closeable: group.length === 1 && client.closeable});
    }
    function perform(action: string, id: string, selected: var): void {
        if (!selected || operation.running || !["front", "quit"].includes(action)
                || JSON.stringify(selected) !== JSON.stringify(target(id))) return;
        desktop.yieldTools();
        operation.command = ["python3", "-B", Quickshell.shellPath("../session/kwin/window_action.py"), action];
        operation.running = true;
        operation.write(JSON.stringify(selected) + "\n");
    }
    readonly property Process operation: Process { stdinEnabled: true }
    property var ids: []
    property bool background: false
    readonly property string heading: {
        if (!safe || !desktop.personal || background) return "";
        for (const raw of ids) {
            const key = raw.replace(/\.desktop$/i, "").toLowerCase();
            if (!key) continue;
            if (key === "org.spacesos.notes") return qsTr("Notes");
            if (key === "chatgpt" || key.startsWith("chatgpt (")) return qsTr("ChatGPT");
            const apps = desktop.catalogue.installed;
            const exact = apps.find(app => app.id.toLowerCase() === key);
            if (exact) return exact.name;
            const matches = apps.filter(app => app.wmClass?.toLowerCase() === key);
            if (matches.length === 1) return matches[0].name;
        }
        return "";
    }
    command: ["python3", "-B", Quickshell.shellPath("../session/kwin/focus.py")]
    running: desktop.kwinLogin && desktop.initialized
    // Coalesce the brief null focus between two client activations.
    readonly property Timer clear: Timer { interval: 55; onTriggered: feed.ids = [] }
    stdout: SplitParser {
        onRead: line => {
            const event = JSON.parse(line);
            if ("wormhole" in event) {
                feed.ownsWormhole = event.wormhole;
                return;
            }
            const changed = feed.safe !== event.safe;
            feed.safe = event.safe;
            if (JSON.stringify(feed.clients) !== JSON.stringify(event.clients))
                feed.clients = event.clients;
            if (!changed && JSON.stringify(feed.ids) === JSON.stringify(event.ids)) {
                clear.stop();
                return;
            }
            clear.stop();
            if (!event.safe) feed.ids = [];
            else if (event.ids.some(id => !!id)) {
                feed.ids = event.ids;
                feed.background = false;
            } else clear.restart();
        }
    }
    onExited: { safe = false; clients = []; ids = []; ownsWormhole = false; }
}
