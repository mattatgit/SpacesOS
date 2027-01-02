//@ pragma AppId org.spacesos.Shell
import QtQuick
import QtCore
import Quickshell
import Quickshell.Wayland
import Quickshell.Io

ShellRoot {
    settings.watchFiles: false
    DesktopState { id: desktop; independent: true }
    // Publish just the two appearance preferences to the private greeter.
    // Never give the locker the shell's activity database or an IPC dependency.
    Loader {
        active: desktop.kwinLogin && desktop.arlo.online
        sourceComponent: QtObject {
            readonly property Settings appearance: Settings {
                location: "file://" + Quickshell.env("SPACES_LOGIN_RUNTIME") + "/compositor/spaces-appearance.ini"
            }
            readonly property bool motion: desktop.reducedMotion
            readonly property int clock: desktop.arlo.clockFormat
            function publish(): void {
                appearance.setValue("reducedMotion", motion);
                appearance.setValue("clockFormat", clock);
                appearance.sync();
            }
            Component.onCompleted: publish()
            onMotionChanged: Qt.callLater(publish)
            onClockChanged: Qt.callLater(publish)
        }
    }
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
    LayerGuard { id: layers; desktop: desktop; wallpaper: wallpaper; bar: topBar; strip: strip }
    WidgetPlacement {
        id: clockPlacement
        board: world
        settings: desktop.preferences
        widgetId: "clock"
        spaceId: desktop.kwinLogin && desktop.personal ? desktop.navigation.activeSpace.id : ""
        area: Qt.rect(0, topBar.height, wallpaper.width,
                      wallpaper.height - topBar.height - desktop.profile - dock.edgeInset)
    }
    WidgetPlacement {
        id: nextPlacement
        settings: desktop.preferences
        widgetId: "upNext"
        board: world
        spaceId: clockPlacement.spaceId
        area: clockPlacement.area
        property int requestedRows: desktop.initialized && Number(settings.value("upNext/rows",1)) === 2 ? 2 : 1
        function resize(rows) {
            cancel();
            requestedRows = rows;
            settings.setValue("upNext/rows",rows);
            settings.sync();
        }
    }
    WorldClocks {
        id: world
        local: clockPlacement
        upNext: nextPlacement
        twentyFour: desktop.arlo.clockFormat === 24
    }
    // One blocking, read-only DPMS observer serves the whole grid.
    Process {
        id: clockPower
        property bool powered: false
        command: ["spaces-display-power"]
        running: layers.online && desktop.kwinLogin && desktop.personal && desktop.loginFocus.safe
            && Object.keys(world.layout).length > 0
        stdout: SplitParser { onRead: value => clockPower.powered = value === "on" }
        onExited: powered = false
    }
    HomeClock {
        id: homeClock
        powered: clockPower.powered
        desktop: desktop
        placement: clockPlacement
        online: layers.online && desktop.kwinLogin
        target: wallpaper.screen
    }
    Variants {
        id: cityClocks
        model: Object.keys(world.tiles)
        delegate: HomeClock {
            required property string modelData
            id: cityClock
            placement: WidgetPlacement {
                settings: null
                board: clockPlacement.board
                widgetId: cityClock.modelData
                spaceId: clockPlacement.spaceId
                area: clockPlacement.area
            }
            desktop: homeClock.desktop
            online: homeClock.online
            powered: clockPower.powered
            target: wallpaper.screen
        }
    }
    IpcHandler {
        target: "loginHealth"
        function repair(): string { return layers.remap(); }
        function surfaces(): string {
            return JSON.stringify({generation: layers.generation, mapped: layers.mapped,
                approved: !!layers.target, panels: [wallpaper,topBar,strip].map(p => [
                    p.screen === layers.target, p.backingWindowVisible, p.width, p.height])});
        }
        function status(): string {
            if (!desktop.kwinLogin || !layers.target) return "blocked";
            if (!layers.mapped) return "unmapped";
            if (!desktop.personal || !desktop.firstFrameReady
                || !desktop.catalogue.ready || !desktop.arlo.online || !bar.visible || !dock.visible
                || !wallpaper.width || !wallpaper.height) return "starting";
            return "ready";
        }
    }
    WorkspaceBridge { desktop: desktop }
    Loader {
        id: checks
        active: desktop.kwin && !desktop.kwinLogin && !!Quickshell.env("SPACES_CHECK")
        sourceComponent: CandidateChecks { stateRef: desktop; menu: appMenu; barRef: bar; viewRef: dock; prompt: confirmation }
    }
    Loader {
        active: desktop.kwin && desktop.personal && desktop.library.editorOpen && !!desktop.library.draft
        sourceComponent: Materials { studio: desktop.library }
    }
    Loader {
        active: desktop.kwin && !desktop.kwinLogin && Quickshell.env("SPACES_STUDIO") === "1"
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
    SessionPrompt {
        id: confirmation
        desktop: desktop
        online: layers.online
        screen: wallpaper.screen
    }
    IpcHandler {
        target: "sessionMenu"
        function request(action: string): void {
            if (desktop.kwinLogin) confirmation.request(action);
        }
    }
    ApplicationMenu {
        id: appMenu
        applications: desktop.catalogue.installed
        compositor: desktop.kwin ? desktop.compositor : null
        loginFocus: desktop.kwinLogin ? desktop.loginFocus : null
    }

    PanelWindow {
        id: wallpaper
        readonly property bool studio: desktop.kwin && !desktop.loginSession
            && Quickshell.env("SPACES_OPEN_STUDIO_VIEW") === "desktop"
        readonly property bool inStudio: studio && desktop.workspaceConfirmed
            && desktop.navigation.inside && desktop.navigation.activeSpace.id === "ithos"
        visible: layers.online
        Binding on screen { when: desktop.kwin; value: layers.target }
        anchors { left: true; right: true; top: true; bottom: true }
        exclusionMode: ExclusionMode.Ignore
        WlrLayershell.namespace: "spaces-wallpaper"
        WlrLayershell.layer: WlrLayer.Background
        WlrLayershell.keyboardFocus: desktop.kwinLogin || inStudio ? WlrKeyboardFocus.OnDemand : WlrKeyboardFocus.None
        // Pass only the bare wallpaper through to labwc's Desktop context.
        mask: Region { width: desktop.kwin ? wallpaper.width : 0; height: wallpaper.height }
        color: "#242725"
        SpaceScene {
            id: scene
            anchors.fill: parent; navigation: desktop.navigation
            sampleStrip: !desktop.kwin
            visible: navigation.inside; reducedMotion: desktop.reducedMotion
        }
        Rectangle {
            readonly property WidgetPlacement preview: world.active
            visible: !!preview?.onGrid && (preview.dragging || preview === world.draft)
            readonly property point slot: preview ? preview.at(preview.pending) : Qt.point(0,0)
            x: slot.x; y: slot.y
            width: preview?.tileWidth ?? 160; height: preview?.tileHeight ?? 160
            radius: homeClock.corner
            color: preview?.accepted ? "#20ffffff" : "#35ff6633"
            border.color: preview?.accepted ? "#ceffffff" : "#ff6a3a"
            Rectangle {
                readonly property var previous: world.layout[world.draft.widgetId]
                visible: parent.preview === world.draft && world.draft.accepted
                    && (!previous || previous.x !== world.draft.pending.x || previous.y !== world.draft.pending.y)
                anchors.centerIn: parent
                radius: height / 2
                width: previewName.width + 20; height: 26
                color: "#ad222222"
                Text {
                    id: previewName
                    anchors.centerIn: parent
                    font.family: desktop.fontFamily; font.pixelSize: 12; font.weight: Font.Medium
                    color: "white"; elide: Text.ElideRight
                    width: Math.min(implicitWidth,120)
                    text: world.draft.widgetId === "upNext" ? qsTr("Up Next") : world.catalogue[world.draft.widgetId]?.name ?? qsTr("Device")
                }
            }
            Rectangle {
                anchors.fill: parent; anchors.margins: -1
                radius: parent.radius + 1
                color: "transparent"
                border.color: "#38000000"
            }
        }
        Rectangle {
            anchors.fill: parent
            visible: !!checks.item && checks.item.backdrop !== ""
            color: checks.item?.backdrop || "transparent"
        }
        // A uniform strip makes even one missing dock frame measurable.
        Rectangle {
            visible: !!checks.item && Quickshell.env("SPACES_CHECK") === "--check-arlo-panel"
            anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
            height: 112
            color: "#dddddd"
        }
        MouseArea {
            id: wallpaperMouse
            anchors.fill: parent
            enabled: desktop.kwin
            // Tab is local to an already focused wallpaper. Never install a
            // global shortcut or take keyboard focus when the clock appears.
            focus: desktop.kwinLogin
            property bool movingClock: false
            onActiveFocusChanged: if (!activeFocus && movingClock) world.draft.cancel()
            Keys.onPressed: event => {
                if (event.key === Qt.Key_Tab && clockPower.powered) {
                    // Include tiles whose city was removed from the menu.
                    const ids = Object.keys(world.layout);
                    if (!ids.length) return;
                    const i = movingClock ? ids.indexOf(world.draft.widgetId) + 1 : 0;
                    const id = ids[i % ids.length];
                    if (id === "upNext") {
                        world.draft.cancel();
                        nextWidget.enter();
                    } else movingClock = world.start(id, true);
                    event.accepted = true;
                } else if (movingClock) world.draft.handleKey(event);
            }
            Connections {
                target: world.draft
                function onKeyboardChanged(): void {
                    if (!world.draft.keyboard) wallpaperMouse.movingClock = false;
                }
            }
            onClicked: {
                if (nextWidget.activeFocus) wallpaperMouse.forceActiveFocus();
                if (movingClock) world.draft.cancel();
                if (desktop.kwinLogin) desktop.loginFocus.background = true;
                else desktop.compositor.dispatch({op:"background"});
            }
        }
        UpNext {
            id: nextWidget
            wallpaper: scene
            desktop: desktop
            placement: nextPlacement
            visible: homeClock.online && desktop.personal && desktop.loginFocus.safe
                && clockPower.powered && nextPlacement.mapped
            onDismissed: wallpaperMouse.forceActiveFocus()
        }
        // Keep the study in the desktop layer. Applications, menus, the dock
        // and the sidebar keep their normal surfaces and input regions.
        Loader {
            id: workspace
            anchors.fill: parent
            active: wallpaper.studio
            source: active ? "file://" + Quickshell.shellPath("../session/kwin/openstudio/StudioDesktop.qml") : ""
            visible: wallpaper.inStudio
            focus: visible
            readonly property real topInset: topBar.height
            readonly property real dockHeight: desktop.profile
            readonly property real edgeInset: dock.edgeInset
            readonly property bool reduce: desktop.reducedMotion || Quickshell.env("SPACES_REDUCED_MOTION") === "1"
        }
    }
    PanelWindow {
        id: topBar
        screen: wallpaper.screen
        anchors { left: true; right: true; top: true }
        visible: layers.online && (!desktop.kwin || desktop.presented)
        implicitHeight: 48
        exclusiveZone: 48
        property Region barGlass: Region { item: bar; radius: bar.surface?.radius ?? 0 }
        BackgroundEffect.blurRegion: desktop.materials?.live ? barGlass : null
        WlrLayershell.namespace: "spaces-bar"
        WlrLayershell.keyboardFocus: WlrKeyboardFocus.None
        color: "transparent"
        SpaceBar {
            id: bar
            world: desktop.kwinLogin ? clockPlacement.board : null
            anchors.fill: parent
            // The bar receives the first click even while Arlo owns the
            // keyboard. Release that seat when the menu takes over.
            onShowingMenuChanged: if (showingMenu && desktop.arloOpen) desktop.arlo.opened = false
            onShowingSettingsChanged: if (showingSettings && desktop.arloOpen) desktop.arlo.opened = false
            desktop: desktop; applicationMenu: appMenu
            notificationCount: sidebar.outstanding
            onFocusDock: dock.focusMain()
            onShowOverview: desktop.showOverview()
            onConfirmSession: command => confirmation.request(command)
            onExitSession: desktop.loginSession ? Quickshell.execDetached(["spaces-control", "logout"]) : Qt.quit()
            onLaunchNotes: desktop.kwin ? desktop.compositor.launch("org.spacesos.Notes") : Quickshell.execDetached(["gjs", Quickshell.shellPath("../session/notes.js")])
            onLaunchViewer: desktop.kwin ? desktop.compositor.launch("colour") : Quickshell.execDetached(["gtk3-icon-browser"])
        }
    }
    // KWin sizes a four-edge surface on every output configure. An explicit
    // bottom-only height can remain at the previous scale after a resize.
    // Keep the work-area reservation independent, with no paint or input.
    PanelWindow {
        screen: wallpaper.screen
        visible: desktop.kwinLogin && strip.visible
        anchors { bottom: true; left: true; right: true }
        implicitHeight: 1
        exclusiveZone: dock.currentDock.height + dock.edgeInset
        WlrLayershell.namespace: "spaces-work-area"
        WlrLayershell.layer: WlrLayer.Bottom
        WlrLayershell.keyboardFocus: WlrKeyboardFocus.None
        mask: Region { width: 0; height: 0 }
        color: "transparent"
    }
    // Blur only the visible part of each painted row. A single rectangular
    // blur would fill the gaps and obscure the menu during scrollback.
    component ThreadGlass: Region {
        id: regionsRoot
        required property DockView view
        required property bool active
        readonly property Item thread: view.conversation
        property Instantiator slots: Instantiator {
            model: regionsRoot.active ? regionsRoot.thread.delegates.count : 0
            onObjectAdded: (index, region) => regionsRoot.regions.push(region)
            delegate: Region {
                required property int index
                readonly property Item row: regionsRoot.thread.delegates.itemAt(index)
                readonly property real start: Math.max(row?.dockY ?? 0,
                    -regionsRoot.thread.height + (regionsRoot.thread.fading ? regionsRoot.thread.fade * 0.5 : 0))
                radius: row?.dockState.materials?.paint("arlo")?.radius ?? 16
                x: Math.round(regionsRoot.view.currentDock.x)
                y: Math.round(regionsRoot.view.currentDock.y + start)
                width: height ? Math.round(row.width) : 0
                height: row?.visible && regionsRoot.view.currentDock.opacity > 0 && row.materialOpacity >= 0.75
                    ? Math.max(0, Math.round(Math.min(-regionsRoot.thread.gap, row.dockY + row.height) - start)) : 0
            }
        }
    }
    PanelWindow {
        id: strip
        screen: wallpaper.screen
        anchors { top: desktop.kwinLogin; bottom: true; left: true; right: true }
        visible: layers.online && (!desktop.kwin || desktop.presented)
        // Preserve the stable glass buffer while changing rows or dragging.
        // Only the active controls and bottom return band take pointer input.
        implicitHeight: desktop.kwin ? (layers.target?.height ?? 1)
            : desktop.toolsOpen || desktop.arloOpen || dock.stepping ? wallpaper.height : dock.implicitHeight
        exclusiveZone: desktop.kwinLogin ? 0 : dock.currentDock.height + dock.edgeInset
        exclusionMode: desktop.kwinLogin ? ExclusionMode.Ignore : ExclusionMode.Normal
        WlrLayershell.namespace: "spaces-dock"
        // The composer owns a temporary keyboard seat, including during
        // asynchronous replies. Release it on close and let labwc choose the
        // current topmost client. No stored window or global Escape binding.
        WlrLayershell.keyboardFocus: desktop.kwinLogin
            ? (desktop.spacesOpen ? WlrKeyboardFocus.Exclusive : WlrKeyboardFocus.None)
            : desktop.arloOpen || dock.stepping || (desktop.kwin && (desktop.spacesOpen || desktop.toolsNavigating || dock.editingTools))
            ? WlrKeyboardFocus.Exclusive : desktop.kwin ? WlrKeyboardFocus.None : WlrKeyboardFocus.OnDemand
        color: "transparent"
        MouseArea {
            id: dismissArlo
            anchors.fill: parent
            // Keyboard traversal must also leave the ends of the return strip free.
            anchors.bottomMargin: dock.returnHeight
            visible: (desktop.arloOpen && !desktop.kwinLogin) || dock.stepping
            acceptedButtons: Qt.AllButtons
            onClicked: { if (dock.stepping) dock.finishStep(); else desktop.arlo.opened = false; }
        }
        property Region glass: Region {
            Region { item: dock.glassTarget; radius: desktop.materials?.paint("dock")?.radius ?? 16 }
            ThreadGlass { view: dock; active: !desktop.kwinLogin }
        }
        BackgroundEffect.blurRegion: desktop.materials?.live ? glass : null
        mask: Region {
            item: dock.glassTarget
            Region { item: dismissArlo.visible ? dismissArlo : null }
            Region { item: dock.activityTarget }
            Region { item: dock.returnTarget.visible ? dock.returnTarget : null }
        }
        DockView {
            id: dock
            composerLayer: desktop.kwinLogin ? composerContent : null
            onSteppingChanged: if (desktop.kwin) desktop.compositor.traversing = stepping
            anchors.fill: parent
            availableHeight: wallpaper.height - 48
            dockState: desktop
            tooltipFont: desktop.fontFamily
            unobstructed: !desktop.kwin && ToplevelManager.toplevels.values.length === 0
        }
    }
    // KWin keeps an already focused layer active when its keyboard mode
    // becomes None. Unmap only the keyboard surface, never the dock glass.
    PanelWindow {
        id: toolKeys
        screen: wallpaper.screen
        visible: layers.online && desktop.kwinLogin && !desktop.spacesOpen && !desktop.arloOpen
            && (dock.stepping || (desktop.toolsOpen && (desktop.toolsNavigating || dock.editingTools)))
        implicitWidth: 1; implicitHeight: 1
        exclusionMode: ExclusionMode.Ignore
        WlrLayershell.namespace: "spaces-tools-keys"
        WlrLayershell.layer: WlrLayer.Overlay
        WlrLayershell.keyboardFocus: WlrKeyboardFocus.Exclusive
        mask: Region { width: 0; height: 0 }
        color: "transparent"
        Item {
            anchors.fill: parent
            focus: true
            Keys.onPressed: event => dock.toolsKey(event)
        }
    }
    PanelWindow {
        id: composerSurface
        screen: wallpaper.screen
        anchors { top: true; right: true; bottom: true; left: true }
        exclusionMode: ExclusionMode.Ignore
        WlrLayershell.namespace: "spaces-arlo"
        WlrLayershell.layer: WlrLayer.Overlay
        WlrLayershell.keyboardFocus: WlrKeyboardFocus.Exclusive
        visible: layers.online && desktop.kwinLogin && desktop.arloOpen
        color: "transparent"
        mask: Region { y: topBar.height; width: composerSurface.width; height: composerSurface.height - y }
        property ThreadGlass messages: ThreadGlass { view: dock; active: desktop.kwinLogin }
        BackgroundEffect.blurRegion: desktop.materials?.live && dock.conversation.visible ? messages : null
        Item {
            id: composerContent
            anchors.fill: parent
            MouseArea {
                anchors.fill: parent
                acceptedButtons: Qt.AllButtons
                onClicked: desktop.arlo.opened = false
            }
            Shortcut {
                sequence: "Escape"
                enabled: composerSurface.visible
                onActivated: desktop.arlo.opened = false
            }
        }
    }
    PanelWindow {
        screen: wallpaper.screen
        anchors { top: true; right: true }
        margins { top: 48; right: 0 }
        id: shelf
        readonly property bool sample: desktop.kwin && !desktop.kwinLogin && desktop.personal && desktop.library.editorOpen && desktop.library.role.startsWith("panel.")
        implicitWidth: 32 + (sample ? Math.min(408,wallpaper.width - 32) : desktop.arloOpen
            ? Math.min(408, Math.max(300, (wallpaper.width - dock.currentDock.width) / 2 - 32))
            : Math.min(408, wallpaper.width - 32))
        implicitHeight: 32 + Math.min(1128, Math.max(1, wallpaper.height - 80 - desktop.profile))
        // Include the shadow gutter in the window, never in its input region.
        // Follow the common ancestor translation explicitly on every frame.
        component PanelRegion: Region {
            required property Item target
            property bool input: false
            x: 16 + Math.round(shelf.sample ? 0 : sidebar.slide)
            y: 16 + Math.round(target?.y ?? 0)
            width: target && (!input || desktop.sidebarOpen) ? Math.round(target.width) : 0
            height: width ? Math.round(target.height) : 0
            radius: (shelf.sample ? target?.paint : sidebar.surface)?.radius ?? 16
        }
        property Region panelGlass: Region {
            PanelRegion { target: shelf.sample ? samples.chat : sidebar.chatTarget }
            PanelRegion { target: shelf.sample ? samples.files : sidebar.filesTarget }
        }
        BackgroundEffect.blurRegion: desktop.materials?.live ? panelGlass : null
        mask: Region {
            Region { x: 16; y: 16; width: shelf.sample ? 0 : sidebar.width; height: sidebar.alertHeight }
            PanelRegion { target: shelf.sample ? samples.chat : sidebar.chatTarget; input: true }
            PanelRegion { target: shelf.sample ? samples.files : sidebar.filesTarget; input: true }
        }
        exclusionMode: ExclusionMode.Ignore
        visible: layers.online && !desktop.files.temporary && (desktop.sidebarOpen || (!sample && sidebar.showing))
        WlrLayershell.namespace: "spaces-sidebar"
        WlrLayershell.keyboardFocus: desktop.sidebarOpen ? WlrKeyboardFocus.OnDemand : WlrKeyboardFocus.None
        color: "transparent"
        SpaceSidebar { id: sidebar; visible: !shelf.sample; anchors.fill: parent; anchors.margins: 16; desktop: desktop }
        MaterialPanels { id: samples; visible: shelf.sample; anchors.fill: parent; anchors.margins: 16; studio: desktop.library }
    }
    PanelWindow {
        visible: layers.online && desktop.kwin && desktop.personal && desktop.library.widget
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
    PanelWindow {
        id: quick
        readonly property DesktopState owner: desktop
        screen: wallpaper.screen
        anchors { top: true; right: true; bottom: true; left: true }
        exclusionMode: ExclusionMode.Ignore
        WlrLayershell.namespace: "spaces-quick-settings"
        WlrLayershell.layer: WlrLayer.Overlay
        WlrLayershell.keyboardFocus: sample ? WlrKeyboardFocus.None : WlrKeyboardFocus.Exclusive
        readonly property bool sample: desktop.kwin && desktop.personal && desktop.library.editorOpen && desktop.library.role === "quick" && !desktop.quickOpen
        property Region quickGlass: Region { item: quickCard; radius: quickCard.item?.radius ?? 8 }
        BackgroundEffect.blurRegion: desktop.materials?.live ? quickGlass : null
        visible: layers.online && (sample || (desktop.quickOpen && desktop.controlsAvailable))
        // A study must never intercept input destined for the editor.
        property Region previewMask: Region { width: 0; height: 0 }
        mask: sample ? previewMask : null
        color: "transparent"
        MouseArea {
            anchors.fill: parent
            acceptedButtons: Qt.AllButtons
            onClicked: desktop.quickOpen = false
        }
        Loader {
            id: quickCard
            active: quick.visible
            anchors.top: parent.top; anchors.topMargin: 64
            anchors.right: parent.right; anchors.rightMargin: 16
            sourceComponent: QuickSettings { desktop: quick.owner }
            onLoaded: {
                if (!desktop.requestedPage || !desktop.quickOpen) return;
                item.openFromArlo(desktop.requestedPage.page);
                desktop.finishPage(item.visible && desktop.quickOpen);
            }
            onStatusChanged: if (status === Loader.Error) desktop.finishPage(false)
        }
    }
    Variants {
        model: !layers.online || (desktop.candidate && !desktop.kwin) ? [] : Quickshell.screens
        delegate: FullscreenRestore {
            family: desktop.fontFamily
            bridge: desktop.kwin ? desktop.compositor : null
        }
    }
    // #77 owns the passive slot. Only this shell's OSD is excluded from
    // the next output frame. Ordinary alerts stay visible and interactive.
    PanelWindow {
        id: receipt
        readonly property string result: sidebar.receipt
        screen: wallpaper.screen
        visible: layers.online && !!result
        anchors { top: true; right: true }
        margins {
            top: 64 + (desktop.sidebarOpen ? 0 : sidebar.chatOffset)
            right: desktop.sidebarOpen ? shelf.width - 8 : 16
        }
        WlrLayershell.namespace: "on-screen-display"
        WlrLayershell.layer: WlrLayer.Overlay
        WlrLayershell.keyboardFocus: WlrKeyboardFocus.None
        mask: Region { width: 0; height: 0 }
        exclusionMode: ExclusionMode.Ignore
        color: "transparent"
        implicitWidth: Math.max(244, Math.ceil(statusLabel.implicitWidth) + 40)
        implicitHeight: 56
        NoticeSurface {
            id: statusSurface
            dark: desktop.library.appearance === "dark"
            urgent: receipt.result !== "" && receipt.result !== "saved"
            Accessible.role: Accessible.AlertMessage
            Accessible.name: statusLabel.text
            Text {
                id: statusLabel
                anchors.centerIn: parent
                font.family: desktop.fontFamily; font.pixelSize: 14; font.weight: Font.DemiBold
                color: statusSurface.ink
                text: receipt.result === "saved" ? qsTr("Screenshot saved to Pictures")
                    : receipt.result === "unlisted" ? qsTr("Screenshot saved. Recents unavailable.")
                    : receipt.result === "unavailable" ? qsTr("Screenshot no longer available")
                    : qsTr("Couldn’t save screenshot")
            }
        }
    }
    SettingsWindow {
        id: settingsWindow
        onDevices: section => {
            if (!desktop.controlsAvailable || !layers.online) return;
            desktop.quickOpen = true;
            quickCard.item?.navigate(section === "wifi" ? "wifi" : "bluetooth");
        }
        desktop: desktop
        saver: bar.saver
        online: layers.online
    }
    ManagerWindow { screen: wallpaper.screen; desktop: desktop; online: layers.online }
}
