import QtQuick
import Quickshell
import Quickshell.Wayland

Scope {
    id: clock
    required property DesktopState desktop
    required property WidgetPlacement placement
    required property var target
    required property bool online
    readonly property bool available: online && !!target && desktop.personal && desktop.loginFocus.safe
        && placement.mapped
    required property bool powered
    readonly property bool local: placement.widgetId === "clock"
    readonly property var world: placement.board
    readonly property string city: local ? "" : world.catalogue[placement.widgetId]?.name ?? ""
    readonly property var wall: local || !shown ? null : world.at(placement.widgetId, now.getTime())
    readonly property bool covered: desktop.loginFocus.coveredTiles.includes(
        Math.round(placement.face.x) + "," + Math.round(placement.face.y))
    readonly property bool shown: available && powered
    readonly property bool ticking: shown && !desktop.managerMode && !covered
    readonly property bool hintVisible: !local && ticking && !grip.pressed
        && (world.active ? world.draft.keyboard && world.draft.widgetId === placement.widgetId
                         : grip.containsMouse)
    readonly property real corner: placement.size * 20 / 154
    property date now: new Date()
    readonly property string label: wall ? city + ", " + world.timeText(wall) + " " + world.suffix(wall)
        : Qt.formatTime(now, desktop.arlo.clockFormat === 24 ? "HH:mm" : "h:mm ap")
    onShownChanged: if (!shown) placement.cancel()
    onTickingChanged: if (ticking) now = new Date()
    SystemClock {
        enabled: clock.ticking
        precision: SystemClock.Seconds
        onDateChanged: if (clock.ticking) clock.now = new Date()
    }

    WidgetTile {
        id: face
        visible: clock.shown
        screen: clock.target
        placement: clock.placement
        library: clock.desktop.library
        corner: clock.corner
        Loader {
            anchors.fill: parent
            active: clock.shown
            sourceComponent: AnalogueDial {
                family: clock.desktop.fontFamily
                time: clock.now
                wall: clock.wall
                ink: face.ink
            }
        }
    }
    PanelWindow {
        id: handle
        visible: clock.shown
        screen: clock.target
        anchors { left: true; top: true }
        margins { left: clock.placement.position.x; top: clock.placement.position.y }
        implicitWidth: clock.placement.size
        // Paint the hint in the existing grid gap. Only the square face
        // accepts input, so entering the gap leaves the clock immediately.
        implicitHeight: clock.placement.size + (clock.local ? 0 : clock.placement.gap)
        exclusionMode: ExclusionMode.Ignore
        WlrLayershell.layer: WlrLayer.Bottom
        WlrLayershell.namespace: "spaces-widget-handle"
        WlrLayershell.keyboardFocus: WlrKeyboardFocus.None
        color: "transparent"
        mask: Region { item: grip; radius: clock.corner }
        MouseArea {
            id: grip
            width: clock.placement.size; height: width
            hoverEnabled: !clock.local
            cursorShape: pressed ? Qt.ClosedHandCursor : Qt.OpenHandCursor
            Accessible.role: Accessible.Clock
            Accessible.name: qsTr("Home clock, %1").arg(clock.label)
            Accessible.description: qsTr("Drag to move, or use the menu bar clock for keyboard controls.")
            property point start
            property bool eligible: false
            onPressed: mouse => {
                start = Qt.point(mouse.x, mouse.y);
                eligible = true;
            }
            onPositionChanged: mouse => {
                if (!pressed || !eligible) return;
                const dx = mouse.x - start.x, dy = mouse.y - start.y;
                if (!clock.placement.dragging && Math.hypot(dx, dy) < Qt.styleHints.startDragDistance) return;
                clock.placement.drag(dx, dy);
            }
            onReleased: {
                eligible = false;
                if (clock.placement.dragging) clock.placement.commit();
            }
            onCanceled: {
                eligible = false;
                clock.placement.cancel();
            }
            Connections {
                target: clock.placement
                function onDraggingChanged(): void {
                    if (!clock.placement.dragging) grip.eligible = false;
                }
            }
        }
        Rectangle {
            anchors.horizontalCenter: parent.horizontalCenter
            y: grip.height + (clock.placement.gap - height) / 2
            width: caption.width + 18; height: 20; radius: height / 2
            visible: opacity > 0
            opacity: clock.hintVisible ? 1 : 0
            color: face.dark ? "#ed242424" : "#f5fafafa"
            Behavior on opacity {
                enabled: !clock.desktop.reducedMotion && clock.hintVisible
                NumberAnimation { duration: 110; easing.type: Easing.OutQuad }
            }
            Row {
                id: caption
                anchors.centerIn: parent
                spacing: 5
                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    text: clock.wall && clock.wall.hour >= 6 && clock.wall.hour < 18 ? "☀" : "☾"
                    font.pixelSize: 13
                    color: face.ink
                }
                Text {
                    width: Math.min(implicitWidth, grip.width - 40)
                    elide: Text.ElideRight
                    text: clock.city
                    font.family: clock.desktop.fontFamily
                    font.pixelSize: 12; font.weight: Font.DemiBold
                    color: face.ink
                }
            }
        }
    }
    // Grab Escape only during an actual pointer drag. Unmapping releases
    // the keyboard back to KWin, even if the mouse is still held down.
    PanelWindow {
        visible: clock.shown && clock.placement.dragging
        screen: clock.target
        implicitWidth: 1; implicitHeight: 1
        color: "transparent"
        mask: Region { width: 0; height: 0 }
        exclusionMode: ExclusionMode.Ignore
        WlrLayershell.layer: WlrLayer.Overlay
        WlrLayershell.namespace: "spaces-widget-drag-keys"
        WlrLayershell.keyboardFocus: WlrKeyboardFocus.Exclusive
        Item {
            focus: true
            Keys.onPressed: event => clock.placement.handleKey(event)
        }
    }
}
