import QtQuick
import QtQuick.Controls.Basic

Flickable {
    id: overview
    signal blankTapped()
    GridBackground { view: overview; onTapped: overview.blankTapped() }
    required property LocalFolder files
    readonly property string family: files.desktop.fontFamily
    readonly property int columns: Math.max(1, Math.floor(width/182))
    clip: true; boundsBehavior: Flickable.StopAtBounds
    contentHeight: sections.implicitHeight
    onMovementEnded: files.positions.overview = contentY
    Component.onCompleted: Qt.callLater(() => contentY = Math.min(files.positions.overview ?? 0, Math.max(0,contentHeight-height)))
    ScrollBar.vertical: ScrollBar {}
    Column {
        id: sections
        width: overview.width; spacing: 30
        Repeater {
            model: overview.files.collections
            Column {
                id: group
                required property string modelData
                width: sections.width; spacing: 10
                readonly property var rows: overview.files.rows(modelData)
                Item {
                    width: parent.width; height: 32
                    Text {
                        anchors.verticalCenter: parent.verticalCenter; text: group.modelData === "Recent" ? qsTr("Recents") : group.modelData
                        font.family: overview.family; font.pixelSize: 18; font.weight: Font.DemiBold; color: "#171717"
                    }
                    ManagerButton {
                        anchors.right: parent.right; text: qsTr("View all"); fill: "#f3f3f3"
                        family: overview.family; pixels: 13; centred: true
                        onClicked: overview.files.select(group.modelData)
                    }
                }
                Row {
                    spacing: 18
                    Repeater {
                        model: group.rows.slice(0,overview.columns)
                        FileTile {
                            required property var modelData
                            collection: group.modelData
                            row: modelData; files: overview.files; compact: false; list: overview.files.list
                            width: (group.width + 18)/overview.columns - 18
                            height: list ? 60 : width + 50
                        }
                    }
                }
                Rectangle {
                    width: parent.width; height: 90; radius: 12; visible: !group.rows.length; color: "#f7f8f7"
                    Text {
                        anchors.centerIn: parent; font.family: overview.family; font.pixelSize: 14; color: "#636a64"
                        text: group.modelData === "Recent" ? qsTr("Preview or open a file to see it here.")
                            : group.modelData === "Shared" ? qsTr("No shared contributions") : qsTr("Star a file in All files to keep it here.")
                    }
                }
            }
        }
    }
}
