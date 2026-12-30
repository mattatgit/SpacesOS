import QtQuick
import QtQuick.Controls.Basic
import Quickshell
import Quickshell.Io

// A read-only view of the current login. No monitor-provided text or
// capabilities are used to decide where Home may be shown.
Item {
    id: card
    required property DesktopState desktop
    readonly property var material: desktop.materials?.paint("menu", true) ?? null
    readonly property color ink: material?.ink ?? "white"
    readonly property var screen: desktop.approvedScreen
    property int external: -2
    property int scalePercent: 0
    implicitWidth: 368
    implicitHeight: 238

    function readLayout(data: string): void {
        try {
            const outputs = JSON.parse(data).outputs.filter(o => o.connected);
            // A nested Wayland output may omit enabled. Only the screen
            // already confirmed by the shell can supply that missing bit.
            const active = outputs.filter(o => o.enabled ?? (o.name === screen?.name));
            if (active.length === 1 && active[0].name === screen?.name && active[0].scale > 0) {
                external = outputs.length - 1;
                scalePercent = Math.round(active[0].scale * 100);
                return;
            }
        } catch (_) {}
        external = -1;
        scalePercent = 0;
    }
    Process {
        id: query
        command: [Quickshell.env("SPACES_KWIN_OUTPUTS"), "-j"]
        stdout: StdioCollector { onStreamFinished: card.readLayout(text) }
        onExited: (code, status) => { if (code || status) card.readLayout(""); }
    }
    // A connected but inhibited monitor need not be a Qt screen.
    Timer {
        running: card.visible
        triggeredOnStart: true
        repeat: true
        interval: 2000
        onTriggered: if (!query.running) query.running = true
    }
    MouseArea { anchors.fill: parent; acceptedButtons: Qt.AllButtons }
    DockSurface { anchors.fill: parent; material: card.material; tint: "#323232" }
    component LabelText: Text {
        font.family: card.desktop.fontFamily
        color: card.ink
        font.pixelSize: 14
        font.weight: Font.Medium
        textFormat: Text.PlainText
    }
    LabelText { x: 22; y: 17; text: qsTr("Displays"); font.pixelSize: 20; font.weight: Font.DemiBold }
    Rectangle {
        x: 22; y: 58; width: 324; height: 68; radius: 10
        color: Qt.alpha(card.ink, 0.07)
        Rectangle {
            x: 16; y: 18; width: 48; height: 30; radius: 4
            border.width: 2; border.color: card.ink; color: "transparent"
            Rectangle { x: -3; y: 32; width: 54; height: 2; radius: 1; color: card.ink }
        }
        LabelText { x: 82; y: 14; text: qsTr("Laptop display"); font.weight: Font.DemiBold }
        LabelText {
            x: 82; y: 36; opacity: 0.8
            text: card.scalePercent
                ? qsTr("Main display  ·  %1% scale").arg(card.scalePercent)
                : qsTr("Main display")
        }
    }
    LabelText {
        x: 22; y: 139; width: 324; wrapMode: Text.WordWrap
        text: card.external === -2 ? qsTr("Only the laptop display is active.")
            : card.external < 0 ? qsTr("Display connection status unavailable.")
            : !card.external ? qsTr("No external display connected.")
            : card.external === 1 ? qsTr("External display connected. It’s off to keep your desktop private.")
            : qsTr("External displays are off to keep your desktop private.")
    }
    Button {
        id: done
        x: 264; y: 188; width: 82; height: 32
        text: qsTr("Done")
        background: Rectangle {
            color: done.down ? "#3821ce" : done.hovered ? "#6652ff" : "#452af4"
            radius: 7
            border.color: done.visualFocus ? card.ink : "transparent"
        }
        contentItem: LabelText {
            text: done.text; color: "white"
            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter
        }
        onClicked: card.desktop.displaysOpen = false
    }
    Shortcut { sequences: ["Escape", "Return", "Enter"]; onActivated: card.desktop.displaysOpen = false }
}
