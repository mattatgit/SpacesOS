import QtQuick
import QtQuick.Controls.Basic

Item {
    id: input
    required property DockState dockState
    required property var profile
    required property string family
    required property real availableHeight
    property Item backdrop: null
    property real inset: 8
    readonly property var controller: dockState.arlo
    readonly property var latest: controller?.latest ?? null
    readonly property var undoable: controller?.tasks.slice().reverse().find(task => task.canUndo && (!latest?.scope || latest.scope === task.scope)) ?? null
    readonly property bool busy: !!controller?.busy
    readonly property bool retryable: ["failed", "cancelled", "interrupted"].includes(latest?.state)
    readonly property bool expanded: visible && !!latest && !historyOpen
    readonly property int gap: 16
    readonly property int rowLimit: Math.max(height, Math.floor((availableHeight - height - 62) / 2))
    readonly property real stackHeight: height + (expanded ? request.height + reply.height + 2 * gap : 0)
    readonly property Item requestTarget: expanded ? request : null
    readonly property Item replyTarget: expanded ? reply : null
    property bool historyOpen: false
    property bool recovering: false
    property real sent: 1
    property real answered: 1
    property int previousId: -1
    property bool previousBusy: false
    implicitWidth: profile.width
    implicitHeight: dockState.profile
    objectName: "arlo-input"

    function focusInput(): void {
        if (!visible || historyOpen) return;
        field.forceActiveFocus(Qt.OtherFocusReason);
        field.cursorPosition = field.length;
    }
    function toggleHistory(): void {
        historyOpen = !historyOpen;
        if (!historyOpen) focusInput();
    }
    function newConversation(): void {
        controller.selectConversation(0, controller.cloud && controller.connected);
        historyOpen = false;
        focusInput();
    }
    function updateExchange(animate: bool): void {
        const id = latest?.id ?? -1;
        const working = latest?.state === "working" && !latest?.result;
        const move = animate && visible && !historyOpen && !dockState.reducedMotion;
        if (id !== previousId || !animate) {
            sendTransition.stop();
            replyTransition.stop();
            sent = move && working ? 0 : 1;
            answered = working ? 0 : 1;
            if (!sent) sendTransition.start();
        } else if (previousBusy && !working) {
            if (move) replyTransition.start();
            else answered = 1;
        }
        previousId = id;
        previousBusy = working;
    }
    onLatestChanged: updateExchange(true)
    Connections {
        target: input.controller
        function onThreadIdChanged() {
            // The selected draft arrives after the menu has returned focus.
            if (input.controller.threadId) Qt.callLater(input.focusInput);
        }
        function onErrorChanged() {
            if (!input.visible) return;
            if (input.controller.error) {
                input.recovering = !input.controller.online;
                input.historyOpen = true;
            } else if (input.recovering && input.controller.online) {
                input.recovering = false;
                input.historyOpen = false;
                input.focusInput();
            }
        }
    }
    onVisibleChanged: {
        recovering = visible && !!controller?.error && !controller?.online;
        historyOpen = visible && !!controller?.error;
        updateExchange(false);
        if (visible) Qt.callLater(focusInput);
        else field.focus = false;
    }
    NumberAnimation { id: sendTransition; target: input; property: "sent"; to: 1; duration: 235; easing.type: Easing.OutCubic }
    NumberAnimation { id: replyTransition; target: input; property: "answered"; to: 1; duration: 250; easing.type: Easing.OutCubic }
    Shortcut { sequence: "Ctrl+H"; enabled: input.visible; onActivated: input.toggleHistory() }
    Shortcut { sequence: "Ctrl+N"; enabled: input.visible && !!input.controller?.threadId; onActivated: input.newConversation() }

    ArloRow {
        id: request
        objectName: "arlo-request"
        visible: input.expanded
        width: parent.width
        y: -(height + input.gap) * input.sent - (reply.height + input.gap) * input.answered
        materialOpacity: input.sent
        dockState: input.dockState; profile: input.profile; family: input.family
        message: input.latest?.request ?? ""
        maxHeight: input.rowLimit
        backdrop: input.backdrop; inset: input.inset
    }
    ArloRow {
        id: reply
        z: input.busy ? 1 : 0
        objectName: "arlo-reply"
        visible: input.expanded
        width: parent.width
        y: -(height + input.gap) * input.answered
        materialOpacity: input.answered
        opacity: input.sent
        dockState: input.dockState; profile: input.profile; family: input.family
        assistant: true
        message: {
            const result = input.latest?.result || "";
            if (input.busy) return result || qsTr("Thinking …");
            if (input.latest?.scope === "chat" && input.retryable)
                return result + (result ? "\n\n" : "") + ({cancelled: qsTr("Cancelled"), interrupted: qsTr("Interrupted"), failed: qsTr("Failed")})[input.latest.state];
            return result;
        }
        maxHeight: input.rowLimit
        backdrop: input.backdrop; inset: input.inset
        readonly property bool confirm: !!input.controller?.confirming && !input.busy
        secondary: confirm ? qsTr("Cancel") : input.latest?.scope === "home/tools" ? qsTr("Show Tools") : ""
        onSecondaryActivated: {
            if (confirm) input.controller.send("ask", {text: "Cancel"});
            else {
                input.controller.opened = false;
                input.dockState.activate("tools");
            }
        }
        action: confirm ? qsTr("Confirm") : input.busy ? qsTr("Cancel") : input.retryable ? qsTr("Retry") : input.undoable ? qsTr("Undo") : ""
        onActivated: {
            if (confirm) input.controller.send("ask", {text: "Confirm"});
            else if (input.busy) input.controller.send("cancel", {id: input.latest.id});
            else if (input.retryable) input.controller.send("retry", {id: input.latest.id});
            else if (input.undoable) input.controller.send("undo", {id: input.undoable.id});
            input.focusInput();
        }
    }

    ArloRow {
        id: composer
        objectName: "arlo-composer"
        anchors.fill: parent
        composer: true
        materialOpacity: 0
        opacity: input.historyOpen ? 1 : input.answered
        dockState: input.dockState; profile: input.profile; family: input.family
        onHistoryRequested: input.toggleHistory()
        Button {
            id: mode
            objectName: "arlo-mode"
            anchors.right: parent.right; anchors.rightMargin: 12
            anchors.verticalCenter: parent.verticalCenter
            visible: !!input.controller?.cloud
            width: visible ? implicitWidth : 0
            text: qsTr("ChatGPT")
            font.family: input.family; font.pixelSize: 12
            Accessible.name: text + qsTr(" · Choose conversation mode")
            height: 32
            onClicked: input.toggleHistory()
            contentItem: Text { text: mode.text; font: mode.font; color: "white"; verticalAlignment: Text.AlignVCenter }
            background: Rectangle { radius: 8; color: input.dockState.materials
                ? (mode.hovered ? "#99000000" : "#55000000") : (mode.hovered ? "#45ffffff" : "#25000000") }
        }
        ScrollView {
            padding: 0
            x: composer.textX; y: 8
            width: mode.x - x - 8
            height: parent.height - 16
            clip: true
            contentWidth: availableWidth
            ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
            TextArea {
                id: field
                objectName: "arlo-field"
                Accessible.name: qsTr("Ask Arlo")
                placeholderText: input.busy ? "" : input.controller?.stopped ? qsTr("Arlo is offline")
                    : !input.controller?.online || !input.controller?.threadId
                    ? qsTr("Connecting to Arlo…") : input.controller.cloud
                    ? (input.controller.matching ? qsTr("Ask Arlo") : qsTr("Reconnect to reply")) : qsTr("What can I change?")
                placeholderTextColor: "#d9ffffff"
                padding: 0
                leftPadding: 0; rightPadding: 0
                verticalAlignment: TextEdit.AlignVCenter
                textFormat: TextEdit.PlainText
                wrapMode: TextEdit.Wrap
                font.family: input.family; font.pixelSize: 13; font.weight: Font.Medium
                color: "white"; selectionColor: "#476768"
                background: null
                text: input.controller?.draft ?? ""
                readOnly: !input.controller?.online || !input.controller?.threadId || input.busy || (!!input.controller.cloud && !input.controller.matching)
                onTextChanged: {
                    if (!activeFocus || readOnly || text === input.controller.draft) return;
                    input.controller.edit(text);
                }
                Keys.onPressed: event => {
                    if (event.key === Qt.Key_Escape) {
                        input.controller.opened = false;
                        event.accepted = true;
                    } else if ((event.key === Qt.Key_Return || event.key === Qt.Key_Enter)
                               && !(event.modifiers & Qt.ShiftModifier)) {
                        if (!readOnly && text.trim()) {
                            input.historyOpen = false;
                            input.controller.ask();
                        }
                        event.accepted = true;
                    }
                }
            }
        }
    }
}
