import QtQuick
import QtQuick.Controls.Basic

// Keep the same popup grab while moving. Closing it for any reason cancels
// the draft unless Return or a second press has already placed the tile.
Popup {
    id: menu
    required property WidgetPlacement placement
    required property var material
    readonly property bool added: !!placement?.added
    readonly property bool moving: !!placement?.keyboard
    readonly property color ink: material?.ink ?? "white"
    property int selected: -1
    popupType: Popup.Window
    y: parent.height
    width: 200
    height: added ? 84 : 54
    topInset: 8; rightInset: 16
    topPadding: 16; bottomPadding: 8; leftPadding: 8; rightPadding: 24
    focus: true
    closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutside
    onAboutToShow: selected = -1
    onAboutToHide: if (moving) placement.cancel()
    background: DockSurface { material: menu.material; tint: "#3d3d3d" }

    function activate(index: int): void {
        if (!placement?.spaceId || (!placement.fits && index === 0)) return;
        if (added && index === 0 && !moving) {
            selected = 0;
            placement.beginKeyboard();
            return;
        }
        if (moving && index === 0) placement.commit();
        else placement.setAdded(!added);
        close();
    }
    component Choice: Button {
        id: choice
        required property int index
        width: parent.width
        height: 28
        enabled: menu.placement?.fits || index === 1
        focusPolicy: Qt.NoFocus
        hoverEnabled: true
        onHoveredChanged: if (hovered && !menu.moving) menu.selected = index
        onClicked: menu.activate(index)
        background: Rectangle {
            radius: 4
            color: menu.selected === choice.index || choice.down ? "#452af4" : "transparent"
        }
        contentItem: Text {
            leftPadding: 4
            font: menu.font
            text: choice.text
            color: menu.selected === choice.index || choice.down ? "white" : menu.ink
            opacity: choice.enabled ? 1 : 0.53
            verticalAlignment: Text.AlignVCenter
        }
    }
    contentItem: Column {
        focus: true
        spacing: 3
        Keys.onPressed: event => {
            if (menu.moving) {
                menu.placement.handleKey(event);
                if (!menu.moving) menu.close();
            } else if ([Qt.Key_Up, Qt.Key_Down, Qt.Key_Tab, Qt.Key_Backtab].includes(event.key)) {
                event.accepted = true;
                menu.selected = menu.added && (menu.selected === 0 ||
                    (menu.selected < 0 && [Qt.Key_Up, Qt.Key_Backtab].includes(event.key))) ? 1 : 0;
            } else if ([Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space].includes(event.key)) {
                event.accepted = true;
                if (!event.isAutoRepeat) menu.activate(Math.max(menu.selected, 0));
            }
        }
        Choice {
            index: 0
            text: !menu.added ? qsTr("Add clock to Home") : menu.moving
                ? qsTr("← ↑ ↓ →   Return to place") : qsTr("Move clock with keys")
        }
        Choice { index: 1; visible: menu.added; text: qsTr("Remove clock from Home") }
    }
}
