import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Effects
import Quickshell

Rectangle {
    id: bar
    required property DesktopState desktop
    property var applicationMenu: null
    property bool fullscreen: false
    signal toggleFullscreen()
    signal moveWindow()
    signal showOverview()
    signal exitSession()
    signal launchNotes()
    signal launchViewer()

    implicitHeight: 48
    color: "#40959595"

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
        font: menuType.label
        height: bar.height
        dismissed: bar.dismissedAnchor
    }
    component BarMenu: Menu {
        required property SpaceBarButton ownerButton
        parent: ownerButton.popupAnchor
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
                Image { anchors.centerIn: parent; width: 18; height: 18; source: "assets/menu-spaces.svg" }
            }
            checked: systemMenu.opened || settingsMenu.opened || screenshots.opened
            onActivated: systemMenu.present(mark)

            readonly property var workspaceActions: [
                [qsTr("Show Overview"), "overview", bar.desktop.navigation.inside],
                [qsTr("Open Notes"), "notes", bar.desktop.personal],
                [qsTr("Open Icon Browser"), "icons", bar.desktop.personal]
            ]
            Connections {
                target: bar.desktop
                function onSettingsRequested(): void {
                    if (settingsMenu.visible) settingsMenu.close();
                    else settingsMenu.present(mark);
                }
            }
            function dispatch(action: string): void {
                switch (action) {
                case "about": Qt.callLater(() => about.popup(mark, 0, mark.height)); break;
                case "settings": Qt.callLater(() => settingsMenu.present(mark)); break;
                case "screenshots": Qt.callLater(() => screenshots.present(mark)); break;
                case "overview": bar.showOverview(); break;
                case "notes": bar.launchNotes(); break;
                case "icons": bar.launchViewer(); break;
                case "fullscreen": bar.toggleFullscreen(); break;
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
                id: systemMenu
                onClosed: bar.rememberDismissal(mark)
                font: menuType.row
                width: bar.desktop.loginSession ? 128 : 160
                entries: bar.desktop.loginSession ? [
                    [qsTr("About Spaces"), "about"],
                    [qsTr("Settings"), "settings"], [qsTr("Sleep"), "suspend"],
                    [qsTr("Restart"), "reboot"], [qsTr("Sign out"), "exit"],
                    [qsTr("Shut down"), "poweroff"]
                ] : bar.desktop.independent
                    ? [[qsTr("About Spaces"), "about"]].concat(mark.workspaceActions, [[qsTr("Screenshot…"), "screenshots"], [bar.desktop.returnLabel, "exit"]])
                    : [mark.workspaceActions[0],
                        [bar.fullscreen ? qsTr("Leave Fullscreen") : qsTr("Enter Fullscreen"), "fullscreen"],
                        [qsTr("Quit Spaces"), "exit"]]
                onChosen: action => mark.dispatch(action)
            }
            SpacesMenu {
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
                    const args = ["spaces-screenshot", action];
                    if (action === "pointer") args.push("--delay");
                    Quickshell.execDetached(args);
                }
            }
            SpacesMenu {
                id: settingsMenu
                onClosed: bar.rememberDismissal(mark)
                font: menuType.row
                width: 188
                entries: !bar.desktop.loginSession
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
            text: bar.desktop.navigation.inside ? bar.desktop.navigation.activeSpace.title : qsTr("Spaces")
            font: menuType.heading
            checked: bar.desktop.spacesOpen
            onActivated: bar.desktop.spacesOpen = !bar.desktop.spacesOpen
        }
        BarButton {
            id: recentButton
            visible: !bar.applicationMenu?.identity && bar.width > 540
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
            visible: !bar.applicationMenu?.identity && bar.width > 630
            text: qsTr("Help")
            onActivated: help.open()
            BarMenu {
                id: help
                ownerButton: helpButton
                Label {
                    font: menuType.label
                    padding: 12
                    text: bar.desktop.independent && !bar.desktop.loginSession
                        ? qsTr("Spaces menu → %1 closes this test desktop.\nDrag a dock divider to resize.").arg(bar.desktop.returnLabel)
                        : bar.desktop.independent ? qsTr("Drag a title bar or hold Super and drag anywhere in a window.\nDrag a window corner to resize.\nSuper + Shift + Esc ends the session.")
                        : qsTr("F11 toggles fullscreen.\nCtrl + Q quits Spaces.\nDrag a dock divider to resize.")
                }
            }
        }
        BarButton {
            id: appButton
            property var ownerWindow: null
            visible: !!text && bar.width > 600
            text: bar.applicationMenu?.identity ?? ""
            width: Math.min(170, implicitWidth)
            font: menuType.heading
            contentItem: Text {
                text: appButton.text; color: "white"; font: appButton.font
                verticalAlignment: Text.AlignVCenter; textFormat: Text.PlainText; elide: Text.ElideRight
            }
            checked: appActions.opened
            onActivated: {
                ownerWindow = bar.applicationMenu.focused;
                if (!ownerWindow) return;
                bar.applicationMenu.menuOwner = ownerWindow;
                appActions.present(appButton);
            }
            Connections {
                target: bar.applicationMenu
                function onFocusedChanged(): void {
                    if (appButton.ownerWindow !== bar.applicationMenu.focused) appActions.close();
                }
            }
            SpacesMenu {
                id: appActions
                width: 190; font: menuType.label
                entries: [[qsTr("Quit %1").arg(appButton.text), "quit", bar.desktop.personal]]
                onClosed: {
                    bar.rememberDismissal(appButton);
                    bar.applicationMenu.menuOwner = null;
                }
                onChosen: if (appButton.ownerWindow && appButton.ownerWindow === bar.applicationMenu?.focused)
                    bar.desktop.quitRequested(appButton.ownerWindow.appId)
            }
        }
        Repeater {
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
        layer.effect: MultiEffect { brightness: 1 }
    }
    SystemClock { id: clock; precision: SystemClock.Minutes }
    Row {
        anchors.right: parent.right; anchors.rightMargin: 7
        anchors.verticalCenter: parent.verticalCenter
        spacing: 8
        BarButton {
            visible: bar.desktop.candidate
            text: qsTr("Candidate · Return to Spaces")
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
                Image {
                    anchors.centerIn: parent
                    width: 24; height: 24; source: "assets/quick-settings.svg"
                }
            }
        }
        Text {
            anchors.verticalCenter: parent.verticalCenter
            visible: bar.width >= (bar.desktop.candidate ? 840 : 540)
            width: 64; horizontalAlignment: Text.AlignHCenter
            text: Qt.formatTime(clock.date, bar.desktop.arlo.clockFormat === 24 ? "HH:mm" : "h:mm ap")
            font: menuType.label; color: "white"
        }
        Item {
            width: 80; height: 32
            anchors.verticalCenter: parent.verticalCenter
            visible: bar.desktop.navigation.inside
            Rectangle {
                x: 8; anchors.verticalCenter: parent.verticalCenter
                width: 8; height: 8; radius: 4
                color: bar.desktop.personal ? "#17b239" : "#ffb020"
            }
            Text {
                x: 24; anchors.verticalCenter: parent.verticalCenter
                text: bar.desktop.independent && !bar.desktop.workspaceConfirmed ? "…" : bar.desktop.personal ? qsTr("Private") : qsTr("Shared")
                font: menuType.privacy; color: "white"
            }
        }
        BarButton {
            width: 32
            objectName: "sidebarToggle"
            Accessible.name: qsTr("Toggle Sidebar")
            checked: bar.desktop.sidebarOpen
            enabled: bar.desktop.navigation.inside
            contentItem: Item {
                Image { anchors.centerIn: parent; width: 16; height: 16; mirror: true; source: "assets/menu-sidebar.svg" }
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
