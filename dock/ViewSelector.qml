import QtQuick
import QtQuick.Effects

Item {
    id: control
    required property bool list
    required property string family
    signal choose(bool listView)
    implicitWidth: 88; implicitHeight: 48

    // The export includes a square grey margin around the 64 x 24 switch.
    // Keep native hit areas larger than the artwork, including in the sidebar.
    Rectangle {
        id: shape
        anchors.centerIn: parent
        width: Math.min(64, parent.width); height: 24; radius: 8
        layer.enabled: true; visible: false
    }
    Image {
        anchors.centerIn: parent
        width: shape.width; height: shape.height
        source: control.list ? "assets/manager/list.png" : "assets/manager/grid.png"
        sourceClipRect: Qt.rect(12, 12, 64, 24)
        layer.enabled: true
        layer.effect: MultiEffect { maskEnabled: true; maskSource: shape }
    }
    Rectangle {
        anchors.fill: shape; radius: shape.radius
        color: "transparent"; border.color: "#15000000"
    }
    Row {
        anchors.centerIn: parent
        Repeater {
            model: ["grid", "list"]
            ManagerButton {
                required property string modelData
                objectName: "view-" + modelData
                width: Math.min(36, control.width/2); height: Math.min(34, control.height)
                family: control.family
                centred: true
                selected: control.list === (modelData === "list")
                Accessible.name: modelData === "list" ? qsTr("List view") : qsTr("Grid view")
                Accessible.checked: selected
                background: Rectangle {
                    radius: 8
                    color: parent.down ? "#22000000" : parent.hovered ? "#11000000" : "transparent"
                    border.color: parent.visualFocus ? "#57665c" : "transparent"
                }
                onClicked: control.choose(modelData === "list")
            }
        }
    }
}
