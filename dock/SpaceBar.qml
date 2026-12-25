import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Effects
import Quickshell

Rectangle {
    id: bar
    required property DesktopState desktop
    property var applicationMenu: null
    readonly property bool showingMenu: systemMenu.visible
    readonly property real editCentre: exports.count ? exports.itemAt(0).x + exports.itemAt(0).width / 2 + 16 : 0
    property bool fullscreen: false
    signal toggleFullscreen()
    signal moveWindow()
    signal showOverview()
    signal exitSession()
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
    component Glyph: Image {
        anchors.centerIn: parent
        layer.enabled: !!bar.surface && bar.desktop.library.appearance === "light"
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

            readonly property var workspaceActions: [
                [qsTr("Show Overview"), "overview", bar.desktop.navigation.inside],
                [qsTr("Open Notes"), "notes", bar.desktop.personal || (bar.desktop.kwin && bar.desktop.navigation.inside)],
                [bar.desktop.kwin ? qsTr("Colour study") : qsTr("Open Icon Browser"), "icons", bar.desktop.personal]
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
                case "materials": bar.desktop.library.showEditor(); break;
                case "notes": bar.launchNotes(); break;
                case "icons": bar.launchViewer(); break;
                case "fullscreen": bar.toggleFullscreen(); break;
                case "exit": bar.exitSession(); break;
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
                onClosed: bar.rememberDismissal(mark)
                font: menuType.row
                width: bar.desktop.kwin ? 222 : bar.desktop.loginSession ? 128 : 160
                entries: bar.desktop.loginSession ? [
                    [qsTr("About Spaces"), "about"],
                    [qsTr("Settings"), "settings"], [qsTr("Sleep"), "suspend"],
                    [qsTr("Restart"), "reboot"], [qsTr("Sign out"), "exit"],
                    [qsTr("Shut down"), "poweroff"]
                ] : bar.desktop.independent
                    ? [[qsTr("About Spaces"), "about"]].concat(mark.workspaceActions, (bar.desktop.kwin ? [[Quickshell.env("SPACES_STUDIO") === "1" ? qsTr("Show editor") : qsTr("Open Materials Studio"), "materials", bar.desktop.personal && !!bar.desktop.library.draft]] : [[qsTr("Screenshot…"), "screenshots"]]).concat([[bar.desktop.returnLabel, "exit"]]))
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
                    const args = ["spaces-screenshot", action];
                    if (action === "pointer") args.push("--delay");
                    Quickshell.execDetached(args);
                }
            }
            SpacesMenu {
                material: bar.menuSurface
                id: settingsMenu
                onClosed: bar.rememberDismissal(mark)
                font: menuType.row
                width: 188
                entries: !bar.desktop.loginSession
                    ? mark.workspaceActions.concat([[qsTr("Screenshot…"), "screenshots"]])
                    : mark.workspaceActions.concat([
                    [qsTr("Screenshot…"), "screenshots"],
                    [qsTr("Open Spaces Candidate"), "candidate", bar.desktop.personal],
                    [qsTr("Network & Wi-Fi"), "wifi"], [qsTr("Sound"), "audio"],
                    [qsTr("Displays"), "displays"], [qsTr("Battery"), "battery"],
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
        Text {
            visible: text.length && bar.width > 600
            anchors.verticalCenter: parent.verticalCenter
            text: bar.applicationMenu ? bar.applicationMenu.identity : ""
            width: Math.min(160, implicitWidth); elide: Text.ElideRight
            font: menuType.heading
            color: bar.ink; textFormat: Text.PlainText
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
                            onTriggered: bar.applicationMenu.invoke(modelData.action)
                        }
                        onObjectAdded: (index, item) => exportedMenu.insertItem(index, item)
                        onObjectRemoved: (index, item) => exportedMenu.removeItem(item)
                    }
                }
            }
        }
    }
    Rectangle {
        visible: bar.desktop.kwin && !!bar.desktop.compositor.launchError
        anchors.centerIn: parent
        width: Math.min(bar.width - 32, errorText.implicitWidth + 32)
        height: 36; radius: 10; color: "#382326"
        Text {
            id: errorText
            anchors.centerIn: parent
            width: parent.width - 24; elide: Text.ElideRight
            font.pixelSize: 14; color: "white"
            text: bar.desktop.kwin ? bar.desktop.compositor.launchError : ""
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
            text: Quickshell.env("SPACES_STUDIO") === "1" ? qsTr("Return to Spaces") : qsTr("Candidate · Return to Spaces")
            onClicked: bar.exitSession()
        }
        Text {
            anchors.verticalCenter: parent.verticalCenter
            visible: bar.width >= (bar.desktop.candidate ? 840 : 540)
            width: 64; horizontalAlignment: Text.AlignHCenter
            text: Qt.formatTime(clock.date, "h:mm ap")
            font: menuType.label; color: bar.ink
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
                font: menuType.privacy; color: bar.ink
            }
        }
        BarButton {
            width: 32
            objectName: "sidebarToggle"
            Accessible.name: qsTr("Toggle Sidebar")
            checked: bar.desktop.sidebarOpen
            enabled: bar.desktop.navigation.inside
            contentItem: Item {
                Glyph { width: 16; height: 16; mirror: true; source: "assets/menu-sidebar.svg" }
            }
            onActivated: bar.desktop.sidebarOpen = !bar.desktop.sidebarOpen
        }
    }
}
