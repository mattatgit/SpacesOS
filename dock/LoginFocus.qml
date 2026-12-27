import QtQuick
import Quickshell
import Quickshell.Io

Process {
    id: feed
    required property DesktopState desktop
    property bool safe: false
    property bool ownsWormhole: false
    readonly property bool wormholeRunning: safe && desktop.kwinLogin && desktop.personal
        && desktop.oneOutput && ownsWormhole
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
            feed.safe = event.safe;
            clear.stop();
            if (!event.safe) feed.ids = [];
            else if (event.ids.some(id => !!id)) {
                feed.ids = event.ids;
                feed.background = false;
            } else clear.restart();
        }
    }
    onExited: { safe = false; ids = []; ownsWormhole = false; }
}
