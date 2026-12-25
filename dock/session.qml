//@ pragma AppId org.spacesos.Shell
import QtQuick
import Quickshell
import Quickshell.Wayland

ShellRoot {
    settings.watchFiles: false
    DesktopState { id: desktop; independent: true }
    WorkspaceBridge { desktop: desktop }
    Loader {
        active: desktop.kwin && Quickshell.env("SPACES_CHECK") === "1"
        sourceComponent: CandidateChecks { stateRef: desktop; menu: appMenu; barRef: bar; viewRef: dock }
    }
    ApplicationMenu { id: appMenu; applications: desktop.applications; compositor: desktop.kwin ? desktop.compositor : null }

    PanelWindow {
        id: wallpaper
        anchors { left: true; right: true; top: true; bottom: true }
        exclusionMode: ExclusionMode.Ignore
        WlrLayershell.namespace: "spaces-wallpaper"
        WlrLayershell.layer: WlrLayer.Background
        // Pass only the bare wallpaper through to labwc's Desktop context.
        mask: Region { width: desktop.kwin ? wallpaper.width : 0; height: wallpaper.height }
        color: "#242725"
        SpaceScene {
            anchors.fill: parent; navigation: desktop.navigation
            visible: navigation.inside; reducedMotion: desktop.reducedMotion
        }
        MouseArea {
            anchors.fill: parent
            enabled: desktop.kwin
            onClicked: desktop.compositor.dispatch({op:"background"})
        }
    }
    PanelWindow {
        screen: wallpaper.screen
        anchors { left: true; right: true; top: true }
        implicitHeight: 48
        exclusiveZone: 48
        WlrLayershell.namespace: "spaces-bar"
        WlrLayershell.keyboardFocus: WlrKeyboardFocus.None
        color: "transparent"
        SpaceBar {
            id: bar
            anchors.fill: parent
            desktop: desktop; applicationMenu: appMenu
            onShowOverview: desktop.showOverview()
            onExitSession: desktop.loginSession ? Quickshell.execDetached(["spaces-control", "logout"]) : Qt.quit()
            onLaunchNotes: desktop.kwin ? desktop.compositor.launch("org.spacesos.Notes") : Quickshell.execDetached(["gjs", Quickshell.shellPath("../session/notes.js")])
            onLaunchViewer: desktop.kwin ? desktop.compositor.launch("colour") : Quickshell.execDetached(["gtk3-icon-browser"])
        }
    }
    PanelWindow {
        screen: wallpaper.screen
        anchors { bottom: true; left: true; right: true }
        implicitHeight: dock.implicitHeight
        exclusiveZone: dock.currentDock.height + dock.edgeInset
        WlrLayershell.namespace: "spaces-dock"
        WlrLayershell.keyboardFocus: WlrKeyboardFocus.OnDemand
        color: "transparent"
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
        }
        BackgroundEffect.blurRegion: desktop.kwin && Quickshell.env("SPACES_BLUR") === "1" ? glass : null
        mask: Region {
            item: dock.currentDock
            Region { item: dock.activityTarget }
            Region { item: dock.requestTarget }
            Region { item: dock.replyTarget }
            Region {
                // Include the whole bottom band, even beyond the sub-dock.
                x: 0; y: dock.height - dock.returnHeight
                width: dock.width; height: dock.returnHeight
            }
        }
        DockView {
            id: dock
            anchors.fill: parent
            availableHeight: wallpaper.height - 48
            dockState: desktop
            tooltipFont: desktop.fontFamily
            unobstructed: !desktop.kwin && ToplevelManager.toplevels.values.length === 0
        }
    }
    PanelWindow {
        screen: wallpaper.screen
        anchors { top: true; right: true }
        margins { top: 64; right: 16 }
        implicitWidth: desktop.arloOpen
            ? Math.min(408, Math.max(300, (wallpaper.width - dock.currentDock.width) / 2 - 32))
            : Math.min(408, wallpaper.width - 32)
        implicitHeight: Math.min(612, Math.max(1, wallpaper.height - 80))
        exclusionMode: ExclusionMode.Ignore
        visible: desktop.sidebarOpen || sidebar.showing
        WlrLayershell.namespace: "spaces-sidebar"
        WlrLayershell.keyboardFocus: WlrKeyboardFocus.OnDemand
        color: "transparent"
        SpaceSidebar { id: sidebar; anchors.fill: parent; desktop: desktop }
    }
}
