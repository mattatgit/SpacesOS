import QtQuick
import Quickshell
import Quickshell.Wayland

// labwc hides the frame and Top layer during true fullscreen. Only the
// edge and the revealed control take pointer input. Never take keyboard focus.
PanelWindow {
    id: panel
    required property string family
    required property var modelData
    screen: modelData
    property var bridge: null
    readonly property var target: bridge ? bridge.snapshot.focused : ToplevelManager.activeToplevel
    readonly property bool eligible: bridge ? !!target && bridge.snapshot.windows.some(w =>
        w.id === target && w.space === bridge.snapshot.space && w.fullscreen && !w.minimized) : !!target?.activated && target.fullscreen && !target.minimized
        && !target.appId.startsWith("org.spacesos.StudioPeer.")
        && target.screens.includes(modelData)
    property bool revealed: false
    visible: eligible
    onTargetChanged: revealed = false
    onEligibleChanged: revealed = false
    anchors { top: true; left: true; right: true }
    implicitHeight: 48
    color: "transparent"
    exclusionMode: ExclusionMode.Ignore
    WlrLayershell.layer: WlrLayer.Overlay
    WlrLayershell.namespace: "spaces-restore"
    WlrLayershell.keyboardFocus: WlrKeyboardFocus.None
    mask: Region {
        item: edge
        Region { item: panel.revealed ? restore : null }
    }
    Timer {
        interval: 1500
        running: panel.revealed && !edge.containsMouse && !restore.hovered
        onTriggered: panel.revealed = false
    }
    MouseArea {
        id: edge
        width: parent.width; height: 2
        hoverEnabled: true
        onEntered: panel.revealed = true
    }
    ManagerButton {
        id: restore
        visible: panel.revealed
        anchors.horizontalCenter: parent.horizontalCenter
        width: label.implicitWidth + 52; height: 40
        family: panel.family
        property var pressedWindow: null
        onPressed: pressedWindow = panel.target
        onClicked: {
            if (!panel.eligible || pressedWindow !== panel.target) return;
            if (panel.bridge) panel.bridge.dispatch({op:"restoreFullscreen", id:pressedWindow});
            else pressedWindow.fullscreen = false;
        }
        Accessible.name: qsTr("Leave fullscreen")
        background: Rectangle {
            radius: 10; color: restore.down ? "#dcdedc" : restore.hovered ? "#ebebeb" : "#fafafa"
            border.color: "#26000000"
        }
        contentItem: Item {
            Row {
                spacing: 9
                anchors.centerIn: parent
                Item {
                    width: 14; height: 14
                    anchors.verticalCenter: parent.verticalCenter
                    Repeater {
                        model: 4
                        Image {
                            required property int index
                            readonly property bool leftSide: index % 2 === 0
                            width: 4.7; height: 4.7
                            x: leftSide ? 0.9 : 8.4; y: index < 2 ? 0.9 : 8.4
                            mirror: leftSide; mirrorVertically: index < 2
                            source: "file://" + Quickshell.shellPath("../session/window-controls/light-return-"
                                + (leftSide ? "left" : "right") + ".svg")
                        }
                    }
                }
                Text {
                    id: label
                    text: qsTr("Restore")
                    color: "#171717"; font.family: panel.family; font.pixelSize: 14; font.weight: Font.DemiBold
                }
            }
        }
    }
}
