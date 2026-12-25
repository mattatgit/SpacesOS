import QtQuick
import QtQuick.Effects
import QtQuick.Controls.Basic

// The composer and both messages use the same measurements and glass as the dock.
Item {
    id: row
    required property DockState dockState
    required property var profile
    required property string family
    property Item backdrop: null
    property real inset: 8
    property bool assistant: false
    property bool composer: false
    property string message: ""
    property string secondary: ""
    signal secondaryActivated()
    property string action: ""
    property real materialOpacity: 1
    property real maxHeight: 120
    readonly property real dividerX: profile.dividers[0]
    readonly property real textX: dividerX + 16
    readonly property real centreX: profile.icons[0][0] + profile.icons[0][2] / 2
    signal activated()
    signal historyRequested()
    implicitHeight: composer ? dockState.profile
        : Math.max(dockState.profile, Math.min(maxHeight, label.implicitHeight + 24))

    DockSurface {
        anchors.fill: parent
        backdrop: row.backdrop
        bottomOffset: row.inset - row.y + row.dockState.profile - row.height
        visible: row.materialOpacity > 0
        opacity: row.materialOpacity
        material: row.dockState.materials?.paint("arlo") ?? null
        tint: row.dockState.materials ? "#323232" : row.profile.tint; outline: row.profile.outline; shadowColor: row.profile.shadow
    }

    Image {
        visible: row.assistant
        x: row.profile.icons[0][0]
        anchors.verticalCenter: parent.verticalCenter
        width: row.profile.icons[0][2]; height: width
        source: "assets/bot.png"
        fillMode: Image.PreserveAspectFit; mipmap: true
    }

    ToolButton {
        id: portrait
        objectName: row.composer ? "arlo-history" : "arlo-portrait"
        visible: !row.assistant
        enabled: row.composer
        x: row.centreX - width / 2 - (account.visible ? 1 : 0)
        anchors.verticalCenter: parent.verticalCenter
        width: account.visible ? 40 : row.profile.icons[0][2]
        height: width; padding: account.visible ? 4 : 0
        Accessible.name: qsTr("Arlo history and new conversation")
        // Opening Arlo leaves the pointer over this new button.
        property bool deliberateHover: false
        onHoveredChanged: if (!hovered) deliberateHover = true
        onVisibleChanged: if (!visible) deliberateHover = false
        ToolTip.visible: (hovered && deliberateHover) || visualFocus
        ToolTip.delay: 450
        ToolTip.text: qsTr("History and new conversation · Ctrl+H")
        onClicked: row.historyRequested()
        background: Rectangle {
            color: "transparent"; radius: 10
            border.width: portrait.visualFocus || (portrait.hovered && portrait.deliberateHover) ? 1 : 0
            border.color: "#ddffffff"
        }
        contentItem: Rectangle {
            color: account.visible ? "#f5d1b8" : "transparent"; radius: 8
            Image {
                id: account
                anchors.fill: parent
                source: row.dockState.portrait
                fillMode: Image.PreserveAspectCrop
                mipmap: true
                visible: status === Image.Ready
            }
            Image {
                objectName: row.composer ? "arlo-fallback" : ""
                anchors.fill: parent
                visible: !account.visible
                source: "assets/bot.png"
                fillMode: Image.PreserveAspectFit; mipmap: true
            }
            // Keep the profile photo clipped without modifying the user's image.
            layer.enabled: account.visible
            layer.effect: MultiEffect {
                maskEnabled: true
                maskSource: portraitMask
                maskThresholdMin: 0.5
                maskSpreadAtMin: 0.8
            }
        }
        Rectangle {
            id: portraitMask
            width: portrait.availableWidth; height: portrait.availableHeight; radius: 8
            antialiasing: true
            visible: false; layer.enabled: true; layer.smooth: true
        }
    }
    DockDivider {
        centerX: row.dividerX
        dockState: row.dockState
        source: "assets/" + row.profile.divider
        length: 32.5
        enabled: row.composer
    }
    Flickable {
        visible: !row.composer
        x: row.textX; height: parent.height - 16; y: 8
        width: Math.max(1, secondAction.x - x - 10)
        contentWidth: width; contentHeight: Math.max(height, label.implicitHeight)
        clip: true; boundsBehavior: Flickable.StopAtBounds
        property bool following: true
        onMovementEnded: following = atYEnd
        onContentHeightChanged: if (row.assistant && following) Qt.callLater(() => contentY = Math.max(0, contentHeight - height))
        onVisibleChanged: if (!visible) { following = true; contentY = 0; }
        ScrollBar.vertical: ScrollBar { policy: parent.contentHeight > parent.height ? ScrollBar.AsNeeded : ScrollBar.AlwaysOff }
        TextEdit {
            id: label
            readOnly: true; selectByMouse: true
            selectedTextColor: "white"; selectionColor: "#476768"
            width: parent.width
            anchors.verticalCenter: parent.verticalCenter
            text: row.message
            font.family: row.family; font.pixelSize: 13; font.weight: Font.Medium
            color: "white"; textFormat: TextEdit.PlainText; wrapMode: TextEdit.Wrap

        }
    }
    ManagerButton {
        id: secondAction
        objectName: "arlo-secondary"
        anchors.right: nextAction.left
        anchors.rightMargin: visible && nextAction.visible ? 4 : 0
        anchors.verticalCenter: parent.verticalCenter
        visible: !!row.secondary
        text: row.secondary
        width: visible ? implicitWidth : 0
        family: row.family; pixels: 13; centred: true; ink: "white"
        fill: "#25000000"
        onClicked: row.secondaryActivated()
    }
    Button {
        id: nextAction
        objectName: "arlo-action"
        anchors.right: parent.right; anchors.rightMargin: 12
        anchors.verticalCenter: parent.verticalCenter
        visible: row.action.length > 0
        width: visible ? implicitWidth : 0; height: 32
        text: row.action
        onClicked: row.activated()
        font.family: row.family; font.pixelSize: 13; font.weight: Font.Medium
        contentItem: Text {
            text: nextAction.text; font: nextAction.font; color: "white"
            horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
        }
        background: Rectangle {
            radius: 8
            color: row.dockState.materials
                ? (nextAction.hovered ? "#99000000" : "#55000000") : (nextAction.hovered ? "#45ffffff" : "#25000000")
            border.width: nextAction.visualFocus ? 1 : 0; border.color: "white"
        }
    }
}
