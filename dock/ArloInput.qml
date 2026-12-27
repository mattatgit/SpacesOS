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
    readonly property bool waiting: expanded && latest?.state === "working" && !latest.result
    property bool submitting: false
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
            // A local command can arrive already complete. Animate that
            // send too, without replaying a thread opened from History.
            const rise = move && submitting && id !== -1;
            submitting = false;
            sent = rise ? 0 : 1;
            answered = working || rise ? 0 : 1;
            if (rise) {
                sendTransition.start();
                if (!working) replyTransition.start();
            }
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
            input.submitting = false;
            if (input.controller.threadId) Qt.callLater(input.focusInput);
        }
        function onErrorChanged() {
            if (!input.visible) return;
            if (input.controller.error) {
                input.submitting = false;
                input.recovering = !input.controller.online;
                input.historyOpen = true;
            } else if (input.recovering && input.controller.online) {
                input.recovering = false;
                input.historyOpen = false;
                input.focusInput();
            }
        }
    }
    Connections {
        target: input.dockState
        function onReducedMotionChanged() {
            if (input.dockState.reducedMotion) input.updateExchange(false);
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

    // The message stack rises from behind the top edge of the dock.
    // Keep its origin at the composer for blur-region and hit testing.
    Item {
        anchors.bottom: parent.top
        anchors.horizontalCenter: parent.horizontalCenter
        width: input.width + 96
        height: Math.max(0, input.availableHeight - input.height)
        clip: true
        Item {
            id: messages
            anchors.top: parent.bottom
            anchors.horizontalCenter: parent.horizontalCenter
            width: input.width
        }
    }

    ArloRow {
        id: request
        parent: messages
        objectName: "arlo-request"
        visible: input.expanded
        width: parent.width
        y: -(height + input.gap) * input.sent - (reply.height + input.gap) * input.answered
        opacity: input.sent
        dockState: input.dockState; profile: input.profile; family: input.family
        message: input.latest?.request ?? ""
        maxHeight: input.rowLimit
        backdrop: input.backdrop; inset: input.inset
    }
    ArloRow {
        id: reply
        parent: inlineStatus ? input : messages
        inlineStatus: input.waiting
        z: inlineStatus ? 1 : 0
        objectName: "arlo-reply"
        visible: input.expanded
        width: parent.width
        // A fast result follows its prompt, never passing through it.
        y: inlineStatus ? 0 : Math.min(0, Math.max(request.y + request.height + input.gap,
            -(height + input.gap) * input.answered))
        opacity: inlineStatus ? input.sent : input.answered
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

    Item {
        id: composer
        objectName: "arlo-composer"
        anchors.fill: parent
        readonly property var box: input.profile.icons[0]
        readonly property real textX: input.profile.dividers[0] + 16

        // Only the hit target lives on the keyboard surface. The pixels
        // underneath belong to MainDock for the whole conversation.
        ToolButton {
            id: history
            objectName: "arlo-history"
            x: composer.box[0]; y: composer.box[1]
            width: composer.box[2]; height: width
            Accessible.name: qsTr("Arlo history and new conversation")
            property bool deliberateHover: false
            onHoveredChanged: if (!hovered && visible) deliberateHover = true
            onVisibleChanged: if (!visible) deliberateHover = false
            ToolTip.visible: (hovered && deliberateHover) || visualFocus
            ToolTip.delay: 450
            ToolTip.text: qsTr("History and new conversation · Ctrl+H")
            onClicked: input.toggleHistory()
            background: Rectangle {
                color: "transparent"; radius: 10
                border.width: history.visualFocus || (history.hovered && history.deliberateHover) ? 1 : 0
                border.color: "#ddffffff"
            }
            contentItem: Item {}
        }
        DockDivider {
            centerX: input.profile.dividers[0]
            dockState: input.dockState
            source: "assets/" + input.profile.divider
            opacity: 0 // MainDock keeps the visible divider.
        }
        Button {
            id: mode
            objectName: "arlo-mode"
            anchors.right: parent.right; anchors.rightMargin: 12
            anchors.verticalCenter: parent.verticalCenter
            visible: !!input.controller?.cloud && !input.waiting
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
            opacity: input.waiting ? 0 : 1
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
                readonly property bool localHint: !length && !preeditText && !readOnly && !input.controller?.cloud
                placeholderText: input.busy ? "" : input.controller?.stopped ? qsTr("Arlo is offline")
                    : !input.controller?.online || !input.controller?.threadId
                    ? qsTr("Connecting to Arlo…") : input.controller.cloud
                    ? (input.controller.matching ? qsTr("Ask Arlo") : qsTr("Reconnect to reply")) : qsTr("Can Arlo help you?")
                placeholderTextColor: localHint ? "#99ffffff" : "#d9ffffff"
                padding: 0
                leftPadding: 0; rightPadding: 0
                verticalAlignment: TextEdit.AlignVCenter
                textFormat: TextEdit.PlainText
                wrapMode: TextEdit.Wrap
                font.family: input.family; font.pixelSize: 13
                font.weight: localHint ? Font.Normal : Font.Medium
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
                            input.submitting = true;
                            input.controller.ask();
                        }
                        event.accepted = true;
                    }
                }
            }
        }
    }
}
