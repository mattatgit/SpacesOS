import QtQuick
import QtQuick.Effects

Item {
    id: work
    required property var board
    required property string key
    readonly property var room: board.link
    readonly property var item: room.objects[key]
    readonly property var hold: room.holds[key]
    readonly property bool mine: board.dragId === key
    readonly property bool busy: !!hold && hold.who !== room.presenceId
    readonly property bool tool: key === "sleeve"
    readonly property bool palette: key === "palette"
    readonly property bool tile: board.camera.zoom < .6
    readonly property bool editable: tool && !tile
    readonly property var pose: mine || board.dropping === key ? board.dragPose : hold ?? item
    x: pose.x; y: pose.y; z: mine ? 1000001 : hold ? 1000000 : item.z
    width: item.w; height: item.h
    visible: x+width >= board.visibleArea.x && x <= board.visibleArea.right
        && y+height >= board.visibleArea.y && y <= board.visibleArea.bottom || mine
    RectangularShadow {
        anchors.fill: parent
        visible: work.board.camera.zoom > .27
        color: work.mine ? "#65000000" : "#4d000000"
        blur: work.mine ? 22 : 12; radius: work.tool || work.palette ? 12 : 2
        offset: Qt.vector2d(0,work.mine ? 8 : 4)
    }
    Loader {
        active: !work.tool && !work.palette
        anchors.fill: parent
        sourceComponent: Print { edition: work.key }
    }
    Loader {
        id: sleeve
        active: work.tool
        anchors.fill: parent
        sourceComponent: Sleeve { board: work.board }
    }
    Rectangle {
        visible: work.palette
        anchors.fill: parent
        radius: 12; color: "#fcfbf8"
        Row {
            x: 9; anchors.verticalCenter: parent.verticalCenter; spacing: 8
            Repeater {
                model: work.palette ? work.room.palette : []
                Rectangle {
                    required property int index
                    required property string modelData
                    width: 38; height: 38; radius: 19; color: modelData
                    Rectangle {
                        anchors.centerIn: parent; width: 12; height: width; radius: 6
                        visible: parent.index === work.room.design.tone
                        color: "#232622"; border.color: "white"; border.width: 2
                    }
                    MouseArea {
                        anchors.fill: parent
                        enabled: !work.tile && work.room.canEdit
                        hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                        onEntered: work.board.previewTone = parent.index
                        onExited: work.board.previewTone = -1
                        onClicked: {
                            work.board.interact();
                            work.room.send("tone",{value:parent.index});
                            work.board.previewTone = -1;
                        }
                    }
                }
            }
        }
    }
    Grid {
        visible: work.palette && !work.tile && work.room.canEdit
        anchors.right: parent.right; anchors.rightMargin: 13
        anchors.verticalCenter: parent.verticalCenter
        columns: 2; spacing: 3
        Repeater {
            model: 6
            Rectangle { width: 3; height: 3; radius: 1.5; color: "#969793" }
        }
    }
    Rectangle {
        anchors.fill: parent
        visible: work.mine || work.busy || grip.containsMouse
        radius: work.tool || work.palette ? 12 : 1
        color: "transparent"
        border.width: (work.busy || work.mine ? 2 : 1)/work.board.camera.zoom
        border.color: work.busy ? work.board.peerColor : work.mine ? work.board.ownColor : "#baffffff"
    }
    MouseArea {
        id: grip
        anchors.right: parent.right
        width: work.palette && !work.tile && work.room.canEdit ? 36 : parent.width
        height: work.editable && work.room.canEdit ? 36 : parent.height
        hoverEnabled: true
        acceptedButtons: Qt.LeftButton | Qt.RightButton | Qt.MiddleButton
        preventStealing: true
        cursorShape: work.busy ? Qt.ForbiddenCursor : work.mine ? Qt.ClosedHandCursor
            : work.tile && (work.tool || work.palette) ? Qt.PointingHandCursor : Qt.OpenHandCursor
        property point start
        property bool pan: false
        function at(m) { return mapToItem(work.board,m.x,m.y); }
        onPressed: m => {
            start = at(m);
            pan = m.button === Qt.MiddleButton || work.board.spaceHeld
                || (!work.room.canEdit && !work.tile);
            if (m.button === Qt.RightButton) work.board.context(start,work.key);
            else if (pan) work.board.beginPan(start);
            else work.board.interact();
        }
        onPositionChanged: m => {
            if (!pressed || !(pressedButtons & (Qt.LeftButton|Qt.MiddleButton))) return;
            const p = at(m);
            if (pan) work.board.pan(p);
            else if (work.mine) work.board.drag(p);
            else if (work.room.canEdit && !work.board.cancelled && Math.hypot(p.x-start.x,p.y-start.y) > 4
                     && !(work.tile && (work.tool || work.palette))) {
                work.board.begin(work.key,start);
                work.board.drag(p);
            }
        }
        onReleased: m => {
            if (pan) { work.board.panning = false; return; }
            if (m.button !== Qt.LeftButton || work.board.cancelled) return;
            if (work.mine) work.board.finish(true);
            else if (work.tile) work.board.jumpObject(work.key);
        }
        onCanceled: { work.board.panning = false; work.board.finish(false); }
    }
    // Prevent bare paper in the editor from initiating a pan through it.
    MouseArea {
        visible: work.editable && work.room.canEdit
        y: 36; width: parent.width; height: 249
        acceptedButtons: Qt.LeftButton | Qt.RightButton | Qt.MiddleButton
        onPressed: m => {
            if (m.button === Qt.RightButton) work.board.context(mapToItem(work.board,m.x,m.y),work.key);
            else work.board.interact();
        }
    }
}
