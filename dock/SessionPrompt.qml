import QtQuick
import Quickshell
import Quickshell.Wayland
import Quickshell.Io

PanelWindow {
    id: prompt
    required property DesktopState desktop
    required property bool online
    readonly property bool fixture: desktop.kwin && !desktop.kwinLogin
        && Quickshell.env("SPACES_CHECK") === "--check-confirmations"
    readonly property bool available: online && desktop.personal && (desktop.kwinLogin || fixture)
    readonly property bool opened: card.opened
    readonly property bool confirming: card.confirming
    property int simulated: 0
    function request(command: string): void {
        if (available && !dispatcher.running && !accepted) card.present(command);
    }
    property bool accepted: false
    onAvailableChanged: if (!available && opened) card.choose(false)
    visible: available && opened
    anchors { left: true; top: true; right: true; bottom: true }
    exclusionMode: ExclusionMode.Ignore
    WlrLayershell.namespace: "spaces-confirmation"
    WlrLayershell.layer: WlrLayer.Overlay
    WlrLayershell.keyboardFocus: WlrKeyboardFocus.Exclusive
    color: "transparent"
    property Region region: Region { item: card; radius: 24 }
    BackgroundEffect.blurRegion: card.translucent ? region : null
    MouseArea { anchors.fill: parent; acceptedButtons: Qt.AllButtons; onWheel: wheel => wheel.accepted = true }
    SessionCard {
        id: card
        anchors.centerIn: parent
        family: prompt.desktop.fontFamily
        reducedMotion: prompt.desktop.reducedMotion
        textScale: Math.max(1, Math.min(2, Number(Quickshell.env("SPACES_TEXT_SCALE")) || 1))
        portrait: prompt.fixture ? "" : prompt.desktop.portrait
        translucent: prompt.desktop.library.live && Quickshell.env("SPACES_REDUCED_TRANSPARENCY") !== "1"
        onConfirmed: command => {
            if (!prompt.available || dispatcher.running || prompt.accepted) return;
            if (prompt.fixture) { prompt.simulated++; return; }
            if (!prompt.desktop.kwinLogin) return;
            prompt.accepted = true;
            dispatcher.command = ["python3","-B",Quickshell.shellPath("../session/kwin/session_action.py"),command];
            dispatcher.running = true;
        }
    }
    Process {
        id: dispatcher
        onExited: (code, status) => {
            if (!code && status === 0) return;
            prompt.accepted = false;
            prompt.desktop.quitError = code === 3
                ? qsTr("Finish saving or close the remaining windows, then try again.")
                : qsTr("The system refused this request. Check permissions and pending work.");
            prompt.desktop.clearLaunchError.restart();
        }
    }
}
