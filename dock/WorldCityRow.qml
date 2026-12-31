import QtQuick
import QtQuick.Controls.Basic

Item {
    id: row
    required property var menu
    required property string cityId
    required property int index
    readonly property bool local: cityId === "clock"
    readonly property var world: menu.world
    readonly property var t: world.at(cityId,menu.instant)
    readonly property string name: local ? world.cityName(t.zone) : world.catalogue[cityId].name
    readonly property bool current: menu.moving || menu.dragging
        ? world.draft.widgetId === cityId : menu.selected === index && menu.keyboardNav
    height: 64
    Accessible.role: Accessible.Button
    Accessible.name: name + (local ? qsTr(", device, ") : ", ") + world.timeText(t)
        + " " + world.suffix(t) + ", " + world.relation(t,menu.today) + ", " + world.offset(t.offset)
    Accessible.onPressAction: menu.actionsFor(cityId)
    Rectangle {
        anchors.fill: parent; anchors.leftMargin: 6; anchors.rightMargin: 6; anchors.margins: 2
        radius: 8
        color: row.current || mouse.containsMouse ? Qt.alpha(row.menu.ink,0.085) : "transparent"
    }
    Rectangle {
        x: 16; width: parent.width-32; height: 1
        color: Qt.alpha(row.menu.ink,0.11)
    }
    component Label: Text {
        font.family: row.menu.font.family
        font.pixelSize: 10; font.weight: Font.Medium
        color: row.menu.secondary
        textFormat: Text.PlainText
        elide: Text.ElideRight
    }
    Label {
        id: title
        x: 16; y: 8; width: more.x - x - 3
        text: row.name + (row.local ? qsTr("  ·  Device") : "")
        font.pixelSize: 12; font.weight: Font.DemiBold
        color: row.menu.ink
    }
    Label {
        id: more
        width: 19; height: 22; x: parent.width-32; y: 4
        text: "···"; font.pixelSize: 16; font.weight: Font.Bold
        horizontalAlignment: Text.AlignHCenter
    }
    Text {
        id: digits
        x: 16; y: 24
        text: row.world.timeText(row.t)
        font.family: row.menu.font.family; font.pixelSize: 24; font.weight: Font.Medium
        font.features: ({ "tnum": 1 })
        color: row.menu.ink
    }
    Label {
        x: digits.x + digits.width + 3
        anchors.baseline: digits.baseline
        font.pixelSize: 12; color: row.menu.ink
        text: row.world.suffix(row.t)
    }
    Label {
        anchors.right: parent.right; anchors.rightMargin: 16; y: 25
        text: row.world.relation(row.t, row.menu.today)
        color: row.menu.ink
        font.weight: Font.DemiBold
    }
    Label {
        anchors.right: parent.right; anchors.rightMargin: 16; y: 40
        text: row.world.offset(row.t.offset)
    }
    MouseArea {
        id: mouse
        anchors.fill: parent
        hoverEnabled: true
        ToolTip.visible: title.truncated && containsMouse && !pressed
        ToolTip.text: title.text
        ToolTip.delay: 450
        preventStealing: true
        acceptedButtons: Qt.LeftButton | Qt.RightButton
        cursorShape: dragging ? Qt.ClosedHandCursor : Qt.PointingHandCursor
        property point start
        property bool dragging: false
        property bool attempted: false
        onPressed: event => {
            start = Qt.point(event.x, event.y);
            dragging = attempted = false;
            row.menu.keyboardNav = false;
        }
        onPositionChanged: event => {
            if (!pressed || !(pressedButtons & Qt.LeftButton)) return;
            const point = mapToItem(row.menu.contentItem,event.x,event.y);
            if (!attempted && !row.menu.inside(point) &&
                    Math.hypot(event.x-start.x,event.y-start.y) >= Qt.styleHints.startDragDistance) {
                attempted = true;
                dragging = row.menu.beginDrag(row.cityId);
            }
            if (dragging) row.menu.aim(point);
        }
        onReleased: event => {
            if (dragging) row.menu.drop(mapToItem(row.menu.contentItem,event.x,event.y));
            else if (!attempted && containsMouse) row.menu.actionsFor(row.cityId);
            dragging = false;
        }
        onCanceled: { if (dragging) row.world.draft.cancel(); dragging = false; }
    }
}
