import QtQuick
import Quickshell
import Quickshell.Wayland

PanelWindow {
    id: window
    required property DesktopState desktop
    // labwc restores focus on unmap. The separate KWin adapter needs an
    // explicit request for an unchanged, owned window on the same desktop.
    property var focusBridge: null
    property string previous: ""
    property string origin: ""
    anchors { top: true; bottom: true; left: true; right: true }
    exclusionMode: ExclusionMode.Ignore
    WlrLayershell.namespace: "spaces-manager"
    WlrLayershell.layer: WlrLayer.Overlay
    WlrLayershell.keyboardFocus: WlrKeyboardFocus.Exclusive
    visible: desktop.filesAvailable && !!desktop.managerMode
    // KWin transfers keyboard focus on the initial dock press, before
    // the click opens Tools. Retain that context only for this interaction.
    Connections {
        target: window.focusBridge
        function onSnapshotChanged(): void {
            const s = window.focusBridge.snapshot;
            if (!window.desktop.personal || s.space !== "home") {
                window.previous = "";
            } else if (s.focused) {
                forget.stop();
                window.previous = s.focused;
                window.origin = s.desktop;
            } else if (!window.visible && !window.desktop.toolsOpen) forget.restart();
        }
    }
    Timer {
        id: forget
        interval: 450
        onTriggered: if (!window.visible && !window.desktop.toolsOpen) window.previous = ""
    }
    function restoreFocus(): void {
        if (!previous || !desktop.personal || !focusBridge || visible) return;
        const s = focusBridge.snapshot;
        if (s.desktop !== origin || s.space !== "home" || s.focused) return;
        if (s.windows.some(w => w.id === previous && w.space === "home"
                && w.desktop === origin && !w.ambiguous && !w.minimized))
            focusBridge.dispatch({op:"activate", id:previous});
    }
    Loader {
        anchors.fill: parent
        active: window.desktop.filesAvailable
        sourceComponent: FilesApps {
            desktop: window.desktop
            onDismissed: Qt.callLater(window.restoreFocus)
        }
    }
}
