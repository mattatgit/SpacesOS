import QtQuick
import QtQuick.Controls.Basic

AbstractButton {
    id: control
    property bool dark: false
    property bool selected: false
    property bool centred: false
    property real artworkOpacity: selected || hovered ? 1 : 0.68
    property string vector
    property string itemArt: ""
    property string glyph: ""
    property string family
    property int pixels: 14
    property color ink: dark ? "#ffffff" : selected || hovered ? "#171717" : "#626662"
    property color fill: selected ? "#ebebeb" : "transparent"
    implicitHeight: 32
    implicitWidth: title.implicitWidth + (glyph ? 52 : 24)
    hoverEnabled: true
    focusPolicy: Qt.StrongFocus
    Keys.onReturnPressed: click()
    Keys.onEnterPressed: click()
    background: Rectangle {
        radius: 8
        color: control.dark ? (control.down ? "#36ffffff" : control.hovered ? "#20ffffff" : "transparent")
                 : control.down ? "#dedede" : control.hovered ? "#e5e6e5" : control.fill
        border.color: control.visualFocus ? "#686d69" : "transparent"
    }
    contentItem: Item {
        Image {
            visible: !!control.glyph || !!control.vector || !!control.itemArt
            width: control.itemArt ? 24 : implicitWidth
            height: control.itemArt ? 24 : implicitHeight
            fillMode: Image.PreserveAspectFit
            asynchronous: !!control.itemArt
            autoTransform: true
            cache: !control.itemArt
            sourceSize: control.itemArt ? Qt.size(48, 48) : Qt.size(-1,-1)
            source: control.itemArt || (control.vector ? "assets/manager/" + control.vector + ".svg" : control.glyph ? "assets/manager/" + control.glyph + ".png" : "")
            x: control.centred ? (parent.width - width) / 2 : 8
            anchors.verticalCenter: parent.verticalCenter
            opacity: control.artworkOpacity
        }
        Text {
            id: title
            anchors.fill: parent
            anchors.leftMargin: control.centred ? 0 : (control.glyph || control.vector || control.itemArt) ? 40 : 8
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
