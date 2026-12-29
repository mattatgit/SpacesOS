import QtQuick
import QtQuick.Controls.Basic

Item {
    id: marker
    required property var board
    readonly property var peer: board.link.peer
    readonly property var camera: board.camera
    readonly property bool overview: camera.all || camera.zoom < .25
    readonly property bool pinned: overview && !camera.travelling && (avatar.hovered || avatar.activeFocus)
    readonly property var target: peer?.pointer ?? peer
    readonly property real px: camera.left + (target?.x ?? 0)*camera.zoom
    readonly property real py: camera.top + (target?.y ?? 0)*camera.zoom
    property point anchor
    function snapped() {
        return Qt.point(Math.max(4,Math.min(board.width-width-4,px+(overview ? 4 : 12))),
                        Math.max(4,Math.min(board.height-height-4,py+(overview ? -height-4 : 17))));
    }
    Binding {
        target: marker; property: "anchor"
        when: !marker.pinned
        value: marker.snapped()
        restoreMode: Binding.RestoreNone
    }
    x: anchor.x
    y: anchor.y
    width: overview ? 34 : 84; height: overview ? 34 : 30
    visible: !!peer && (pinned || overview || (!!peer.pointer && px>=0 && py>=0 && px<=board.width && py<=board.height))
    z: 10
    Canvas {
        visible: !marker.overview && !marker.pinned
        x: marker.px-marker.x-1; y: marker.py-marker.y-1
        width: 20; height: 24
        onPaint: {
            const c=getContext("2d"); c.reset(); c.lineJoin="round";
            c.moveTo(1,1); c.lineTo(18,13); c.lineTo(10,14); c.lineTo(6,22); c.closePath();
            c.fillStyle=board.peerColor; c.fill(); c.lineWidth=1.5; c.strokeStyle="white"; c.stroke();
        }
    }
    AbstractButton {
        id: avatar
        anchors.fill: parent; hoverEnabled: marker.overview; focusPolicy: marker.overview ? Qt.TabFocus : Qt.NoFocus
        Accessible.name: "Visit " + marker.board.peerName
        onClicked: { marker.board.interact(); marker.board.visit(); }
        Keys.onReturnPressed: click()
        background: Rectangle {
            radius: height/2; color: marker.board.peerColor
            border.width: avatar.hovered || avatar.visualFocus ? 3 : 1.5
            border.color:"white"
        }
        contentItem: Row {
            spacing: 5
            Rectangle {
                width: marker.height-8; height: width; radius: width/2
                anchors.verticalCenter: parent.verticalCenter
                color: "#fff7dd"
                Text {
                    anchors.centerIn: parent
                    text: marker.board.peerName.substring(0,1)
                    color: "#222322"; font.family: "Inter Tight"; font.pixelSize: 14; font.bold: true
                }
            }
            leftPadding: 4
            Text {
                visible: !marker.overview
                anchors.verticalCenter: parent.verticalCenter; color:"white"
                text: marker.board.peerName
                font.family:"Inter Tight"; font.pixelSize:13; font.bold:true
            }
        }
    }
}
