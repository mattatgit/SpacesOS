import QtQuick
import QtQuick.Controls.Basic

AbstractButton {
    id: control
    property bool selected: false
    property bool centred: false
    property string vector
    property string glyph: ""
    property string family
    property int pixels: 14
    property color ink: selected || hovered ? "#171717" : "#626662"
    property color fill: selected ? "#ebebeb" : "transparent"
    implicitHeight: 32
    implicitWidth: title.implicitWidth + (glyph ? 52 : 24)
    hoverEnabled: true
    focusPolicy: Qt.StrongFocus
    Keys.onReturnPressed: click()
    Keys.onEnterPressed: click()
    background: Rectangle {
        radius: 8
        color: control.down ? "#dedede" : control.hovered ? "#e5e6e5" : control.fill
        border.color: control.visualFocus ? "#686d69" : "transparent"
    }
    contentItem: Item {
        Image {
            visible: !!control.glyph || !!control.vector
            source: control.vector ? "assets/manager/" + control.vector + ".svg" : control.glyph ? "assets/manager/" + control.glyph + ".png" : ""
            x: control.centred ? (parent.width - width) / 2 : 8
            anchors.verticalCenter: parent.verticalCenter
            opacity: control.selected || control.hovered ? 1 : 0.68
        }
        Text {
            id: title
            anchors.fill: parent
            anchors.leftMargin: control.centred ? 0 : (control.glyph || control.vector) ? 40 : 8
            anchors.rightMargin: control.centred ? 0 : 8
            verticalAlignment: Text.AlignVCenter
            horizontalAlignment: control.centred ? Text.AlignHCenter : Text.AlignLeft
            text: control.text; textFormat: Text.PlainText; elide: Text.ElideRight
            font.family: control.family; font.pixelSize: control.pixels
            font.weight: control.selected ? Font.DemiBold : Font.Medium
            font.variableAxes: ({ "wght": control.selected ? 600 : 500 })
            color: control.ink
        }
    }
}
