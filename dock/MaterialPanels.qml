import QtQuick

// Disposable Home samples only. No chat process, directory or task data.
Item {
    id: samples
    required property MaterialLibrary studio
    readonly property alias chat: chat
    readonly property alias files: files
    readonly property var header: studio.paint("panel.header")

    component Card: Item {
        id: card
        required property string kind
        required property string heading
        required property var lines
        readonly property var paint: samples.studio.paint(kind)
        width: samples.width
        DockSurface { anchors.fill: parent; material: card.paint }
        DockSurface {
            x: 8; y: 8; width: parent.width - 16; height: 40
            material: samples.header
            Text {
                x: 12; anchors.verticalCenter: parent.verticalCenter
                font.family: samples.studio.desktop.fontFamily; font.pixelSize: 15; font.weight: Font.DemiBold
                color: samples.header?.ink ?? "#171717"
                text: card.heading
            }
            Text {
                anchors.right: parent.right; anchors.rightMargin: 12; anchors.verticalCenter: parent.verticalCenter
                font.family: samples.studio.desktop.fontFamily; font.pixelSize: 12
                color: samples.header?.ink ?? "#171717"; opacity: 0.65; text: qsTr("Sample")
            }
        }
        Column {
            x: 20; y: 60; width: parent.width - 40
            Repeater {
                model: card.lines
                delegate: Item {
                    required property string modelData
                    required property int index
                    width: parent.width; height: 45
                    visible: y + height <= card.height - 60
                    Rectangle {
                        anchors.verticalCenter: parent.verticalCenter
                        width: 28; height: 28
                        radius: card.kind === "panel.chat" ? 14 : 6
                        color: ["#d4cef9","#f9d2be","#badbd1"][parent.index]
                        Text {
                            anchors.centerIn: parent
                            font.family: samples.studio.desktop.fontFamily; font.pixelSize: 12; font.weight: Font.DemiBold
                            text: parent.parent.modelData[0]; color: "#353044"
                        }
                    }
                    Text {
                        x: 40; anchors.verticalCenter: parent.verticalCenter
                        text: parent.modelData
                        font.family: samples.studio.desktop.fontFamily; font.pixelSize: 14
                        color: card.paint?.ink ?? "#171717"
                    }
                }
            }
        }
    }
    Card {
        id: chat
        kind: "panel.chat"; heading: qsTr("Chat")
        height: Math.round((samples.height-8) * 612/1120)
        lines: ["Ari", "Sam", "Lou"]
    }
    Card {
        id: files
        kind: "panel.files"; heading: qsTr("Files")
        y: chat.height + 8; height: samples.height - y
        lines: ["Bridge study", "River reflections", "Colour swatches"]
    }
}
