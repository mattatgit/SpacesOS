import QtQuick
import QtQuick.Controls.Basic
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

    MouseArea { anchors.fill: parent; onPressed: bar.moveWindow() }
    component BarButton: Button {
        id: button
        height: 32
        leftPadding: 8; rightPadding: 8
        font.family: bar.desktop.fontFamily; font.pixelSize: 14; font.weight: Font.Medium
        hoverEnabled: true
        contentItem: Text {
            text: button.text; font: button.font; color: "white"
            verticalAlignment: Text.AlignVCenter; horizontalAlignment: Text.AlignHCenter
            textFormat: Text.PlainText
        }
        background: Rectangle {
            radius: 4
            color: button.hovered || button.down || button.checked ? "#33ffffff" : "transparent"
            border.width: button.visualFocus ? 1 : 0; border.color: "white"
        }
    }
    component BarMenu: Menu {
        y: parent.height + 4
        popupType: Popup.Window
        font.family: bar.desktop.fontFamily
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
            onClicked: systemMenu.present(mark)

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
                case "settings": Qt.callLater(() => settingsMenu.present(mark)); break;
                case "screenshots": Qt.callLater(() => screenshots.present(mark)); break;
                case "overview": bar.showOverview(); break;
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

            SpacesMenu {
                id: systemMenu
                font.family: bar.desktop.fontFamily
                width: bar.desktop.loginSession ? 104 : 160
                entries: bar.desktop.loginSession ? [
                    [qsTr("Settings"), "settings"], [qsTr("Sleep"), "suspend"],
                    [qsTr("Restart"), "reboot"], [qsTr("Sign out"), "exit"],
                    [qsTr("Shut down"), "poweroff"]
                ] : bar.desktop.independent
                    ? mark.workspaceActions.concat([[qsTr("Screenshot…"), "screenshots"], [bar.desktop.returnLabel, "exit"]])
                    : [mark.workspaceActions[0],
                        [bar.fullscreen ? qsTr("Leave Fullscreen") : qsTr("Enter Fullscreen"), "fullscreen"],
                        [qsTr("Quit Spaces"), "exit"]]
                onChosen: action => mark.dispatch(action)
            }
            SpacesMenu {
                id: screenshots
                font.family: bar.desktop.fontFamily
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
                font.family: bar.desktop.fontFamily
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
            font.weight: Font.DemiBold
            checked: bar.desktop.spacesOpen
            onClicked: bar.desktop.spacesOpen = !bar.desktop.spacesOpen
        }
        BarButton {
            visible: !bar.applicationMenu?.identity && bar.width > 540
            text: qsTr("Recents")
            onClicked: recents.open()
            BarMenu {
                id: recents
                Instantiator {
                    model: bar.desktop.recentIds
                    MenuItem {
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
            visible: !bar.applicationMenu?.identity && bar.width > 630
            text: qsTr("Help")
            onClicked: help.open()
            BarMenu {
                id: help
                Label {
                    padding: 12
                    text: bar.desktop.independent && !bar.desktop.loginSession
                        ? qsTr("Spaces menu → %1 closes this test desktop.\nDrag a dock divider to resize.").arg(bar.desktop.returnLabel)
                        : bar.desktop.independent ? qsTr("Drag the title bar to move a window.\nDrag a window corner to resize.\nSuper + Shift + Esc ends the session.")
                        : qsTr("F11 toggles fullscreen.\nCtrl + Q quits Spaces.\nDrag a dock divider to resize.")
                }
            }
        }
        Text {
            visible: text.length && bar.width > 600
            anchors.verticalCenter: parent.verticalCenter
            text: bar.applicationMenu ? bar.applicationMenu.identity : ""
            width: Math.min(160, implicitWidth); elide: Text.ElideRight
            font.family: bar.desktop.fontFamily; font.pixelSize: 14; font.weight: Font.DemiBold
            color: "white"; textFormat: Text.PlainText
        }
        Repeater {
            model: bar.applicationMenu ? bar.applicationMenu.menus : []
            BarButton {
                id: menuButton
                required property var modelData
                text: modelData.label
                onClicked: exportedMenu.open()
                BarMenu {
                    id: exportedMenu
                    Instantiator {
                        model: menuButton.modelData.items
                        MenuItem {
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
        Text {
            anchors.verticalCenter: parent.verticalCenter
            visible: bar.width >= (bar.desktop.candidate ? 840 : 540)
            width: 64; horizontalAlignment: Text.AlignHCenter
            text: Qt.formatTime(clock.date, "h:mm ap")
            font.family: bar.desktop.fontFamily; font.pixelSize: 14; color: "white"
        }
        Item {
            width: 80; height: 32
            visible: bar.desktop.navigation.inside
            Rectangle {
                x: 8; anchors.verticalCenter: parent.verticalCenter
                width: 8; height: 8; radius: 4
                color: bar.desktop.personal ? "#17b239" : "#ffb020"
            }
            Text {
                x: 24; anchors.verticalCenter: parent.verticalCenter
                text: bar.desktop.independent && !bar.desktop.workspaceConfirmed ? "…" : bar.desktop.personal ? qsTr("Private") : qsTr("Shared")
                font.family: bar.desktop.fontFamily; font.pixelSize: 14; color: "white"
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
            onClicked: bar.desktop.sidebarOpen = !bar.desktop.sidebarOpen
        }
    }
}
