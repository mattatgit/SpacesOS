import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Effects

Item {
    id: marker
    required property var board
    readonly property var peer: board.link.peer
    readonly property var camera: board.camera
    readonly property bool overview: camera.all
    readonly property bool pinned: !!peer && overview && !camera.travelling
        && (avatar.hovered || avatar.activeFocus || board.personOpen)
    readonly property var target: peer?.pointer ?? peer
    readonly property real px: camera.left + (target?.x ?? 0)*camera.zoom
    readonly property real py: camera.top + (target?.y ?? 0)*camera.zoom
    property point anchor
    function snapped() {
        // In All the print can be smaller than the portrait. Leave both visible.
        const dx = overview ? 9 : px+width+14 > camera.vw ? -width-6 : 14;
        const dy = overview ? -height-8 : py+height+14 > camera.vh+camera.topInset ? -height-6 : 14;
        return Qt.point(Math.max(4,Math.min(camera.vw-width-4,px+dx)),
                        Math.max(camera.topInset+4,Math.min(camera.vh+camera.topInset-height-4,py+dy)));
    }
    Binding {
        target: marker; property: "anchor"
        when: !marker.pinned
        value: marker.snapped()
        restoreMode: Binding.RestoreNone
    }
    x: anchor.x; y: anchor.y
    width: overview ? 36 : 24; height: width
    visible: !!peer && (overview || (!!peer.pointer && px>=0 && py>=camera.topInset
        && px<=camera.vw && py<=camera.topInset+camera.vh))
    z: 10
    // A 20 px Figma frame plus the original shadow bleed. Anchor at the tip.
    Image {
        visible: !marker.overview
        x: marker.px-marker.x-4; y: marker.py-marker.y-4
        width: 24.695; height: 24.688; mipmap: true
        source: marker.board.seat === "iris" ? "gold.png" : "teal.png"
    }
    RectangularShadow {
        anchors.fill: photo; radius: width/2
        color: "#54000000"; blur: 6; offset: Qt.vector2d(0, 1)
    }
    Portrait {
        id: photo
        anchors.fill: parent
        seat: marker.board.link.other; accent: marker.board.peerColor
    }
    // A working pointer and its portrait are entirely transparent to input.
    // Only All exposes a button, including to keyboard navigation.
    AbstractButton {
        id: avatar
        anchors.fill: parent
        visible: marker.overview
        enabled: visible
        hoverEnabled: true
        focusPolicy: Qt.TabFocus
        Accessible.name: "Visit " + marker.board.peerName
        onClicked: { marker.board.interact(); marker.board.visit(); }
        Keys.onReturnPressed: click()
        Keys.onMenuPressed: marker.openMenu()
        background: Rectangle {
            color: "transparent"; radius: width/2
            border.color: "white"; border.width: avatar.hovered || avatar.visualFocus ? 2 : 1
        }
        MouseArea {
            anchors.fill: parent
            acceptedButtons: Qt.RightButton
            onClicked: marker.openMenu()
        }
        ToolTip.visible: hovered && !marker.board.personOpen
        ToolTip.delay: 600
        ToolTip.text: marker.board.peerName
    }
    function openMenu() { board.personAt(Qt.point(x+width, y)); }
}
