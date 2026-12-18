import QtQuick

Item {
    id: dock
    required property DockState dockState
    required property string tooltipFont
    required property bool returnHovered
    readonly property real slotWidth: Math.min(height * 0.88, (width - 16) / Math.max(1, apps.count))
    readonly property real iconSize: Math.min(slotWidth - 4, height * 0.625)
    readonly property int hitHeight: Math.ceil((height + iconSize) / 2)
    implicitWidth: 16 + apps.count * height * 0.88
    implicitHeight: dockState.profile
    function focusFirst(): void { apps.itemAt(0)?.forceActiveFocus(Qt.OtherFocusReason); }

    Item { id: tips; z: 1; width: parent.width; anchors.bottom: parent.top; anchors.bottomMargin: 8 }
    Repeater {
        id: apps
        model: dock.dockState.applications
        DockButton {
            id: button
            required property int index
            required property var modelData
            objectName: "launch-" + modelData.id
            x: 8 + index * dock.slotWidth
            width: dock.slotWidth
            height: dock.hitHeight
            label: modelData.name
            tooltipFont: dock.tooltipFont
            tooltipLayer: tips
            onClicked: dock.dockState.applicationRequested(modelData.id)
            onMoveFocus: step => apps.itemAt((index + step + apps.count) % apps.count)
                .forceActiveFocus(step > 0 ? Qt.TabFocusReason : Qt.BacktabFocusReason)
            background: Rectangle {
                anchors.centerIn: parent; anchors.verticalCenterOffset: icon.anchors.verticalCenterOffset; width: icon.width + 6; height: width; radius: 6
                color: "transparent"; border.color: "white"; visible: button.visualFocus
            }
            contentItem: Item {
                DockIndicator {
                    objectName: button.objectName + "-indicator"
                    anchors.horizontalCenter: parent.horizontalCenter
                    dockHeight: dock.height
                    visible: dock.dockState.hasWindow(button.modelData.id)
                }
                Image {
                    id: icon
                    anchors.centerIn: parent
                    anchors.verticalCenterOffset: (dock.height - button.height) / 2 - (dock.returnHovered ? 4 : 0)
                    width: dock.iconSize; height: width
                    source: button.modelData.icon
                    sourceSize: button.modelData.inkpad ? Qt.size(96, 96) : Qt.size(-1, -1)
                    fillMode: Image.PreserveAspectFit; mipmap: true
                    scale: button.hovered ? 0.96 : 1
                    Behavior on scale { NumberAnimation { duration: 100 } }
                    Behavior on anchors.verticalCenterOffset { NumberAnimation { duration: 100 } }
                }
            }
        }
    }
}
