import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Wayland
import "./dock"

ShellRoot {
    settings.watchFiles: false
    DesktopState { id: desktop }
    ApplicationMenu { id: appMenu; applications: desktop.applications }
    PanelWindow {
        id: wallpaper
        anchors { left: true; right: true; top: true; bottom: true }
        exclusionMode: ExclusionMode.Ignore
        WlrLayershell.layer: WlrLayer.Background
        mask: Region {}
        SpaceScene { anchors.fill: parent; navigation: desktop.navigation }
    }
    PanelWindow {
        anchors { left: true; right: true; top: true }
        implicitHeight: 48
        exclusiveZone: 48
        color: "transparent"
        SpaceBar { anchors.fill: parent; desktop: desktop; applicationMenu: appMenu }
    }
    PanelWindow {
        id: panel
        anchors { bottom: true; left: true; right: true }
        implicitHeight: dock.implicitHeight
        // Allow the test toplevel to extend behind the composer.
        exclusionMode: ExclusionMode.Ignore
        WlrLayershell.namespace: "spaces-dock"
        WlrLayershell.keyboardFocus: WlrKeyboardFocus.OnDemand
        color: "transparent"
        property bool clientVisible: false
        property bool sampling: false
        mask: Region {
            item: dock.currentDock
            Region { item: dock.activityTarget }
            Region { item: dock.requestTarget }
            Region { item: dock.replyTarget }
            Region { y: dock.height - dock.returnHeight; width: dock.width; height: dock.returnHeight }
        }
        // Moving rows are children of the composer. Track both translations
        // explicitly when the panel also changes size during a stream.
        component Glass: Region {
            required property Item target
            radius: 16
            x: target ? Math.round(target.x + (target.parent === dock ? 0 : dock.currentDock.x)) : 0
            y: target ? Math.round(target.y + (target.parent === dock ? 0 : dock.currentDock.y)) : 0
            width: target && target.visible && target.opacity > 0 ? Math.round(target.width) : 0
            height: width ? Math.round(target.height) : 0
        }
        property Region glass: Region {
            Glass { target: dock.currentDock }
            Glass { target: dock.requestTarget?.materialOpacity > 0 ? dock.requestTarget : null }
            Glass { target: dock.replyTarget?.materialOpacity > 0 ? dock.replyTarget : null }
            Glass { target: dock.activityTarget }
        }
        BackgroundEffect.blurRegion: Quickshell.env("PROBE_BLUR") === "1" ? glass : null
        DockView {
            id: dock
            anchors.fill: parent
            availableHeight: wallpaper.height - 48
            dockState: desktop
            tooltipFont: desktop.fontFamily
            unobstructed: !panel.clientVisible && Quickshell.env("PROBE_BLUR") !== "1"
        }
        FrameAnimation {
            running: panel.sampling
            onTriggered: console.log("FRAME", Math.round(frameTime * 1000000))
        }
        IpcHandler {
            target: "probe"
            function step(name: string): string {
                const a = desktop.arlo;
                switch (name) {
                case "prepare": desktop.setProfile(80); desktop.activate("bot"); a.selectConversation(0,true); break;
                case "client": panel.clientVisible = true; break;
                case "ask": a.edit("Describe the city from the river."); a.ask(); break;
                case "start": panel.sampling = true; break;
                case "stop": panel.sampling = false; break;
                case "cancel": if (a.busy) a.send("cancel",{id:a.latest.id}); break;
                case "resize": desktop.setProfile(64); break;
                case "dismiss": a.opened = false; break;
                case "reopen": a.opened = true; break;
                case "shared": desktop.navigation.enter("ithos"); break;
                }
                return [wallpaper.width,wallpaper.height,desktop.profile,a.cloud,a.latest?.state,a.opened,a.personal].join(",");
            }
        }
    }
}
