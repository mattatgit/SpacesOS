import QtQuick
import QtQuick.Controls.Basic

AbstractButton {
    id: button
    required property var host
    property string symbol: ""
    property bool selected: false
    property bool arrow: false
    property string count: ""
    property int iconSize: 16
    property color tint: host.ink
    property color normal: selected ? host.press : "transparent"
    property color highlight: host.press
    property int paddingX: 9
    property int gap: 6
    property real weight: 550
    property int pixels: 13
    implicitWidth: text ? line.implicitWidth + 2 * paddingX : 31
    implicitHeight: 30
    hoverEnabled: true
    opacity: enabled ? 1 : 0.34
    focusPolicy: Qt.TabFocus
    Keys.onReturnPressed: click()
    Keys.onEnterPressed: click()
    background: Rectangle {
        color: button.hovered || button.down ? button.highlight : button.normal
        radius: button.height < 28 ? 6 : 8
        border.width: button.visualFocus ? 1.5 : 0
        border.color: button.host.ink
    }
    contentItem: Item {
        Row {
            id: line
            anchors.centerIn: parent; spacing: button.gap
            NextGlyph {
                anchors.verticalCenter: parent.verticalCenter
                visible: !!button.symbol
                symbol: button.symbol; scale: button.iconSize/18
                ink: button.selected && symbol === "star" ? button.host.accent : button.tint
                filled: button.selected && symbol === "star"
            }
            Text {
                visible: !!text
                anchors.verticalCenter: parent.verticalCenter
                text: button.text; textFormat: Text.PlainText; color: button.tint
                font.family: button.host.family; font.pixelSize: button.pixels
                font.variableAxes: ({"wght":button.weight})
            }
            Text {
                visible: !!text
                anchors.verticalCenter: parent.verticalCenter
                text: button.count; color: button.host.meta
                font.family: button.host.family; font.pixelSize: 13
                font.variableAxes: ({"wght":480})
            }
            Item {
                visible: button.arrow; width: 12; height: 18
                NextGlyph { anchors.centerIn: parent; symbol:"down"; ink:button.tint; scale:0.72 }
            }
        }
    }
}
