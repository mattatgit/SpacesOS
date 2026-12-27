import QtQuick
import Quickshell
import Quickshell.Wayland

PanelWindow {
    id: window
    required property DesktopState desktop
    anchors { top: true; bottom: true; left: true; right: true }
    exclusionMode: ExclusionMode.Ignore
    WlrLayershell.namespace: "spaces-manager"
    WlrLayershell.layer: WlrLayer.Overlay
    WlrLayershell.keyboardFocus: WlrKeyboardFocus.Exclusive
    property bool online: true
    visible: online && desktop.filesAvailable && !!desktop.managerMode && !desktop.files.temporary
    // All candidate layers share KWinBridge's checked focus return.
    Loader {
        anchors.fill: parent
        active: window.desktop.filesAvailable
        sourceComponent: FilesApps {
            desktop: window.desktop
        }
    }
}
