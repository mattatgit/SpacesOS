//@ pragma AppId org.spacesos.Shell
import QtQuick
import Quickshell
import Quickshell.Wayland
import Quickshell.Io

ShellRoot {
    settings.watchFiles: false
    DesktopState { id: desktop; independent: true }
    IpcHandler {
        target: "materials"
        function hide(): void {
            if (desktop.loginSession) desktop.studio.recover();
        }
    }
    IpcHandler {
        target: "dockKeys"
        function step(direction: string): void {
            if (direction === "Left" || direction === "Right")
                dock.step(direction === "Right" ? 1 : -1);
        }
    }
    WorkspaceBridge { desktop: desktop }
    ApplicationMenu { id: appMenu; applications: desktop.catalogue.installed }

    PanelWindow {
        id: wallpaper
        anchors { left: true; right: true; top: true; bottom: true }
        exclusionMode: ExclusionMode.Ignore
        WlrLayershell.namespace: "spaces-wallpaper"
        WlrLayershell.layer: WlrLayer.Background
        // Pass only the bare wallpaper through to labwc's Desktop context.
        mask: Region {}
        color: "#242725"
        SpaceScene {
            anchors.fill: parent; navigation: desktop.navigation
            visible: navigation.inside; reducedMotion: desktop.reducedMotion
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
            anchors.fill: parent
            desktop: desktop; applicationMenu: appMenu
            onShowOverview: desktop.showOverview()
            onExitSession: desktop.loginSession ? Quickshell.execDetached(["spaces-control", "logout"]) : Qt.quit()
            onLaunchNotes: Quickshell.execDetached(["gjs", Quickshell.shellPath("../session/notes.js")])
            onLaunchViewer: Quickshell.execDetached(["gtk3-icon-browser"])
        }
    }
    PanelWindow {
        screen: wallpaper.screen
        anchors { bottom: true; left: true; right: true }
        // Allow the grabbed shortcut to follow the pointer outside the strip.
        // The mask and reserved work area remain dock-sized throughout the drag.
        implicitHeight: desktop.toolsOpen || desktop.arloOpen || dock.stepping ? wallpaper.height : dock.implicitHeight
        exclusiveZone: dock.currentDock.height + dock.edgeInset
        WlrLayershell.namespace: "spaces-dock"
        // The composer owns a temporary keyboard seat, including during
        // asynchronous replies. Release it on close and let labwc choose the
        // current topmost client. No stored window or global Escape binding.
        WlrLayershell.keyboardFocus: desktop.arloOpen || dock.stepping ? WlrKeyboardFocus.Exclusive : WlrKeyboardFocus.OnDemand
        color: "transparent"
        MouseArea {
            id: dismissArlo
            anchors.fill: parent
            visible: desktop.arloOpen || dock.stepping
            acceptedButtons: Qt.AllButtons
            onClicked: { if (dock.stepping) dock.finishStep(); else desktop.arlo.opened = false; }
        }
        mask: Region {
            item: dock.currentDock
            Region { item: dismissArlo.visible ? dismissArlo : null }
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
            unobstructed: ToplevelManager.toplevels.values.length === 0
        }
    }
    PanelWindow {
        screen: wallpaper.screen
        anchors { top: true; right: true }
        margins { top: 64; right: 16 }
        implicitWidth: desktop.arloOpen
            ? Math.min(408, Math.max(300, (wallpaper.width - dock.currentDock.width) / 2 - 32))
            : Math.min(408, wallpaper.width - 32)
        implicitHeight: Math.min(1128, Math.max(1, wallpaper.height - 80 - desktop.profile))
        mask: Region {
            item: sidebar.chatTarget
            Region { item: sidebar.filesTarget }
        }
        exclusionMode: ExclusionMode.Ignore
        visible: desktop.sidebarOpen || sidebar.showing
        WlrLayershell.namespace: "spaces-sidebar"
        WlrLayershell.keyboardFocus: WlrKeyboardFocus.OnDemand
        color: "transparent"
        SpaceSidebar { id: sidebar; anchors.fill: parent; desktop: desktop }
    }
    PanelWindow {
        id: quick
        readonly property DesktopState owner: desktop
        screen: wallpaper.screen
        anchors { top: true; right: true; bottom: true; left: true }
        exclusionMode: ExclusionMode.Ignore
        WlrLayershell.namespace: "spaces-quick-settings"
        WlrLayershell.layer: WlrLayer.Overlay
        WlrLayershell.keyboardFocus: WlrKeyboardFocus.Exclusive
        visible: desktop.quickOpen && desktop.controlsAvailable && desktop.controls.presentable
        color: "transparent"
        MouseArea {
            anchors.fill: parent
            acceptedButtons: Qt.AllButtons
            onClicked: desktop.quickOpen = false
        }
        Loader {
            active: quick.visible
            anchors.top: parent.top; anchors.topMargin: 64
            anchors.right: parent.right; anchors.rightMargin: 16
            sourceComponent: QuickSettings { desktop: quick.owner }
        }
    }
    Variants {
        model: desktop.candidate ? [] : Quickshell.screens
        delegate: FullscreenRestore {
            family: desktop.fontFamily
        }
    }
    ManagerWindow { screen: wallpaper.screen; desktop: desktop }
}
