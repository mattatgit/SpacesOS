import QtQuick
import QtQuick.Controls.Basic
import Quickshell
import Quickshell.Io

Window {
    id: win
    required property string seat
    readonly property string name: seat === "iris" ? "Iris" : "Leo"
    readonly property var link: scene.link
    readonly property var camera: scene.camera
    readonly property bool reduced: Quickshell.env("SPACES_REDUCED_MOTION") === "1"
    visible: true
    transientParent: null
    title: "Ithos Studio · " + name
    width: seat === "iris" ? 682 : 548
    height: seat === "iris" ? 620 : 526
    minimumWidth: 418; minimumHeight: 350
    flags: Qt.Window | Qt.FramelessWindowHint
    color: "transparent"
    onClosing: Qt.quit()
    Rectangle {
        anchors.fill:parent; radius:12; color:"#faf9f6"
        Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 14; color:parent.color }
        MouseArea {
            height:46; width:parent.width
            onPressed: win.startSystemMove()
            onDoubleClicked: win.visibility === Window.Maximized ? win.showNormal() : win.showMaximized()
        }
        Row {
            x:14; y:9; spacing:9
            Rectangle {
                width:28; height:28; radius:14; color:scene.ownColor
                Text {
                    anchors.centerIn:parent; text:win.name.substring(0,1)
                    font.family:"Inter Tight"; font.pixelSize:15; font.bold:true; color:"white"
                }
            }
            Text {
                anchors.verticalCenter: parent.verticalCenter
                text: "Ithos Studio"; font.family:"Inter Tight"; font.pixelSize:15; font.weight:Font.DemiBold; color:"#202322"
            }
            Text {
                anchors.verticalCenter: parent.verticalCenter
                visible:win.width > 475
                text: win.name; font.family:"Inter Tight"; font.pixelSize:14; color:"#656765"
            }
        }
        Row {
            anchors.right:parent.right; anchors.rightMargin:10; y:8; spacing:3
            Chip {
                visible: !!win.link.peer
                text:"Visit "+scene.peerName; ink:scene.peerColor
                onClicked: { scene.interact(); scene.visit(); }
            }
            Chip {
                visible:!!win.link.peer
                text: win.camera.following ? "Stop" : "Follow"
                chosen:win.camera.following; ink:scene.peerColor
                onClicked:scene.follow()
            }
            Chip {
                text: win.link.joined ? "Leave" : "Rejoin"
                onClicked: win.link.joined ? win.link.leave() : win.link.join()
            }
        }
        Board {
            id: scene
            anchors.fill:parent; anchors.topMargin:46; anchors.bottomMargin:2
            anchors.leftMargin:2; anchors.rightMargin:2
            seat:win.seat; reduced:win.reduced
            visible: win.link.ready
        }
        Column {
            visible: !win.link.ready
            anchors.centerIn: parent; spacing:14
            Text {
                anchors.horizontalCenter:parent.horizontalCenter
                text: win.link.joined ? "Connecting to Ithos Studio…" : win.name + " has left Ithos Studio"
                color:"#555b59"; font.family:"Inter Tight"; font.pixelSize:17
            }
            Chip {
                anchors.horizontalCenter:parent.horizontalCenter; chosen:true
                visible: !win.link.joined; text:"Rejoin studio"; onClicked: win.link.join()
            }
        }
        MouseArea {
            anchors.bottom:parent.bottom; anchors.right:parent.right
            width:22; height:22; cursorShape:Qt.SizeFDiagCursor
            onPressed: win.startSystemResize(Qt.RightEdge|Qt.BottomEdge)
            Repeater {
                model:2
                Rectangle {
                    required property int index
                    width: 7+index*6; height:1.5; radius:.75; rotation:-45
                    x:11-index*6; y:14-index*3; color:"#dbffffff"
                }
            }
        }
    }
    // The disposable walkthrough can inspect synthetic state only.
    Loader {
        id: probe
        active: Quickshell.env("SPACES_CHECK") === "--check-open-studio"
        property double lastCommit: 0
        Connections {
            target: probe.active ? win.link : null
            function onObjectsChanged() { probe.lastCommit = Date.now(); }
        }
        sourceComponent: IpcHandler {
            target: "study"
            function inspect(): string {
                return JSON.stringify({seat: win.seat, width:scene.width, height:scene.height, lastCommit:probe.lastCommit,
                    ready:win.link.ready, peer:win.link.peer, camera:win.camera.current(),
                    travel:win.camera.travelling, following:win.camera.following,
                    marker:[scene.marker.x,scene.marker.y,scene.marker.visible],
                    objects:win.link.objects, design:win.link.design, holds:win.link.holds,
                    focus:win.activeFocusItem?.objectName ?? "", active:win.active,
                    dragging:scene.dragId, preview:scene.previewTone});
            }
        }
    }
}
