import QtQuick
import QtQuick.Effects

// One scroll position for the whole conversation. Layout records contain
// text and measurements only. The scene owns at most one viewport of rows.
Item {
    id: thread
    required property DockState dockState
    required property var profile
    required property string family
    required property bool opened
    required property real inset
    property Item backdrop
    readonly property var controller: dockState.arlo
    readonly property var tasks: controller?.tasks ?? []
    readonly property int gap: 16
    readonly property int gutter: 48
    readonly property int fade: Math.min(58, Math.floor(height / 4))
    readonly property real columnWidth: width - 2 * gutter
    readonly property alias delegates: pool
    readonly property alias scroll: scroll
    readonly property real total: rows.length ? rows[rows.length - 1].end + gap : 0
    readonly property real endY: Math.max(0, scroll.contentHeight - height)
    readonly property real origin: scroll.contentHeight - total + lift
    readonly property bool fading: visible && scroll.contentY > 0 && fade > 0
    property var rows: []
    property bool following: true
    property bool pendingSend: false
    property real lift: 0
    property bool ready: false
    signal returnFocus()
    visible: opened && rows.length > 0

    // Match the wrapped text and actual action widths in the painted row.
    // Only new or changed messages need another layout on a service update.
    ArloRow {
        id: measure
        visible: false
        enabled: false
        width: thread.columnWidth
        dockState: thread.dockState
        family: thread.family
        profile: thread.profile
    }

    function layout(remeasure: bool): void {
        if (!ready || !opened || columnWidth <= 0) return;
        const result = [];
        let top = 0;
        function append(task, assistant, text, action = "", secondary = "") {
            const prior = rows[result.length];
            let h;
            if (!remeasure && prior && prior.text === text && prior.action === action && prior.secondary === secondary) {
                h = prior.h;
            } else {
                measure.action = action;
                measure.secondary = secondary;
                measure.message = text;
                h = Math.max(dockState.profile, measure.textHeight);
            }
            result.push({id:task.id, assistant, text, action, secondary, top, h, end:top + h});
            top += h + gap;
        }
        const last = tasks[tasks.length - 1];
        for (const task of tasks) {
            append(task, false, task.request);
            const working = task.state === "working";
            if (working && !task.result) continue;
            const retry = ["cancelled", "failed", "interrupted"].includes(task.state);
            const confirm = task === last && controller.confirming && !working;
            let text = task.result || "";
            if (task.scope === "chat" && retry) {
                const status = {cancelled: qsTr("Cancelled"), interrupted: qsTr("Interrupted"), failed: qsTr("Failed")};
                text += (text ? "\n\n" : "") + status[task.state];
            }
            append(task, true, text,
                confirm ? qsTr("Confirm") : working ? qsTr("Cancel") : retry ? qsTr("Retry") : task.canUndo ? qsTr("Undo") : "",
                confirm ? qsTr("Cancel") : task.scope === "home/tools" ? qsTr("Show Tools") : "");
        }

        // A reply can also retire Undo on an older task, changing how
        // its text wraps. Keep the first visible message at its offset.
        const anchor = following ? -1 : first;
        const oldRow = rows[anchor];
        const newRow = result[anchor];
        const offset = oldRow ? scroll.contentY - oldRow.top : 0;
        const before = rows[rows.length - 1];
        const after = result[result.length - 1];
        const sent = pendingSend && after && before?.id !== after.id;
        const answered = before && !before.assistant && after?.id === before.id && after.assistant;
        const added = top - total;
        if (sent || !after) pendingSend = false;
        rows = result;
        if (following) scroll.contentY = endY;
        else if (oldRow && newRow && oldRow.id === newRow.id && oldRow.assistant === newRow.assistant)
            scroll.contentY = Math.min(endY, Math.max(0, newRow.top + offset));
        // A synchronous answer and its prompt travel together. A streamed
        // answer opens a slot once, on its first text, not for every token.
        if ((sent || answered) && following && added > 0 && !dockState.reducedMotion) {
            rise.stop();
            lift += Math.min(added, height * 2);
            rise.start();
        }
    }
    function reset(): void {
        rise.stop();
        lift = 0;
        pendingSend = false;
        following = true;
        rows = [];
        measure.message = "";
        if (opened) layout(true);
    }
    Component.onCompleted: { ready = true; reset(); }
    onOpenedChanged: if (ready) reset()
    onTasksChanged: layout(false)
    onColumnWidthChanged: layout(true)
    onFamilyChanged: layout(true)
    onHeightChanged: if (ready && following) scroll.contentY = endY
    Connections {
        target: thread.controller
        ignoreUnknownSignals: true
        function onConfirmingChanged() { thread.layout(false); }
        function onThreadIdChanged() { thread.reset(); }
    }
    Connections {
        target: thread.dockState
        function onProfileChanged() { thread.layout(true); }
        function onReducedMotionChanged() {
            if (thread.dockState.reducedMotion) thread.settle();
        }
    }
    NumberAnimation { id: rise; target: thread; property: "lift"; to: 0; duration: 250; easing.type: Easing.OutCubic }

    function settle(): void { rise.stop(); lift = 0; }
    function seek(y: real): void {
        settle();
        scroll.cancelFlick();
        scroll.contentY = Math.max(0, Math.min(endY, y));
        following = scroll.contentY >= endY - 1;
    }
    function toBottom(): void { seek(endY); }
    Shortcut { sequence: "PgUp"; enabled: thread.visible; onActivated: thread.seek(scroll.contentY - thread.height * 0.8) }
    Shortcut { sequence: "PgDown"; enabled: thread.visible; onActivated: thread.seek(scroll.contentY + thread.height * 0.8) }
    Shortcut { sequence: "Ctrl+Home"; enabled: thread.visible; onActivated: thread.seek(0) }
    Shortcut { sequence: "Ctrl+End"; enabled: thread.visible; onActivated: thread.toBottom() }

    function dispatch(id: int, secondary: bool): void {
        if (!opened || !dockState.arloOpen || !controller.personal || !controller.online) return;
        const task = controller.tasks.find(t => t.id === id);
        if (!task) return;
        if (controller.busy) {
            if (!secondary && task.state === "working") controller.send("cancel", {id});
            else return;
        } else if (controller.confirming) {
            if (controller.latest?.id !== id) return;
            pendingSend = true;
            toBottom();
            controller.send("ask", {text: secondary ? "Cancel" : "Confirm"});
        } else if (secondary) {
            if (task.scope !== "home/tools") return;
            controller.opened = false;
            dockState.activate("tools");
            return;
        } else if (task.canUndo || ["failed", "cancelled", "interrupted"].includes(task.state)) {
            pendingSend = true;
            toBottom();
            controller.send(task.canUndo ? "undo" : "retry", {id});
        } else return;
        returnFocus();
    }

    // Round-robin slots keep a visible row (including its pointer grab)
    // in the same delegate when a neighbour leaves the viewport.
    readonly property int first: {
        const above = scroll.contentY - origin;
        let low = 0, high = rows.length;
        while (low < high) {
            const middle = (low + high) >> 1;
            if (rows[middle].end <= above) low = middle + 1;
            else high = middle;
        }
        return low;
    }
    function fromEnd(n: int): Item {
        const position = rows.length - n;
        return position >= first && pool.count && position < first + pool.count
            ? pool.itemAt(position % pool.count) : null;
    }
    Item {
        id: viewport
        width: parent.width
        height: Math.max(0, thread.height - thread.gap)
        clip: true
        layer.enabled: thread.fading
        layer.effect: MultiEffect {
            maskEnabled: true
            maskSource: edge
            maskThresholdMin: 0.5
            maskSpreadAtMin: 1
        }
        Flickable {
            id: scroll
            width: parent.width
            height: thread.height
            contentWidth: width
            contentHeight: Math.max(height, thread.total + thread.fade)
            flickableDirection: Flickable.VerticalFlick
            boundsBehavior: Flickable.StopAtBounds
            acceptedButtons: Qt.NoButton
            // Change the position before the window polishes its blur
            // mask. Honour high-resolution touchpad deltas directly.
            WheelHandler {
                acceptedDevices: PointerDevice.Mouse | PointerDevice.TouchPad
                onWheel: event => {
                    const dy = event.pixelDelta.y || event.angleDelta.y * (thread.dockState.profile + thread.gap) / 120;
                    if (dy) {
                        event.accepted = true;
                        thread.seek(scroll.contentY - dy);
                    }
                }
            }
            onMovementStarted: { thread.settle(); thread.following = false; }
            onMovementEnded: thread.following = contentY >= thread.endY - 1
            Repeater {
                id: pool
                // Keep the pool stable as the thread grows. Appending a
                // reply must not recycle every visible row or its selection.
                model: thread.rows.length ? Math.ceil(thread.height / (thread.dockState.profile + thread.gap)) + 2 : 0
                ArloRow {
                    id: row
                    required property int index
                    readonly property int position: index + Math.ceil((thread.first - index) / Math.max(1, pool.count)) * pool.count
                    readonly property var record: thread.rows[position] ?? null
                    objectName: assistant ? "arlo-reply" : "arlo-request"
                    x: thread.gutter
                    y: thread.origin + (record?.top ?? 0)
                    dockY: y - scroll.contentY - thread.height
                    viewportHeight: thread.height
                    width: thread.columnWidth
                    height: record?.h ?? 0
                    visible: !!record && dockY < -thread.gap && dockY + height > -thread.height
                    enabled: visible && dockY + height > -thread.height + 6 && opacity > 0
                    opacity: Math.min(1, Math.max(0, -dockY / Math.min(60, Math.max(1, height))))
                    taskId: record?.id ?? -1
                    assistant: record?.assistant ?? false
                    message: record?.text ?? ""
                    action: record?.action ?? ""
                    secondary: record?.secondary ?? ""
                    onActivated: thread.dispatch(taskId, false)
                    onSecondaryActivated: thread.dispatch(taskId, true)
                    dockState: thread.dockState
                    family: thread.family
                    profile: thread.profile
                    backdrop: thread.backdrop
                    inset: thread.inset
                }
            }
        }
    }
    // The top edge softens only the shell's own rendered text and glass.
    // The first message has room to clear it at the beginning of the thread.
    Rectangle {
        id: edge
        visible: false
        anchors.fill: viewport
        layer.enabled: thread.fading
        gradient: Gradient {
            GradientStop { position: 0; color: "transparent" }
            GradientStop { position: thread.fade / Math.max(1, thread.height); color: "white" }
        }
    }
    ShaderEffectSource {
        id: sample
        visible: false
        sourceItem: thread.fading ? scroll : null
        sourceRect: Qt.rect(0, 0, width, height)
        width: thread.width; height: thread.fade
    }
    Rectangle {
        id: softEdge
        visible: false
        width: thread.width; height: thread.fade
        layer.enabled: thread.fading
        gradient: Gradient {
            GradientStop { position: 0; color: "transparent" }
            GradientStop { position: 0.36; color: "#88ffffff" }
            GradientStop { position: 1; color: "transparent" }
        }
    }
    MultiEffect {
        visible: thread.fading
        width: thread.width; height: thread.fade
        source: sample
        autoPaddingEnabled: false
        blurEnabled: true; blurMax: 8; blur: 0.55
        maskEnabled: true; maskSource: softEdge
        maskThresholdMin: 0.5; maskSpreadAtMin: 1
    }
}
