//@ pragma AppId org.spacesos.Shell
import QtQuick
import Quickshell
import Quickshell.Wayland

ShellRoot {
    settings.watchFiles: false
    DesktopState { id: desktop; independent: true }
    WorkspaceBridge { desktop: desktop }
    ApplicationMenu { id: appMenu; manager: desktop.manager }

    PanelWindow {
        screen: wallpaper.screen
        anchors { top: true; right: true }
        margins { top: 64; right: 16 }
        implicitWidth: Math.min(392, wallpaper.width - 32)
        implicitHeight: activity.implicitHeight
        exclusionMode: ExclusionMode.Ignore
        visible: desktop.personal ? desktop.manager.activityOpen : desktop.development && desktop.sidebarOpen
        WlrLayershell.namespace: "spaces-development"
        WlrLayershell.keyboardFocus: WlrKeyboardFocus.OnDemand
        color: "transparent"
        DevelopmentPanel { id: activity; anchors.fill: parent; desktop: desktop; personal: desktop.personal }
    }
    PanelWindow {
        id: wallpaper
        anchors { left: true; right: true; top: true; bottom: true }
        exclusionMode: ExclusionMode.Ignore
        WlrLayershell.namespace: "spaces-wallpaper"
        WlrLayershell.layer: WlrLayer.Background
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
            onLaunchNotes: desktop.manager.launch(desktop.manager.current, "notes")
            onLaunchViewer: Quickshell.execDetached(["gtk3-icon-browser"])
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
        mask: Region {
            item: dock.currentDock
            Region { item: dock.activityTarget }
            Region { item: desktop.subDockOpen ? dock.returnTarget : null }
        }
        DockView { id: dock; anchors.fill: parent; availableHeight: wallpaper.height - 48; dockState: desktop; tooltipFont: desktop.fontFamily }
    }
    PanelWindow {
        screen: wallpaper.screen
        anchors { top: true; right: true }
        margins { top: 64; right: 16 }
        implicitWidth: Math.min(408, wallpaper.width - 32)
        implicitHeight: Math.min(612, Math.max(1, wallpaper.height - 80))
        exclusionMode: ExclusionMode.Ignore
        visible: (!desktop.development && (desktop.sidebarOpen || sidebar.showing))
        WlrLayershell.namespace: "spaces-sidebar"
        WlrLayershell.keyboardFocus: WlrKeyboardFocus.OnDemand
        color: "transparent"
        SpaceSidebar { id: sidebar; anchors.fill: parent; desktop: desktop }
    }
}
