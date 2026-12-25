import QtQuick

// Keep the original grab, even over the manager's temporary dock. A cancelled
// drag still consumes the release so it can never become a launch.
MouseArea {
    id: pointer
    required property var targetDock
    required property var entry
    property bool fromApps: false
    property bool moved: false
    property point start
    property string token
    anchors.fill: parent
    preventStealing: !!targetDock
    hoverEnabled: true
    onPressed: mouse => {
        moved = false;
        start = mapToItem(null, mouse.x, mouse.y);
        token = targetDock?.editor?.editToken ?? "";
    }
    onPositionChanged: mouse => {
        if (!pressed || !targetDock) return;
        const p = mapToItem(null, mouse.x, mouse.y);
        if (!moved) {
            if (Math.hypot(p.x - start.x, p.y - start.y) < Qt.styleHints.startDragDistance) return;
            moved = true;
            targetDock.begin(pointer, token, entry, fromApps);
        }
        if (targetDock.owner === pointer) targetDock.track(p);
    }
    onReleased: mouse => {
        if (moved && targetDock?.owner === pointer) {
            targetDock.track(mapToItem(null, mouse.x, mouse.y));
            targetDock.drop();
        }
    }
    function cancel(): void { if (targetDock?.owner === pointer) targetDock.cancel(); }
    onCanceled: cancel()
    Component.onDestruction: cancel()
}
