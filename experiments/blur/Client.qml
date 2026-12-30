import QtQuick
import Quickshell
import Quickshell.Io

ShellRoot {
    FloatingWindow {
        id: client
        title: "Disposable scrolling client"
        implicitWidth: 1080
        implicitHeight: 820
        minimumSize: Qt.size(980,820)
        property bool moving: false
        color: "#132343"
        Column {
            NumberAnimation on y { running: client.moving; from: 0; to: -224; duration: 2500; loops: Animation.Infinite }
            Repeater {
                model: 48
                Rectangle {
                    required property int index
                    width: 1080; height: 28
                    color: ["#16354a","#078386","#a92f54","#432263"][index%4]
                    Text {
                        color: "white"; font.pixelSize: 18
                        text: ("   ◆   Moving text   •   " + (index%8) + "   ").repeat(10)
                    }
                }
            }
        }
        property int hits: 0
        MouseArea { anchors.fill: parent; onClicked: client.hits++ }
        IpcHandler {
            function clicks(): int { return client.hits; }
            target: "client"
            function scroll(): void { client.moving = true; }
        }
    }
}
