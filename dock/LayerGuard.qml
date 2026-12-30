import QtQuick
import Quickshell

// Keep the model, service processes and all three PanelWindows alive. When
// Qt replaces a screen, the new screen property alone does not remap the
// underlying Wayland surfaces. Pulse visibility once after the output settles.
QtObject {
    id: guard
    required property DesktopState desktop
    required property var wallpaper
    required property var bar
    required property var strip
    readonly property var target: desktop.kwin ? desktop.approvedScreen : null
    property bool showing: !desktop.kwin
    readonly property bool online: !desktop.kwin || (!!target && showing)
    readonly property bool mapped: !!target && online && target.width > 0 && target.height > 0
        && wallpaper.backingWindowVisible && bar.backingWindowVisible && strip.backingWindowVisible
        && wallpaper.screen === target && bar.screen === target && strip.screen === target
        && wallpaper.width === target.width && wallpaper.height === target.height
        && bar.width === target.width && bar.height === 48
        && strip.width === target.width && strip.height === strip.implicitHeight && strip.height === target.height
    property int generation: 0
    property bool armed: false
    function remap(): string {
        if (!desktop.kwin || !target) return "blocked";
        if (settle.running) return "pending";
        armed = false;
        showing = false;
        settle.start();
        return "remapping";
    }
    onTargetChanged: {
        if (!desktop.kwin) return;
        showing = false;
        armed = false;
        settle.stop();
        if (target) settle.start();
    }
    Component.onCompleted: if (target && !showing) settle.restart()
    readonly property Timer settle: Timer {
        interval: 120
        onTriggered: if (guard.target) {
            guard.generation++;
            guard.showing = true;
        }
    }
    // One attempt per loss. Ordinary resize/configure events settle without
    // intervention. A persistently broken surface cannot keep restarting.
    readonly property Timer stable: Timer {
        interval: 1800
        running: guard.mapped && !guard.armed
        onTriggered: guard.armed = true
    }
    readonly property Timer lost: Timer {
        interval: 500
        running: guard.online && guard.armed && !guard.mapped
        onTriggered: guard.remap()
    }
}
