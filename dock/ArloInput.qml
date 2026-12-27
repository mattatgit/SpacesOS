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
    readonly property bool busy: !!controller?.busy
    readonly property bool expanded: visible && !!latest && !historyOpen
    readonly property alias conversation: conversation
    readonly property real stackHeight: height + (expanded ? Math.min(conversation.height, conversation.total) : 0)
    readonly property bool waiting: expanded && latest?.state === "working" && !latest.result
    readonly property Item requestTarget: expanded ? conversation.fromEnd(waiting ? 1 : 2) : null
    readonly property Item replyTarget: expanded ? waiting ? status : conversation.fromEnd(1) : null
    property bool historyOpen: false
    property bool recovering: false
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
    Connections {
        target: input.controller
        function onThreadIdChanged() {
            // The selected draft arrives after the menu has returned focus.
            if (input.controller.threadId) Qt.callLater(input.focusInput);
        }
        function onErrorChanged() {
            if (!input.visible) return;
            if (input.controller.error) {
                conversation.pendingSend = false;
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
        if (visible) Qt.callLater(focusInput);
        else field.focus = false;
    }
    Shortcut { sequence: "Ctrl+H"; enabled: input.visible; onActivated: input.toggleHistory() }
    Shortcut { sequence: "Ctrl+N"; enabled: input.visible && !!input.controller?.threadId; onActivated: input.newConversation() }

    ArloThread {
        id: conversation
        opened: input.visible && !input.historyOpen
        anchors.bottom: parent.top
        anchors.horizontalCenter: parent.horizontalCenter
        width: input.width + 2 * gutter
        height: Math.max(0, input.availableHeight - input.inset - input.height - 8)
        dockState: input.dockState
        profile: input.profile
        family: input.family
        backdrop: input.backdrop
        inset: input.inset
        onReturnFocus: input.focusInput()
    }
    ArloRow {
        id: status
        visible: input.waiting
        z: 1
        width: parent.width
        inlineStatus: true
        assistant: true
        taskId: input.latest?.id ?? -1
        dockState: input.dockState; profile: input.profile; family: input.family
        message: qsTr("Thinking …")
        action: qsTr("Cancel")
        onActivated: {
            if (input.waiting) input.controller.send("cancel", {id: taskId});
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
                    } else if (input.expanded && event.modifiers === Qt.ControlModifier
                               && (event.key === Qt.Key_Home || event.key === Qt.Key_End)) {
                        // TextArea claims these editing shortcuts before Shortcut.
                        conversation.seek(event.key === Qt.Key_Home ? 0 : conversation.endY);
                        event.accepted = true;
                    } else if ((event.key === Qt.Key_Return || event.key === Qt.Key_Enter)
                               && !(event.modifiers & Qt.ShiftModifier)) {
                        if (!readOnly && text.trim()) {
                            input.historyOpen = false;
                            conversation.pendingSend = true;
                            conversation.toBottom();
                            input.controller.ask();
                        }
                        event.accepted = true;
                    }
                }
            }
        }
    }
}
