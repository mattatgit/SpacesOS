import QtQuick

// Inside the Flickable, below its delegates. An item drag never presses
// this area, and scrolling can still take the grab. Cover short grids too.
MouseArea {
    required property Flickable view
    signal tapped()
    parent: view.contentItem
    z: -1
    x: view.contentX; y: view.contentY
    width: view.width; height: view.height
    property point start
    property bool moved
    onPressed: mouse => {
        moved = view.moving;
        start = mapToItem(null, mouse.x, mouse.y);
    }
    onPositionChanged: mouse => {
        const p = mapToItem(null, mouse.x, mouse.y);
        if (Math.hypot(p.x - start.x, p.y - start.y) >= Qt.styleHints.startDragDistance) moved = true;
    }
    onClicked: if (!moved && !view.moving) tapped()
}
