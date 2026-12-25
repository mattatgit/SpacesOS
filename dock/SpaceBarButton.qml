import QtQuick
import QtQuick.Controls.Basic

Button {
    id: button
    property color ink: "white"
    // Hit the full panel, including the output edge. Keep the original
    // 32 px painted button and its popup anchor centred.
    height: 48
    topInset: 8; bottomInset: 8
    // Wayland positions a popup relative to the whole parent item even if
    // Qt was given an explicit y. Anchor to the inset artwork.
    // A cancelled press can still have a release pending. Only for an
    // edge handoff, keep that release off the first menu command.
    property bool edgeHandoff: false
    readonly property Item popupAnchor: edgeHandoff ? button : background
    property Item dismissed: null
    signal activated()

    // A duplicate down within a few milliseconds of release used to close
    // the new popup immediately. Coalesce only bar clicks, never client input.
    Timer {
        id: settle
        interval: 32
        onTriggered: if (button.visible && button.enabled) button.activated()
    }
    onPressed: { settle.stop(); edgeHandoff = false; }
    onClicked: settle.restart()
    onCanceled: {
        // Switching popups can cancel the new press. Clicking the original
        // anchor should simply leave its menu dismissed.
        if (dismissed && dismissed !== button) {
            edgeHandoff = pressY >= height - bottomInset;
            settle.restart();
        }
    }
    leftPadding: 8; rightPadding: 8
    hoverEnabled: true
    contentItem: Text {
        text: button.text; font: button.font; color: button.ink
        verticalAlignment: Text.AlignVCenter; horizontalAlignment: Text.AlignHCenter
        textFormat: Text.PlainText
    }
    background: Rectangle {
        radius: 4
        color: button.hovered || button.down || button.checked ? Qt.alpha(button.ink, 0.2) : "transparent"
        border.width: button.visualFocus ? 1 : 0; border.color: button.ink
    }
}
