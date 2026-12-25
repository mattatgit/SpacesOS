//@ pragma AppId org.spacesos.Shell
import QtQuick
import Quickshell
import Quickshell.Wayland
import Quickshell.Io

ShellRoot {
    settings.watchFiles: false
    DesktopState { id: desktop; independent: true }
    WorkspaceBridge { desktop: desktop }
    Loader {
        id: checks
        active: desktop.kwin && !!Quickshell.env("SPACES_CHECK")
        sourceComponent: CandidateChecks { stateRef: desktop; menu: appMenu; barRef: bar; viewRef: dock }
    }
    Loader {
        active: desktop.kwin && desktop.personal && desktop.library.editorOpen && !!desktop.library.draft
        sourceComponent: Materials { studio: desktop.library }
    }
    Loader {
        active: desktop.kwin && Quickshell.env("SPACES_STUDIO") === "1"
        sourceComponent: IpcHandler {
            target: "studio"
            function open(): string {
                if (!desktop.workspaceConfirmed || !desktop.library.draft) return "waiting";
                if (!desktop.personal) {
                    desktop.navigation.select("home");
                    return "waiting";
                }
                desktop.library.showEditor();
                return desktop.compositor.snapshot.windows.some(w => w.app === "Materials" && w.space === "home") ? "ready" : "waiting";
            }
        }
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
            sampleStrip: !desktop.kwin
            visible: navigation.inside; reducedMotion: desktop.reducedMotion
        }
        Rectangle {
            anchors.fill: parent
            visible: !!checks.item && checks.item.backdrop !== ""
            color: checks.item?.backdrop || "transparent"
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
        property Region barGlass: Region { item: bar; radius: bar.surface?.radius ?? 0 }
        BackgroundEffect.blurRegion: desktop.materials?.live ? barGlass : null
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
            radius: desktop.materials?.paint(desktop.arloOpen ? "arlo" : "dock")?.radius ?? 16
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
        BackgroundEffect.blurRegion: desktop.materials?.live ? glass : null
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
        id: shelf
        readonly property bool sample: desktop.kwin && desktop.personal && !!desktop.library.draft
        implicitWidth: sample ? Math.min(408,wallpaper.width - 32) : desktop.arloOpen
            ? Math.min(408, Math.max(300, (wallpaper.width - dock.currentDock.width) / 2 - 32))
            : Math.min(408, wallpaper.width - 32)
        implicitHeight: sample ? Math.min(1128, Math.max(1,wallpaper.height - 88 - desktop.profile))
            : Math.min(612, Math.max(1, wallpaper.height - 80))
        property Region panelGlass: Region {
            Region { item: samples.chat; radius: samples.chat.paint?.radius ?? 16 }
            Region { item: samples.files; radius: samples.files.paint?.radius ?? 16 }
        }
        BackgroundEffect.blurRegion: sample && desktop.library.live ? panelGlass : null
        mask: Region {
            Region { item: shelf.sample ? samples.chat : sidebar }
            Region { item: shelf.sample ? samples.files : null }
        }
        exclusionMode: ExclusionMode.Ignore
        visible: desktop.sidebarOpen || (!sample && sidebar.showing)
        WlrLayershell.namespace: "spaces-sidebar"
        WlrLayershell.keyboardFocus: WlrKeyboardFocus.OnDemand
        color: "transparent"
        SpaceSidebar { id: sidebar; visible: !shelf.sample; anchors.fill: parent; desktop: desktop }
        MaterialPanels { id: samples; visible: shelf.sample; anchors.fill: parent; studio: desktop.library }
    }
    PanelWindow {
        visible: desktop.kwin && desktop.personal && desktop.library.widget
        screen: wallpaper.screen
        anchors { top: true; right: true }
        margins { top: 68; right: 20 }
        exclusionMode: ExclusionMode.Ignore
        WlrLayershell.namespace: "spaces-widget-study"
        implicitWidth: 160; implicitHeight: 160; color: "transparent"
        property Region widgetGlass: Region { item: tile; radius: tile.material?.radius ?? 16 }
        BackgroundEffect.blurRegion: desktop.materials?.live ? widgetGlass : null
        mask: Region {}
        DockSurface {
            id: tile
            anchors.fill: parent
            material: desktop.materials?.paint("widget") ?? null
            Text {
                x: 16; y: 16; text: qsTr("Colour study")
                font.family: desktop.fontFamily; font.weight: Font.DemiBold; font.pixelSize: 15; color: "#171717"
            }
            Row {
                x: 16; y: 58; spacing: -12
                Repeater {
                    model: ["#6041db", "#ed9366", "#739e92"]
                    Rectangle { required property string modelData; width: 50; height: 50; radius: 25; color: modelData }
                }
            }
            Text { x: 16; y: 126; text: qsTr("Light sample"); font.family: desktop.fontFamily; font.pixelSize: 13; color: "#171717" }
        }
    }
}
