import QtQuick
import "DockProfiles.js" as Profiles

Item {
    id: dock
    required property DockState dockState
    required property string tooltipFont
    required property bool returnHovered
    readonly property real inset: height * 0.094
    readonly property real gap: height * 0.1875
    readonly property real slotWidth: Math.min(height * 0.8125, (width - 2 * (inset + gap)) / buttons.count)
    readonly property real iconSize: Math.min(slotWidth - 4, height * 0.625)
    readonly property int hitHeight: Math.ceil((height + iconSize) / 2)
    readonly property int pinCount: dockState.applications.length
    implicitWidth: 2 * (inset + gap) + (pinCount + 2) * height * 0.8125
    implicitHeight: dockState.profile
    function focusFirst(): void { buttons.itemAt(0)?.forceActiveFocus(Qt.OtherFocusReason); }
    // Insertion boundaries, including the empty range, for the later pin editor.
    function pinBoundary(index: int): real { return inset + gap + (index + 1) * slotWidth; }

    Item { id: tips; z: 1; width: parent.width; anchors.bottom: parent.top; anchors.bottomMargin: 8 }
    Repeater {
        model: 2
        DockDivider {
            required property int index
            dockState: dock.dockState
            centerX: index ? dock.pinBoundary(dock.pinCount) + dock.gap / 2 : dock.pinBoundary(0) - dock.gap / 2
            source: "assets/" + Profiles.atHeight(dock.height).divider
        }
    }
    Repeater {
        id: buttons
        model: [{name: qsTr("Apps"), icon: Qt.resolvedUrl("assets/manager/apps.png")}]
            .concat(dock.dockState.applications, [{name: qsTr("Bin"),
                icon: Qt.resolvedUrl(dock.dockState.binFull ? "assets/bin-full.png" : "assets/bin-empty.png")}])
        DockButton {
            id: button
            required property int index
            required property var modelData
            readonly property bool bin: index === dock.pinCount + 1
            objectName: index === 0 ? "apps-grid" : bin ? "tools-bin" : "launch-" + modelData.id
            x: index === 0 ? dock.inset : dock.pinBoundary(index - 1) + (bin ? dock.gap : 0)
            width: dock.slotWidth
            height: dock.hitHeight
            label: modelData.name
            tooltipFont: dock.tooltipFont
            tooltipLayer: tips
            onClicked: {
                if (!index) dock.dockState.appsRequested();
                else if (bin) dock.dockState.activate("bin");
                else dock.dockState.applicationRequested(modelData.id);
            }
            onMoveFocus: step => buttons.itemAt((index + step + buttons.count) % buttons.count)
                .forceActiveFocus(step > 0 ? Qt.TabFocusReason : Qt.BacktabFocusReason)
            background: Item {}
            contentItem: Item {
                DockIndicator {
                    objectName: button.objectName + "-indicator"
                    anchors.horizontalCenter: parent.horizontalCenter
                    dockHeight: dock.height
                    visible: !!button.modelData.id && dock.dockState.hasWindow(button.modelData.id)
                }
                Rectangle {
                    anchors.centerIn: parent
                    anchors.verticalCenterOffset: (dock.height - button.height) / 2 - (dock.returnHovered ? 4 : 0)
                    Behavior on anchors.verticalCenterOffset { NumberAnimation { duration: 100 } }
                    width: dock.iconSize; height: width; radius: width / 5
                    gradient: Gradient {
                        GradientStop { position: 0; color: button.bin ? "transparent" : "#4df3f3f3" }
                        GradientStop { position: 1; color: button.bin ? "transparent" : "#4dc1c1c1" }
                    }
                    border.color: button.visualFocus ? "white" : "transparent"
                    Image {
                        anchors.centerIn: parent
                        width: parent.width * (button.bin ? 0.9 : 0.8); height: width
                        source: button.modelData.icon
                        sourceSize: Qt.size(96, 96)
                        fillMode: Image.PreserveAspectFit; mipmap: true
                        scale: button.hovered ? 0.96 : 1
                        Behavior on scale { NumberAnimation { duration: 100 } }
                    }
                }
            }
        }
    }
}
