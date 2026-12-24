import QtQuick
import QtQuick.Controls.Basic
import Quickshell
import Quickshell.Io

Menu {
    id: panel
    required property DesktopState desktop
    required property MenuTypography typography
    property var info: ({})
    popupType: Popup.Window
    topInset: 8
    topPadding: 26
    width: 312
    leftPadding: 18; rightPadding: 18; bottomPadding: 16
    focus: true
    closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutside
    background: Rectangle { radius: 10; color: "#f52c2c2e"; border.color: "#24ffffff" }

    onAboutToShow: {
        info = {};
        query.running = true;
    }
    Process {
        id: query
        command: ["python3", "-B", Quickshell.shellPath("../session/everyday.py"), "about"]
        stdout: SplitParser {
            onRead: data => panel.info = JSON.parse(data)
        }
    }

    component Line: Text {
        width: panel.availableWidth
        wrapMode: Text.WordWrap
        textFormat: Text.PlainText
        color: "#e0e0e0"
        font: panel.typography.label
    }
    contentItem: Column {
        spacing: 10
        Line { text: qsTr("Spaces OS"); color: "white"; font: panel.typography.heading }
        Line {
            readonly property string kind: panel.desktop.loginSession ? qsTr("Running")
                : panel.desktop.candidate ? qsTr("Nested candidate") : qsTr("Nested preview")
            text: kind + " · " + (panel.info.revision || (query.running ? "…" : qsTr("Revision unavailable")))
        }
        Line {
            visible: !!panel.info.date
            text: qsTr("Source revision date · %1").arg(panel.info.date || "")
            font: panel.typography.row
        }
        Rectangle { width: panel.availableWidth; height: 1; color: "#33ffffff" }
        Line {
            text: {
                if (!panel.desktop.loginSession)
                    return qsTr("This test desktop is separate from your everyday login.");
                const next = panel.info.ready || "";
                switch (panel.info.state) {
                case "current": return qsTr("You’re running the latest installed build.");
                case "different": return qsTr("Ready for next login · %1\nSign out and back in to use it.").arg(next);
                case "rollback": return qsTr("Rollback ready · %1\nSign out and back in to use it.").arg(next);
                case "recovery": return qsTr("Selection unavailable. Recovery build · %1").arg(next);
                case "unknown": return qsTr("Ready for next login · %1").arg(next);
                default: return query.running ? qsTr("Checking installed build…") : qsTr("Next login selection unavailable.");
                }
            }
        }
        Button {
            id: done
            anchors.right: parent.right
            implicitWidth: 76; implicitHeight: 30
            background: Rectangle {
                radius: 6
                color: done.down ? "#3821ce" : done.hovered ? "#6652ff" : "#452af4"
                border.color: done.visualFocus ? "white" : "transparent"
            }
            contentItem: Text {
                text: done.text; color: "white"; font: done.font
                horizontalAlignment: Text.AlignHCenter
                verticalAlignment: Text.AlignVCenter
            }
            text: qsTr("Done")
            font: panel.typography.label
            onClicked: panel.close()
        }
    }
}
