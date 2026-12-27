import QtQuick
import QtQuick.Controls.Basic

SpaceBarButton {
    id: status
    required property var space
    required property bool confirmed
    required property var surface
    required property font heading
    readonly property bool shared: confirmed && space?.access === "Shared"
    readonly property bool known: confirmed && !!space?.id && !!space?.title
        && ["Personal", "Private", "Shared"].includes(space.access)
    readonly property string label: !known ? "…" : shared ? qsTr("Shared")
        : space.id === "home" ? qsTr("Home") : qsTr("Space")
    readonly property bool managing: manage.visible
    readonly property string access: shared ? qsTr("Shared") : qsTr("Private")
    readonly property string identity: known ? space.id + "/" + space.access : ""
    onIdentityChanged: manage.close()
    onVisibleChanged: if (!visible) manage.close()
    width: 84
    enabled: known
    checked: managing
    Accessible.name: known ? qsTr("Manage %1 · %2").arg(space.title).arg(access)
        : qsTr("Waiting for the current Space")
    onActivated: if (known && !managing) manage.open()
    contentItem: Row {
        spacing: 8
        Rectangle {
            anchors.verticalCenter: parent.verticalCenter
            width: 8; height: 8; radius: 4
            color: !status.known ? "#999999" : status.shared ? "#ff9f19" : "#17b239"
        }
        Text {
            anchors.verticalCenter: parent.verticalCenter
            text: status.label; font: status.font; color: status.ink
        }
    }
    Item { id: anchor; width: 256; height: status.height; x: status.width - width; y: 8 }
    Popup {
        id: manage
        popupType: Popup.Window
        parent: anchor
        y: anchor.height
        width: 256; height: 72; padding: 16
        focus: true
        closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutside
        background: DockSurface {
            material: status.surface ? Object.assign({},status.surface,{radius:16}) : null
            tint: "white"
        }
        contentItem: Row {
            spacing: 12
            Rectangle {
                width: 32; height: 32; radius: 8
                anchors.verticalCenter: parent.verticalCenter
                color: status.shared ? "#36ff9f19" : "#2917b239"
                Rectangle {
                    anchors.centerIn: parent; width: 10; height: 10; radius: 5
                    color: status.shared ? "#ff9f19" : "#17b239"
                }
            }
            Column {
                width: 180; anchors.verticalCenter: parent.verticalCenter; spacing: 3
                Text {
                    text: status.known ? status.space.title : ""
                    textFormat: Text.PlainText; elide: Text.ElideRight
                    width: parent.width; font: status.heading
                    color: status.surface?.ink ?? "#171717"
                    Accessible.name: text
                    HoverHandler { id: hover }
                    ToolTip.visible: truncated && hover.hovered
                    ToolTip.text: text
                }
                Text {
                    text: status.access; font.family: status.font.family; font.pixelSize: 12
                    color: status.surface?.ink ?? "#171717"; opacity: 0.68
                }
            }
        }
    }
}
