import QtQuick

// Common #77 card surface. Passive receipts have no hover, focus or actions.
Rectangle {
    required property bool dark
    property bool urgent: false
    property bool highlighted: false
    readonly property color ink: dark ? "#ffffff" : "#212521"
    readonly property color secondary: dark ? "#a5aca7" : "#737b75"
    anchors.fill: parent
    color: dark ? "#202420" : "#ffffff"
    radius: 16
    border.color: highlighted ? "#9782ed" : urgent ? "#eb9237" : "transparent"
    border.width: highlighted || urgent ? 1.5 : 0
}
