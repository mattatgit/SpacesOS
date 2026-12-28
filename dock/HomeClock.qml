import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Wayland

Scope {
    id: clock
    required property DesktopState desktop
    required property WidgetPlacement placement
    required property var target
    required property bool online
    readonly property bool available: online && !!target && desktop.personal && desktop.loginFocus.safe
        && placement.added && placement.fits
    property bool powered: false
    readonly property bool shown: available && powered
    readonly property bool ticking: shown && !desktop.managerMode && !desktop.loginFocus.widgetsCovered
    readonly property real corner: placement.size * 20 / 154
    property date now: new Date()
    readonly property string label: Qt.formatTime(now, desktop.arlo.clockFormat === 24 ? "HH:mm" : "h:mm ap")
    onShownChanged: if (!shown) placement.cancel()
    onTickingChanged: if (ticking) now = new Date()
    // Only listen while this Space has a visible clock. The observer is
    // read-only and blocks on Wayland events, including power restoration.
    Process {
        command: ["spaces-display-power"]
        running: clock.available
        stdout: SplitParser { onRead: value => clock.powered = value === "on" }
        onExited: clock.powered = false
    }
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
        implicitWidth: clock.placement.size; implicitHeight: clock.placement.size
        exclusionMode: ExclusionMode.Ignore
        WlrLayershell.layer: WlrLayer.Bottom
        WlrLayershell.namespace: "spaces-widget-handle"
        WlrLayershell.keyboardFocus: WlrKeyboardFocus.None
        color: "transparent"
        mask: Region { item: grip; radius: clock.corner }
        MouseArea {
            id: grip
            anchors.fill: parent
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
