import QtQuick
import Quickshell
import Quickshell.Io

ShellRoot {
    FloatingWindow {
        title: "Colour study"
        implicitWidth: 500; implicitHeight: 430
        color: "#086ee4"
        MouseArea {
            anchors.fill: parent
            onClicked: if (Quickshell.env("SPACES_CHECK") === "1") record.running = true
            Process {
                id: record
                command: ["touch", Quickshell.env("XDG_RUNTIME_DIR") + "/gap-click"]
            }
        }
        Column {
            width: parent.width
            Repeater {
                model: 18
                Rectangle {
                    required property int index
                    width: parent.width; height: 40
                    color: ["#005cff","#09b3ca","#fa5943","#472bab"][index%4]
                    Text {
                        anchors.centerIn: parent
                        text: "A B C   •   Colour study   •   " + index
                        color: "white"; font.pixelSize: 18
                    }
                }
            }
        }
    }
}
