import QtQuick
import QtQuick.Controls.Basic

Menu {
    id: spacesMenu
    required property var entries
    signal chosen(string action)
    // On Wayland Qt anchors popup windows to the bottom of the mark (y=40).
    // Keep the 16 px clearance inside the popup so labwc cannot clamp it away.
    function present(mark: Item): void { popup(mark, 0, mark.height); }
    popupType: Popup.Window
    width: 104
    topInset: 16
    topPadding: 20; bottomPadding: 10
    leftPadding: 8; rightPadding: 8; spacing: 2
    font.pixelSize: 12
    font.weight: Font.Medium
    contentItem: ListView {
        model: spacesMenu.contentModel
        implicitHeight: contentHeight
        currentIndex: spacesMenu.currentIndex
        spacing: spacesMenu.spacing
        interactive: false
    }
    background: Rectangle {
        radius: 8
        color: "#cf3d3d3d"
    }

    component Option: MenuItem {
        id: option
        required property var entry
        text: entry[0]
        enabled: entry[2] ?? true
        font: spacesMenu.font
        height: 24
        leftPadding: 8
        Accessible.name: text
        onTriggered: spacesMenu.chosen(entry[1])
        background: Rectangle {
            radius: 4
            color: option.highlighted || option.down ? "#452af4" : "transparent"
        }
        contentItem: Text {
            text: option.text
            font: option.font
            color: option.enabled ? "white" : "#87ffffff"
            verticalAlignment: Text.AlignVCenter
            textFormat: Text.PlainText
        }
    }

    Option { entry: spacesMenu.entries[0] }
    MenuSeparator {
        padding: 0
        height: 0
        contentItem: Item {
            Row {
                anchors.centerIn: parent
                spacing: 1
                Repeater {
                    model: 36
                    Rectangle { width: 1; height: 0.5; color: "#6b6b6b" }
                }
            }
        }
        background: null
    }
    Instantiator {
        model: spacesMenu.entries.slice(1)
        delegate: Option {
            required property var modelData
            entry: modelData
        }
        onObjectAdded: (index, item) => spacesMenu.insertItem(index + 2, item)
        onObjectRemoved: (index, item) => spacesMenu.removeItem(item)
    }
}
