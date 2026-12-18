import QtQuick
import QtQuick.Controls.Basic

Rectangle {
    id: panel
    required property DesktopState desktop
    required property bool personal
    readonly property var manager: desktop.manager
    readonly property var status: manager.status
    readonly property var task: personal ? manager.activity : null
    property bool confirming: false
    onVisibleChanged: confirming = false
    onPersonalChanged: confirming = false
    onStatusChanged: if (status.state !== "Running") confirming = false
    implicitHeight: body.implicitHeight + 40
    radius: 16
    color: "#f2fafafa"
    border.color: "#80ffffff"

    component Copy: Text {
        font.family: panel.desktop.fontFamily
        font.pixelSize: 14
        color: "#171717"
        textFormat: Text.PlainText
        wrapMode: Text.Wrap
        width: body.width
    }
    component Action: Button {
        id: action
        property bool primary: false
        font.family: panel.desktop.fontFamily
        font.pixelSize: 14
        font.weight: Font.Medium
        height: 34
        leftPadding: 12; rightPadding: 12
        enabled: !panel.status.busy
        opacity: enabled ? 1 : 0.5
        contentItem: Text {
            text: action.text; font: action.font; color: action.primary ? "white" : "#171717"
            verticalAlignment: Text.AlignVCenter
        }
        background: Rectangle {
            radius: 8
            border.color: action.visualFocus ? "#478ad9" : "transparent"
            color: action.primary ? (action.hovered ? "#323232" : "#171717")
                : (action.hovered ? "#d9d9d9" : "#ebebeb")
        }
    }
    Column {
        id: body
        x: 20; y: 20; width: parent.width - 40; spacing: 12
        Item {
            width: parent.width; height: 26
            Copy {
                anchors.verticalCenter: parent.verticalCenter
                text: panel.personal ? qsTr("Development check") : qsTr("SpacesOS Development")
                font.pixelSize: 18; font.weight: Font.DemiBold
            }
            Action {
                anchors.right: parent.right
                anchors.verticalCenter: parent.verticalCenter
                enabled: true; text: "×"; height: 26; font.pixelSize: 18
                Accessible.name: qsTr("Dismiss")
                onClicked: {
                    if (panel.personal) panel.manager.activityOpen = false;
                    else panel.desktop.sidebarOpen = false;
                }
            }
        }
        Copy {
            text: panel.personal ? qsTr("Run the Arlo tests on the source snapshot in SpacesOS Development.")
                : panel.status.state === "Opening Notes" ? qsTr("Opening Notes…")
                : panel.status.state === "Stopping" ? qsTr("Powering off…")
                : qsTr("Your Notes document stays open when you switch Spaces.")
            color: "#565b56"
        }
        Copy {
            visible: !!panel.task
            font.weight: Font.DemiBold
            text: !panel.task ? "" : panel.task.historical
                ? qsTr("Historical result  ·  %1").arg(panel.task.state)
                : qsTr("Arlo tests  ·  %1").arg(panel.task.state)
        }
        Copy {
            visible: !!panel.task?.historical
            text: qsTr("This check belongs to a different or unknown source snapshot. Run it again for this build.")
            color: "#565b56"
        }
        Copy {
            visible: text.length > 0
            text: (panel.task?.result?.output ?? "").split("\n")
                .filter(line => !/^[-.]+$/.test(line)).join("\n").trim()
            maximumLineCount: 7; elide: Text.ElideRight
            font.pixelSize: 14
            color: "#565b56"
        }
        Copy {
            visible: text.length > 0
            text: (panel.personal && panel.task ? panel.task.result?.error : panel.status.error) || ""
            color: "#9c302b"
        }
        Copy {
            visible: panel.confirming
            text: qsTr("Powering off closes Notes. Unsaved text will be lost.")
        }
        Flow {
            width: body.width; spacing: 8
            Action {
                visible: panel.personal
                primary: true; text: qsTr("Run check")
                onClicked: panel.manager.send("development", "check")
            }
            Action {
                visible: panel.personal
                enabled: true; text: qsTr("Enter Development")
                onClicked: panel.manager.select("development")
            }
            Action {
                visible: !panel.personal && !panel.confirming
                primary: true; text: panel.status.viewing ? qsTr("Return to Notes") : qsTr("Open Notes")
                onClicked: panel.manager.launch("development", "notes")
            }
            Action {
                visible: !panel.personal && panel.manager.recovery && panel.status.state === "Running"
                text: panel.confirming ? qsTr("Power off Development") : qsTr("Power off…")
                onClicked: {
                    if (panel.confirming) panel.manager.send("development", "stop");
                    panel.confirming = !panel.confirming;
                }
            }
            Action {
                visible: panel.confirming; text: qsTr("Cancel")
                onClicked: panel.confirming = false
            }
        }
    }
}
