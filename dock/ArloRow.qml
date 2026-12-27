import QtQuick
import QtQuick.Effects
import QtQuick.Controls.Basic

// Only messages carry avatars. While waiting, the status and Cancel
// share the composer's text area, leaving the dock player exposed.
Item {
    id: row
    required property DockState dockState
    required property var profile
    required property string family
    property Item backdrop: null
    property real inset: 8
    property bool assistant: false
    property bool inlineStatus: false
    readonly property real materialOpacity: inlineStatus ? 0 : opacity
    property string message: ""
    property string secondary: ""
    signal secondaryActivated()
    property string action: ""
    property int taskId: -1
    property real dockY: y
    property real viewportHeight: height
    // A recycled slot must not turn an old press into a different command.
    readonly property string actionKey: taskId + "/" + action + "/" + secondary
    readonly property real dividerX: profile.dividers[0]
    readonly property real textX: dividerX + 16
    readonly property real centreX: profile.icons[0][0] + profile.icons[0][2] / 2
    signal activated()
    readonly property real textHeight: Math.ceil(label.implicitHeight) + 24
    implicitHeight: inlineStatus ? dockState.profile : Math.max(dockState.profile, textHeight)

    DockSurface {
        // Limit shadow textures even for a reply several screens tall.
        readonly property real overscan: (material?.radius ?? 16) + shadowMargin
        y: Math.max(0, -row.dockY - row.viewportHeight - overscan)
        width: row.width
        height: Math.max(0, Math.min(row.height, -row.dockY + overscan) - y)
        backdrop: row.backdrop
        bottomOffset: row.inset - row.dockY - y + row.dockState.profile - height
        visible: row.materialOpacity > 0
        material: row.dockState.materials?.paint("arlo") ?? null
        tint: row.dockState.materials ? "#323232" : row.profile.tint; outline: row.profile.outline; shadowColor: row.profile.shadow
    }

    Image {
        objectName: "arlo-reply-avatar"
        visible: row.assistant && !row.inlineStatus
        x: row.profile.icons[0][0]
        anchors.verticalCenter: parent.verticalCenter
        width: row.profile.icons[0][2]; height: width
        source: "assets/bot.png"
        fillMode: Image.PreserveAspectFit; mipmap: true
    }

    Rectangle {
        id: portrait
        objectName: "arlo-portrait"
        visible: !row.assistant
        x: row.centreX - width / 2
        anchors.verticalCenter: parent.verticalCenter
        width: 32; height: 32; radius: 8
        color: "#59636d"
        Image {
            id: account
            anchors.fill: parent
            source: row.assistant ? "" : row.dockState.portrait
            fillMode: Image.PreserveAspectCrop
            mipmap: true
            visible: status === Image.Ready
        }
        Item {
            objectName: "arlo-user-fallback"
            anchors.fill: parent
            visible: !account.visible
            Rectangle {
                anchors.horizontalCenter: parent.horizontalCenter
                y: 5; width: 11; height: 11; radius: 6; color: "#edf0f3"
            }
            Rectangle {
                anchors.horizontalCenter: parent.horizontalCenter
                y: 18; width: 23; height: 20; radius: 11; color: "#edf0f3"
            }
        }
        layer.enabled: visible
        layer.effect: MultiEffect {
            maskEnabled: true
            maskSource: portraitMask
            maskThresholdMin: 0.5
            maskSpreadAtMin: 0.8
        }
    }
    Rectangle {
        id: portraitMask
        width: portrait.width; height: portrait.height; radius: portrait.radius
        antialiasing: true
        visible: false; layer.enabled: true; layer.smooth: true
    }
    DockDivider {
        centerX: row.dividerX
        dockState: row.dockState
        source: "assets/" + row.profile.divider
        length: 32.5
        enabled: false
        visible: !row.inlineStatus
    }
    TextEdit {
        id: label
        readOnly: true; selectByMouse: true
        selectedTextColor: "white"; selectionColor: "#476768"
        x: row.textX; width: Math.max(1, secondAction.x - x - 10)
        anchors.verticalCenter: parent.verticalCenter
        text: row.message
        font.family: row.family; font.pixelSize: 13; font.weight: Font.Medium
        color: "white"; textFormat: TextEdit.PlainText; wrapMode: TextEdit.Wrap
        onTextChanged: deselect()
    }
    ManagerButton {
        id: secondAction
        objectName: "arlo-secondary"
        anchors.right: nextAction.left
        anchors.rightMargin: text && nextAction.text ? 4 : 0
        anchors.verticalCenter: parent.verticalCenter
        visible: !!row.secondary
        text: row.secondary
        width: text ? implicitWidth : 0
        family: row.family; pixels: 13; centred: true; ink: "white"
        fill: "#25000000"
        property string pressedKey
        onPressed: pressedKey = row.actionKey
        onClicked: if (pressedKey === row.actionKey) row.secondaryActivated()
    }
    Button {
        id: nextAction
        objectName: "arlo-action"
        anchors.right: parent.right; anchors.rightMargin: 12
        anchors.verticalCenter: parent.verticalCenter
        visible: row.action.length > 0
        width: text ? implicitWidth : 0; height: 32
        text: row.action
        property string pressedKey
        onPressed: pressedKey = row.actionKey
        onClicked: if (pressedKey === row.actionKey) row.activated()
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
