import QtQuick
import QtQuick.Controls.Basic
import Quickshell
import Quickshell.Services.Notifications

FocusScope {
    id: card
    required property var stack
    required property Notification notice
    readonly property bool dark: stack.desktop.library.appearance === "dark"
    readonly property bool motion: !stack.desktop.reducedMotion
    readonly property color ink: dark ? "#ffffff" : "#212521"
    readonly property color secondary: dark ? "#a5aca7" : "#737b75"
    readonly property string title: notice?.summary || notice?.appName || qsTr("Notification")
    readonly property string body: notice?.body?.trim() || ""
    readonly property var commands: notice ? notice.actions.filter(a => a.identifier !== "default") : []
    readonly property var primary: notice?.actions.find(a => a.identifier === "default") ?? null
    readonly property bool engaged: visible && (hover.hovered || (stack.expanded && activeFocus) || more.opened)
    readonly property bool urgent: notice?.urgency === NotificationUrgency.Critical
    readonly property bool paused: engaged || !stack.permitted
    readonly property bool wrap: engaged && (body.length > 0 || titleText.truncated)
    property string stamp: ""
    property real remaining: 0
    property real started: 0
    property bool leaving: false
    property real reveal: 1
    width: stack.width
    height: 56 + (details.visible ? details.height + 10 : 0)
    y: stack.offset(card)
    x: (1 - reveal) * 40
    opacity: reveal
    visible: stack.expanded || stack.cards[0] === card
    enabled: !!notice && !leaving && stack.permitted
    activeFocusOnTab: true
    Accessible.role: Accessible.AlertMessage
    Accessible.name: [notice?.appName, title, body].filter(Boolean).join(". ")
    Accessible.onPressAction: if (primary) primary.invoke()
    Keys.onDeletePressed: dismiss()
    Keys.onReturnPressed: if (primary) primary.invoke()
    onEnabledChanged: if (!enabled && more.opened) more.close()
    onActiveFocusChanged: if (activeFocus && stack.expanded) {
        if (y < stack.contentY) stack.contentY = y;
        else if (y + height > stack.contentY + stack.height) stack.contentY = y + height - stack.height;
    }
    function dismiss(): void {
        if (leaving || !notice) return;
        manual = true;
        leaving = true;
        life.stop();
        if (motion) exitMotion.start();
        else notice.dismiss();
    }
    function resume(): void {
        if (paused || leaving || !notice || remaining <= 0) return;
        started = Date.now();
        life.interval = Math.max(1, Math.ceil(remaining));
        life.restart();
    }
    onPausedChanged: {
        if (paused && life.running) {
            life.stop();
            remaining = Math.max(1, remaining - (Date.now() - started));
        } else if (!paused) resume();
    }
    function renew(): void {
        if (!notice?.tracked) return;
        const fresh = !stack.cards.includes(card);
        stack.promote(card);
        life.stop();
        exitMotion.stop();
        manual = false;
        leaving = false;
        stamp = Qt.formatTime(new Date(), "HH:mm");
        minute.restart();
        entrance.stop();
        if (fresh && motion) entrance.start();
        else reveal = 1;
        const timeout = notice.expireTimeout;
        const reading = Math.max(2000, Math.min(30000, (title.length + body.length) * 55));
        remaining = timeout >= 0 ? timeout : urgent || notice.actions.length ? 0 : reading + (motion ? 100 : 0);
        resume();
    }
    Connections {
        target: card.notice
        function onClosed(): void { card.stack.remove(card); }
        function onAppIconChanged(): void { Qt.callLater(card.renew); }
        function onImageChanged(): void { Qt.callLater(card.renew); }
        function onHintsChanged(): void { Qt.callLater(card.renew); }
        function onSummaryChanged(): void { Qt.callLater(card.renew); }
        function onBodyChanged(): void { Qt.callLater(card.renew); }
        function onExpireTimeoutChanged(): void { Qt.callLater(card.renew); }
        function onActionsChanged(): void { Qt.callLater(card.renew); }
        function onUrgencyChanged(): void { Qt.callLater(card.renew); }
    }
    Timer { id: minute; interval: 60000 }
    Timer {
        id: life
        onTriggered: {
            if (!card.notice) return;
            card.leaving = true;
            if (card.motion) exitMotion.start();
            else card.notice.expire();
        }
    }
    NumberAnimation { id: entrance; target: card; property: "reveal"; from: 0; to: 1; duration: 100; easing.type: Easing.OutCubic }
    NumberAnimation {
        id: exitMotion; target: card; property: "reveal"; to: 0; duration: 50; easing.type: Easing.OutCubic
        onFinished: if (card.notice) {
            if (card.manual) card.notice.dismiss();
            else card.notice.expire();
        }
    }
    property bool manual: false
    HoverHandler { id: hover }
    Rectangle {
        anchors.fill: parent
        color: card.dark ? "#202420" : "#ffffff"
        radius: 16
        border.color: card.activeFocus ? "#9782ed" : card.urgent ? "#eb9237" : "transparent"
        border.width: card.activeFocus || card.urgent ? 1.5 : 0
    }
    TapHandler {
        gesturePolicy: TapHandler.ReleaseWithinBounds
        onTapped: event => {
            if (card.primary && (!buttons.visible || event.position.x < buttons.x))
                card.primary.invoke();
        }
    }
    Rectangle {
        x: 10; y: 10; width: 36; height: 36; radius: 10
        color: card.dark ? "#353b36" : "#efefef"
        Image {
            id: avatar
            anchors.fill: parent
            anchors.margins: 2
            source: {
                if (!card.notice) return "";
                const name = card.notice.appIcon;
                if (card.notice.image?.startsWith("image://")) return card.notice.image;
                return /^[A-Za-z0-9._-]+$/.test(name) && Quickshell.hasThemeIcon(name) ? Quickshell.iconPath(name) : "";
            }
            fillMode: Image.PreserveAspectFit; mipmap: true
        }
        Text {
            visible: avatar.status !== Image.Ready
            anchors.centerIn: parent; color: card.ink
            font.family: card.stack.desktop.fontFamily; font.pixelSize: 17; font.weight: Font.DemiBold
            text: (card.notice?.appName || card.title).slice(0,1).toUpperCase()
            textFormat: Text.PlainText
        }
    }
    Text {
        id: titleText
        x: 56; y: 6; height: 20
        width: Math.max(60, card.width - x - 14 - (buttons.visible ? buttons.width : 0))
        font.family: card.stack.desktop.fontFamily; font.pixelSize: 14; font.weight: Font.DemiBold
        verticalAlignment: Text.AlignVCenter
        color: card.ink; text: card.title; textFormat: Text.PlainText; elide: Text.ElideRight
    }
    Text {
        x: 56; y: 30; height: 16; width: titleText.width
        font.family: card.stack.desktop.arloFamily; font.pixelSize: 12; font.weight: Font.Medium
        color: card.secondary; text: minute.running ? qsTr("Just now") : card.stamp
        verticalAlignment: Text.AlignVCenter
    }
    Text {
        id: details
        visible: card.wrap
        x: 56; y: 52; width: parent.width - 72
        font.family: card.stack.desktop.fontFamily; font.pixelSize: 13
        color: card.ink; text: [titleText.truncated ? card.title : "",card.body].filter(Boolean).join("\n")
        textFormat: Text.PlainText; wrapMode: Text.Wrap; maximumLineCount: 5; elide: Text.ElideRight
    }
    component Action: Button {
        height: 28; width: Math.min(92,implicitWidth)
        hoverEnabled: true
        leftPadding: 10; rightPadding: 10
        background: Rectangle {
            radius: 8
            color: parent.hovered || parent.visualFocus ? (card.dark ? "#434744" : "#ebebeb")
                : card.dark ? "#191c19" : "#f6f7f6"
            border.width: parent.visualFocus ? 1 : 0; border.color: "#9476e7"
        }
        contentItem: Text {
            horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
            font.family: card.stack.desktop.arloFamily; font.pixelSize: 12
            text: parent.text; textFormat: Text.PlainText; elide: Text.ElideRight; color: card.ink
        }
    }
    Row {
        id: buttons
        visible: card.engaged
        anchors.right: parent.right; anchors.rightMargin: 10
        y: 14; spacing: 5
        Repeater {
            model: card.commands.slice(0,card.commands.length > 2 ? 1 : 2)
            Action {
                required property var modelData
                text: modelData.text
                onClicked: modelData.invoke()
            }
        }
        Action {
            visible: card.commands.length > 2; text: qsTr("More")
            onClicked: more.open()
            Menu {
                id: more
                popupType: Popup.Window
                Instantiator {
                    model: card.commands.slice(1)
                    MenuItem {
                        required property var modelData
                        text: modelData.text; onTriggered: modelData.invoke()
                    }
                    onObjectAdded: (i, item) => more.insertItem(i,item)
                    onObjectRemoved: (i, item) => more.removeItem(item)
                }
            }
        }
        Action {
            width: 28; text: "×"
            Accessible.name: qsTr("Dismiss notification")
            onClicked: card.dismiss()
        }
    }
}
