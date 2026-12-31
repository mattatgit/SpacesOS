import QtQuick
import QtQuick.Controls.Basic

Button {
    id: chip
    property bool chosen: false
    property color ink: "#222727"
    implicitHeight: 30
    implicitWidth: Math.max(30, label.implicitWidth+20)
    hoverEnabled: true
    focusPolicy: Qt.TabFocus
    background: Rectangle {
        radius: height/2
        color: chip.chosen ? chip.ink : chip.down ? "#25000000" : chip.hovered ? "#12000000" : "transparent"
        border.width: chip.visualFocus ? 2 : 0; border.color: "#5586f9"
    }
    contentItem: Text {
        id: label
        text: chip.text
        font.family: "Inter Tight"; font.pixelSize: 13; font.weight: Font.DemiBold
        color: !chip.enabled ? "#969997" : chip.chosen ? "white" : chip.ink
        verticalAlignment: Text.AlignVCenter; horizontalAlignment: Text.AlignHCenter
    }
}
