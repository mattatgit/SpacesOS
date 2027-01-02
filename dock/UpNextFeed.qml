import QtQuick
import Quickshell
import Quickshell.Io
import "IssueIndex.js" as Issues

QtObject {
    id: feed
    required property bool active
    required property bool interacting
    // Do not replace a target under the pointer or change a focused card
    // during an action. Deliver a changed snapshot after interaction ends.
    property var waiting: null
    signal replacing(var snapshot)
    readonly property int openSaved: rows.filter(r => saved.includes(r.number)).length
    function receive(snapshot) {
        waiting = null;
        if (JSON.stringify(snapshot) === JSON.stringify(rows)) return;
        if (interacting && rows.length) waiting = snapshot;
        else replacing(snapshot);
    }
    onInteractingChanged: if (!interacting && waiting) {
        const newest = waiting;
        waiting = null;
        replacing(newest);
    }
    required property var settings
    property var rows: []
    readonly property bool refreshing: reader.running
    property string state: "loading"
    property double retryAt: 0
    property var saved: {
        if (!settings) return [];
        try {
            const data = JSON.parse(settings.value("upNext/saved","[]"));
            if (Array.isArray(data)) return data.filter(n => Number.isSafeInteger(n) && n > 0);
        } catch (_) {}
        return [];
    }
    function favourite(n) {
        saved = saved.includes(n) ? saved.filter(v => v !== n) : [...saved,n];
        settings.setValue("upNext/saved", JSON.stringify(saved));
        settings.sync();
    }
    function refresh() {
        if (!active || reader.running || Date.now() < retryAt) return;
        reader.complete = false;
        reader.running = true;
    }
    property Timer poll: Timer {
        running: feed.active
        interval: 600000
        repeat: true
        onTriggered: feed.refresh()
    }
    onActiveChanged: {
        if (active) Qt.callLater(refresh);
        else reader.running = false;
    }
    Component.onCompleted: if (active) refresh()
    property Process reader: Process {
        property bool complete: false
        command: ["python3","-B",Quickshell.shellPath("../session/up_next.py")]
        stdout: SplitParser {
            onRead: line => {
                if (!feed.active) return;
                const reply = JSON.parse(line);
                if (reply.state === "cached" && feed.state !== "loading") return;
                if (reply.issues) {
                    feed.receive(reply.issues.map(Issues.describe));
                }
                if (reply.retry) feed.retryAt = Date.now() + reply.retry * 1000;
                feed.state = reply.state;
                feed.reader.complete = reply.state !== "cached";
            }
        }
        onExited: if (feed.active && !complete) feed.state = "offline"
    }
}
