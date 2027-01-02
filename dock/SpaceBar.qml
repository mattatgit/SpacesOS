import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Effects
import Quickshell

Rectangle {
    id: bar
    required property DesktopState desktop
    property var applicationMenu: null
    property WorldClocks world: null
    property int notificationCount: 0
    readonly property string appHeading: desktop.kwinLogin ? desktop.loginFocus.heading : applicationMenu?.identity ?? ""
    readonly property bool managing: spaceStatus.managing
    readonly property ScreenSaver saver: ScreenSaver { desktop: bar.desktop }
    readonly property bool showingMenu: systemMenu.visible && !systemMenu.inSettings
    readonly property bool showingSettings: settingsMenu.visible || (systemMenu.visible && systemMenu.inSettings)
    readonly property real editCentre: exports.count ? exports.itemAt(0).x + exports.itemAt(0).width / 2 + 16 : 0
    property bool fullscreen: false
    signal toggleFullscreen()
    signal moveWindow()
    signal focusDock()
    signal showOverview()
    signal exitSession()
    signal confirmSession(string command)
    signal launchNotes()
    signal launchViewer()

    implicitHeight: 48
    readonly property var surface: desktop.materials?.paint("bar") ?? null
    readonly property var menuSurface: desktop.materials?.paint("menu", true) ?? null
    readonly property color ink: surface?.ink ?? "white"
    color: surface ? "transparent" : "#40959595"
    Loader {
        anchors.fill: parent
        active: !!bar.surface
        sourceComponent: DockSurface { material: bar.surface }
    }
    readonly property bool lightBar: !!surface && desktop.library.appearance === "light"
    component Glyph: Image {
        anchors.centerIn: parent
        layer.enabled: bar.lightBar
        layer.effect: MultiEffect { brightness: -1 }
    }

    // Native Qt popups cancel the grab on the new button as they dismiss.
    // Remember the old anchor only through that press and the ensuing ungrab.
    property Item dismissedAnchor: null
    function rememberDismissal(anchor: Item): void {
        dismissedAnchor = anchor;
        clearDismissal.restart();
    }
    Timer { id: clearDismissal; interval: 32; onTriggered: bar.dismissedAnchor = null }

    MouseArea { anchors.fill: parent; enabled: !bar.desktop.independent; onPressed: bar.moveWindow() }
    MenuTypography {
        id: menuType
        tightFamily: bar.desktop.fontFamily
        interFamily: bar.desktop.arloFamily
    }
    component BarButton: SpaceBarButton {
        ink: bar.ink
        font: menuType.label
        height: bar.height
        dismissed: bar.dismissedAnchor
    }
    component BarMenu: Menu {
        required property SpaceBarButton ownerButton
        parent: ownerButton.popupAnchor
        // A native popup must have a positive size before the first
        // menu item has polished. Leave the normal host style untouched.
        Component {
            id: popupBacking
            DockSurface {
                implicitWidth: 200; implicitHeight: 36
                material: bar.menuSurface
                tint: "#fafafa"
            }
        }
        Component.onCompleted: {
            if (bar.desktop.kwin) {
                background = popupBacking.createObject(contentItem.parent);
                palette.text = Qt.binding(() => bar.menuSurface?.ink ?? "#171717");
                palette.windowText = Qt.binding(() => bar.menuSurface?.ink ?? "#171717");
                palette.buttonText = Qt.binding(() => bar.menuSurface?.ink ?? "#171717");
                palette.light = Qt.binding(() => bar.desktop.library.appearance === "dark" ? "#452af4" : "#e3defe");
                palette.midlight = Qt.binding(() => bar.desktop.library.appearance === "dark" ? "#3823c5" : "#d6d0f8");
            }
        }
        y: parent.height + 4
        popupType: Popup.Window
        font: menuType.label
        onClosed: bar.rememberDismissal(ownerButton)
    }
    Row {
        x: 16
        anchors.verticalCenter: parent.verticalCenter
        spacing: 8
        BarButton {
            id: mark
            width: 32
            Accessible.name: qsTr("Spaces system menu")
            contentItem: Item {
                Glyph { width: 18; height: 18; source: "assets/menu-spaces.svg" }
            }
            checked: systemMenu.opened || settingsMenu.opened || screenshots.opened
            property bool dismissing: false
            onDownChanged: if (down) dismissing = bar.desktop.kwin && (systemMenu.visible || dismissed === mark)
            onActivated: {
                if (dismissing) systemMenu.close();
                else systemMenu.present(mark);
            }

            readonly property var workspaceActions: bar.desktop.kwinLogin ? [
                [qsTr("Focus Dock"), "dock"], [qsTr("Trackpad…"), "trackpad"],
                [qsTr("Sound"), "audio"], [qsTr("Battery"), "battery"],
                [qsTr("Screensaver"), "saver", bar.saver.available],
                ...(bar.world && bar.desktop.personal ? [[bar.world.upNext.added
                    ? qsTr("Remove Up Next") : qsTr("Add Up Next"), "upNext",
                    bar.world.upNext.added || !!bar.world.footprint]] : []),
                [qsTr("Open Settings…"), "window", bar.saver.available]
            ] : [
                [qsTr("Show Overview"), "overview", bar.desktop.navigation.inside],
                [qsTr("Open Notes"), "notes", bar.desktop.personal || (bar.desktop.kwin && bar.desktop.navigation.inside)],
                [bar.desktop.kwin ? qsTr("Colour study") : qsTr("Open Icon Browser"), "icons", bar.desktop.personal]
            ]
            Connections {
                target: bar.desktop
                function onSettingsRequested(): void {
                    if (bar.desktop.kwinLogin) return;
                    if (settingsMenu.visible) settingsMenu.close();
                    else settingsMenu.present(mark);
                }
            }
            function dispatch(action: string): void {
                if (bar.desktop.kwinLogin && (action.startsWith("saver-") || action === "preview" || action === "read")) {
                    bar.saver.request(action);
                    return;
                }
                switch (action) {
                case "upNext": Qt.callLater(() => bar.world.toggleUpNext()); break;
                case "window": Qt.callLater(bar.desktop.settingsRequested); break;
                case "about": Qt.callLater(() => about.popup(mark, 0, mark.height)); break;
                case "settings": Qt.callLater(() => settingsMenu.present(mark)); break;
                case "screenshots": if (!bar.desktop.kwin) Qt.callLater(() => screenshots.present(mark)); break;
                case "overview": bar.showOverview(); break;
                case "dock": Qt.callLater(bar.focusDock); break;
                case "materials": bar.desktop.library.showEditor(); break;
                case "notes": bar.launchNotes(); break;
                case "icons": bar.launchViewer(); break;
                case "fullscreen": bar.toggleFullscreen(); break;
                case "logout": case "reboot": case "poweroff":
                    if (bar.desktop.kwinLogin) Qt.callLater(() => bar.confirmSession(action));
                    else if (bar.desktop.loginSession) Quickshell.execDetached(["spaces-control", action]);
                    break;
                case "exit": bar.exitSession(); break;
                case "trackpad":
                    if (bar.desktop.loginSession && bar.desktop.personal)
                        Quickshell.execDetached(["spaces-trackpad", "choose"]);
                    break;
                case "candidate":
                    if (bar.desktop.loginSession && bar.desktop.personal)
                        Quickshell.execDetached(["spaces-candidate"]);
                    break;
                default:
                    if (bar.desktop.loginSession) Quickshell.execDetached(["spaces-control", action]);
                }
            }

            AboutSpaces {
                id: about
                parent: mark
                desktop: bar.desktop
                typography: menuType
                onClosed: bar.rememberDismissal(mark)
            }
            SpacesMenu {
                material: bar.menuSurface
                id: systemMenu
                property bool inSettings: false
                property bool inSaver: false
                pageAction: !bar.desktop.kwinLogin || inSaver ? "" : inSettings ? "saver" : "settings"
                onPageRequested: {
                    if (inSettings) inSaver = true;
                    else inSettings = true;
                    currentIndex = inSaver ? 2 : 0;
                    itemAt(currentIndex).forceActiveFocus(Qt.TabFocusReason);
                }
                onClosed: { inSaver = false; inSettings = false; bar.rememberDismissal(mark); }
                font: menuType.row
                width: bar.desktop.kwin ? 222 : bar.desktop.loginSession ? 128 : 160
                entries: inSaver ? bar.saver.entries : inSettings ? mark.workspaceActions : bar.desktop.kwinLogin ? [
                    [qsTr("About Spaces"), "about"], [qsTr("Settings"), "settings"],
                    [qsTr("Lock Screen"), "lock"], [qsTr("Sleep"), "suspend"],
                    [qsTr("Log out"), "logout"], [qsTr("Restart"), "reboot"],
                    [qsTr("Shut down"), "poweroff"]
                ] : bar.desktop.loginSession ? [
                    [qsTr("About Spaces"), "about"],
                    [qsTr("Settings"), "settings"], [qsTr("Sleep"), "suspend"],
                    [qsTr("Restart"), "reboot"], [qsTr("Sign out"), "exit"],
                    [qsTr("Shut down"), "poweroff"]
                ] : bar.desktop.independent
                    ? [[qsTr("About Spaces"), "about"]].concat(mark.workspaceActions, (bar.desktop.kwin ? [[qsTr("Focus Dock"), "dock", bar.desktop.personal], [Quickshell.env("SPACES_STUDIO") === "1" ? qsTr("Show editor") : qsTr("Open Materials Studio"), "materials", bar.desktop.personal && !!bar.desktop.library.draft]] : [[qsTr("Screenshot…"), "screenshots"]]).concat([[bar.desktop.returnLabel, "exit"]]))
                    : [mark.workspaceActions[0],
                        [bar.fullscreen ? qsTr("Leave Fullscreen") : qsTr("Enter Fullscreen"), "fullscreen"],
                        [qsTr("Quit Spaces"), "exit"]]
                onChosen: action => mark.dispatch(action)
            }
            SpacesMenu {
                material: bar.menuSurface
                id: screenshots
                onClosed: bar.rememberDismissal(mark)
                font: menuType.row
                width: 252
                entries: [
                    [qsTr("Select area     ·     Print"), "area"],
                    [qsTr("Full screen     ·     Shift + Print"), "screen"],
                    [qsTr("Include pointer in 3s     ·     Ctrl + Print"), "pointer"],
                    [qsTr("Window or area     ·     Alt + Print"), "window"]
                ]
                onChosen: action => {
                    if (bar.desktop.kwin) return;
                    const args = ["spaces-screenshot", action];
                    if (action === "pointer") args.push("--delay");
                    Quickshell.execDetached(args);
                }
            }
            SpacesMenu {
                material: bar.menuSurface
                id: settingsMenu
                property bool inSaver: false
                pageAction: bar.desktop.kwinLogin && !inSaver ? "saver" : ""
                onPageRequested: {
                    inSaver = true;
                    currentIndex = 2;
                    itemAt(2).forceActiveFocus(Qt.TabFocusReason);
                }
                onClosed: { inSaver = false; bar.rememberDismissal(mark); }
                font: menuType.row
                width: 188
                entries: inSaver ? bar.saver.entries : bar.desktop.kwin ? mark.workspaceActions : !bar.desktop.loginSession
                    ? mark.workspaceActions.concat([[qsTr("Screenshot…"), "screenshots"]])
                    : mark.workspaceActions.concat([
                    [qsTr("Screenshot…"), "screenshots"],
                    [qsTr("Open Spaces Candidate"), "candidate", bar.desktop.personal],
                    [qsTr("Network & Wi-Fi"), "wifi", bar.desktop.personal], [qsTr("Sound"), "audio", bar.desktop.personal],
                    [qsTr("Displays"), "displays", bar.desktop.personal], [qsTr("Battery"), "battery", bar.desktop.personal],
                    [qsTr("Trackpad…"), "trackpad", bar.desktop.personal],
                    [qsTr("Lock Screen"), "lock"]
                ])
                onChosen: action => mark.dispatch(action)
            }
        }
        BarButton {
            visible: !bar.desktop.kwin
            text: bar.desktop.navigation.inside ? bar.desktop.navigation.activeSpace.title : qsTr("Spaces")
            font: menuType.heading
            checked: bar.desktop.spacesOpen
            onActivated: bar.desktop.spacesOpen = !bar.desktop.spacesOpen
        }
        BarButton {
            id: recentButton
            visible: !bar.appHeading && bar.width > 540
            text: qsTr("Recents")
            onActivated: recents.open()
            BarMenu {
                id: recents
                ownerButton: recentButton
                Instantiator {
                    model: bar.desktop.recentIds
                    MenuItem {
                        font: menuType.label
                        required property string modelData
                        text: bar.desktop.navigation.spaces.find(space => space.id === modelData).title
                        onTriggered: bar.desktop.navigation.select(modelData)
                    }
                    onObjectAdded: (index, item) => recents.insertItem(index, item)
                    onObjectRemoved: (index, item) => recents.removeItem(item)
                }
            }
        }
        BarButton {
            id: helpButton
            visible: !bar.appHeading && bar.width > 630
            text: qsTr("Help")
            onActivated: help.open()
            BarMenu {
                id: help
                ownerButton: helpButton
                Label {
                    font: menuType.label
                    padding: 12
                    text: bar.desktop.independent && !bar.desktop.loginSession && !bar.desktop.kwin
                        ? qsTr("Spaces menu → %1 closes this test desktop.\nDrag a dock divider to resize.").arg(bar.desktop.returnLabel)
                        : bar.desktop.kwinLogin ? qsTr("Home only. Use Settings → Focus Dock for keyboard navigation.\nUse Log out to return to the login screen.")
                        : bar.desktop.kwin ? qsTr("Use Focus Dock in the Spaces menu, then the arrow keys.\nEscape dismisses the current view.\nReturn to Spaces exits the candidate.")
                        : bar.desktop.independent ? qsTr("Drag a title bar or hold Super and drag anywhere in a window.\nDrag a window corner to resize.\nSuper + Shift + Esc ends the session.")
                        : qsTr("F11 toggles fullscreen.\nCtrl + Q quits Spaces.\nDrag a dock divider to resize.")
                }
            }
        }
        BarButton {
            id: appButton
            property var ownerWindow: null
            visible: !!text && bar.width > 600
            text: bar.appHeading
            // A login observation conveys no permission to act on a window.
            enabled: !bar.desktop.kwinLogin
            opacity: 1
            Accessible.role: bar.desktop.kwinLogin ? Accessible.StaticText : Accessible.Button
            width: Math.min(170, implicitWidth)
            font: menuType.appName
            contentItem: Text {
                text: appButton.text; color: bar.ink; font: appButton.font
                verticalAlignment: Text.AlignVCenter; textFormat: Text.PlainText; elide: Text.ElideRight
            }
            checked: appActions.opened
            onActivated: {
                ownerWindow = bar.desktop.kwin ? bar.desktop.compositor.snapshot.focused : bar.applicationMenu.focused;
                if (!ownerWindow) return;
                if (!bar.desktop.kwin) bar.applicationMenu.menuOwner = ownerWindow;
                appActions.present(appButton);
            }
            Connections {
                target: bar.applicationMenu
                function onFocusedChanged(): void {
                    if (!bar.desktop.kwin && appButton.ownerWindow !== bar.applicationMenu.focused) appActions.close();
                }
            }
            SpacesMenu {
                id: appActions
                material: bar.menuSurface
                Connections {
                    target: bar.desktop.kwin ? bar.desktop.compositor : null
                    function onSnapshotChanged(): void {
                        if (appButton.ownerWindow !== bar.desktop.compositor.snapshot.focused) appActions.close();
                    }
                }
                width: 190; font: menuType.label
                entries: bar.desktop.kwin ? [[qsTr("Close window"), "close"]] : [[qsTr("Quit %1").arg(appButton.text), "quit", bar.desktop.personal]]
                onClosed: {
                    bar.rememberDismissal(appButton);
                    bar.applicationMenu.menuOwner = null;
                }
                onChosen: {
                    if (!appButton.ownerWindow) return;
                    if (bar.desktop.kwin) {
                        if (appButton.ownerWindow === bar.desktop.compositor.snapshot.focused)
                            bar.desktop.compositor.dispatch({op:"closeFocused", id:appButton.ownerWindow});
                    } else if (appButton.ownerWindow === bar.applicationMenu?.focused)
                        bar.desktop.quitRequested(appButton.ownerWindow.appId);
                }
            }
        }
        Repeater {
            id: exports
            model: bar.applicationMenu ? bar.applicationMenu.menus : []
            BarButton {
                id: menuButton
                required property var modelData
                text: modelData.label
                onActivated: exportedMenu.open()
                BarMenu {
                    id: exportedMenu
                    ownerButton: menuButton
                    Instantiator {
                        model: menuButton.modelData.items
                        MenuItem {
                            font: menuType.label
                            required property var modelData
                            text: modelData.label
                            enabled: modelData.enabled
                            opacity: !bar.desktop.kwinLogin || enabled ? 1 : 0.45
                            onTriggered: bar.applicationMenu.invoke(modelData.action)
                        }
                        onObjectAdded: (index, item) => exportedMenu.insertItem(index, item)
                        onObjectRemoved: (index, item) => exportedMenu.removeItem(item)
                    }
                }
            }
        }
    }
    component StatusIcon: BarButton {
        visible: bar.desktop.independent && (bar.desktop.loginSession || bar.desktop.simulatedControls)
        width: 32
        enabled: bar.desktop.controlsAvailable
        onActivated: bar.desktop.toggleControls()
    }
    component SymbolicStatus: Image {
        required property string symbol
        anchors.centerIn: parent; width: 17; height: 17
        source: "file://" + Quickshell.env("SPACES_CURSOR_PATH") + "/Adwaita/symbolic/status/" + symbol + "-symbolic.svg"
        layer.enabled: true
        layer.effect: MultiEffect { brightness: bar.lightBar ? -1 : 1 }
    }
    Rectangle {
        readonly property string issue: bar.desktop.compositor.launchError ||
            (!bar.desktop.library.draft && bar.desktop.presented ? qsTr("Materials unavailable. Using solid surfaces.") : "")
        visible: bar.desktop.kwin && !!issue
        anchors.centerIn: parent
        width: Math.min(bar.width - 32, errorText.implicitWidth + 32)
        height: 36; radius: 10; color: "#382326"
        Text {
            id: errorText
            anchors.centerIn: parent
            width: parent.width - 24; elide: Text.ElideRight
            font.pixelSize: 14; color: "white"
            text: parent.issue
            font.family: bar.desktop.fontFamily
        }
    }
    SystemClock { id: clock; precision: SystemClock.Minutes }
    Row {
        anchors.right: parent.right; anchors.rightMargin: 7
        anchors.verticalCenter: parent.verticalCenter
        spacing: 8
        Text {
            visible: Quickshell.env("SPACES_STUDIO") === "1" && bar.width >= 940
            anchors.verticalCenter: parent.verticalCenter
            text: qsTr("Hide Studio  ·  Super+Shift+R")
            font: menuType.label; color: bar.surface?.ink ?? "white"
        }
        BarButton {
            visible: bar.desktop.candidate
            readonly property string seat: Quickshell.env("SPACES_CORE_SEAT")
            readonly property string studyExit: Quickshell.env("SPACES_SINGLE_STUDIO") === "1"
                ? qsTr("%1 · Exit study") : qsTr("%1 · Exit both desktops")
            text: seat && !bar.desktop.loginSession ? studyExit.arg(seat === "iris" ? "Iris" : "Leo")
                : Quickshell.env("SPACES_STUDIO") === "1" ? qsTr("Return to Spaces") : qsTr("Candidate · Return to Spaces")
            onClicked: bar.exitSession()
        }
        StatusIcon {
            readonly property int level: bar.desktop.volume
            id: sound
            contentItem: Item {
                SymbolicStatus {
                    symbol: "audio-volume-" + (bar.desktop.muted || sound.level <= 0 ? "muted"
                        : sound.level < 34 ? "low" : sound.level < 67 ? "medium" : "high")
                }
            }
            Accessible.name: level < 0 ? qsTr("Sound unavailable") : bar.desktop.muted ? qsTr("Muted") : qsTr("Volume %1%").arg(level)
            opacity: level < 0 ? 0.48 : 1
        }
        StatusIcon {
            id: battery
            readonly property real level: bar.desktop.charge
            Accessible.name: level < 0 ? qsTr("Battery unavailable")
                : (bar.desktop.charging ? qsTr("Charging, %1%") : qsTr("Battery %1%")).arg(Math.round(level))
            contentItem: Item {
                BatteryArtwork {
                    anchors.centerIn: parent
                    visible: battery.level >= 0
                    level: battery.level
                    full: bar.desktop.fullyCharged
                    charging: bar.desktop.charging
                    darkInk: bar.lightBar
                }
                SymbolicStatus { visible: battery.level < 0; symbol: "battery-missing" }
            }
        }
        BarButton {
            objectName: "quickSettings"
            width: 32
            visible: bar.desktop.independent && (bar.desktop.loginSession || bar.desktop.simulatedControls)
            enabled: bar.desktop.controlsAvailable
            opacity: enabled ? 1 : 0.4
            checked: bar.desktop.quickOpen
            Accessible.name: qsTr("Quick Settings")
            onActivated: bar.desktop.toggleControls()
            contentItem: Item {
                Glyph {
                    width: 24; height: 24; source: "assets/quick-settings.svg"
                }
            }
        }
        BarButton {
            id: clockButton
            objectName: "menuClock"
            enabled: !!bar.world?.tileKey && bar.desktop.loginFocus.safe
            hoverEnabled: enabled
            checked: clockMenu.visible
            leftPadding: 0; rightPadding: 0
            visible: bar.width >= (bar.desktop.candidate ? 840 : 540)
            width: 64
            text: Qt.formatTime(clock.date, bar.desktop.arlo.clockFormat === 24 ? "HH:mm" : "h:mm ap")
            Accessible.name: enabled ? qsTr("Clock, %1").arg(text) : text
            onEnabledChanged: if (!enabled) clockMenu.close()
            onActivated: if (dismissed !== clockButton && !clockMenu.visible) clockMenu.open()
            Item {
                id: clockAnchor
                anchors.centerIn: parent
                width: clockMenu.width; height: parent.height
            }
            ClockMenu {
                id: clockMenu
                parent: clockAnchor
                world: bar.world
                liveTime: clock.date
                material: bar.menuSurface
                font: menuType.row
                onClosed: bar.rememberDismissal(clockButton)
            }
        }
        SpaceStatus {
            id: spaceStatus
            objectName: "spaceStatus"
            ink: bar.ink; font: menuType.privacy; heading: menuType.heading
            dismissed: bar.dismissedAnchor
            height: bar.height
            space: bar.desktop.navigation.activeSpace
            confirmed: bar.desktop.navigation.inside && (!bar.desktop.independent || bar.desktop.workspaceConfirmed)
                && (!bar.desktop.kwinLogin || bar.desktop.loginFocus.safe)
            surface: bar.menuSurface
        }
        BarButton {
            width: 32
            objectName: "sidebarToggle"
            Accessible.name: bar.notificationCount ? qsTr("Toggle Sidebar · %1 notifications").arg(bar.notificationCount) : qsTr("Toggle Sidebar")
            checked: bar.desktop.sidebarOpen
            enabled: bar.desktop.navigation.inside
            contentItem: Item {
                Glyph { width: 16; height: 16; mirror: true; source: "assets/menu-sidebar.svg" }
                Rectangle {
                    visible: bar.notificationCount > 0
                    anchors.right: parent.right; anchors.rightMargin: -7
                    y: -1; width: Math.max(15, number.implicitWidth + 6); height: 15; radius: 8
                    color: "#5b42dd"
                    Text {
                        id: number
                        anchors.centerIn: parent
                        font.family: bar.desktop.fontFamily; font.pixelSize: 10; font.weight: Font.DemiBold
                        color: "white"; text: bar.notificationCount > 99 ? "99+" : bar.notificationCount
                    }
                }
            }
            onActivated: bar.desktop.sidebarOpen = !bar.desktop.sidebarOpen
        }
    }
    readonly property var studio: desktop.studio
    readonly property var problem: desktop.chatClient.error ? desktop.chatClient : studio
    Rectangle {
        visible: bar.desktop.personal && (!!bar.desktop.quitError || bar.desktop.launchError || studio.starting || studio.hidden || bar.problem.error.length > 0)
        anchors.centerIn: parent
        width: Math.min(parent.width - 16, message.implicitWidth + (actions.visible ? actions.width : 0) + 32)
        height: 38; radius: 9; color: "#28282f"
        MouseArea { anchors.fill: parent }
        Text {
            id: message
            anchors.left: parent.left; anchors.leftMargin: 12
            anchors.right: parent.right; anchors.rightMargin: actions.visible ? actions.width + 12 : 12
            anchors.verticalCenter: parent.verticalCenter
            text: bar.desktop.quitError || bar.problem.error || (bar.desktop.launchError ? qsTr("Couldn’t open the application. Try again.")
                : studio.stopping ? qsTr("Stopping Studio…")
                : studio.hidden ? qsTr("Studio hidden · Resume in Tools")
                : qsTr("Opening Studio…  ·  Super+Shift+R to return"))
            color: "white"; font: menuType.row; elide: Text.ElideRight
        }
        Row {
            id: actions
            anchors.right: parent.right; anchors.rightMargin: 4
            anchors.verticalCenter: parent.verticalCenter
            visible: !!bar.problem.error || (studio.hidden && !studio.stopping)
            BarButton { visible: studio.hidden; text: qsTr("Stop Studio…"); onActivated: studio.confirmStop() }
            BarButton { visible: !!bar.problem.error; text: qsTr("Retry"); onActivated: bar.problem.present() }
            BarButton { visible: !!bar.problem.error; text: qsTr("Dismiss"); onActivated: bar.problem.error = "" }
        }
    }
}
