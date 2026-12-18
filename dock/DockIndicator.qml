import QtQuick

Rectangle {
    required property real dockHeight
    readonly property real factor: dockHeight / 64

    y: 56 * factor
    width: 8 * factor
    height: 4 * factor
    radius: height / 2
    color: "white"
}
