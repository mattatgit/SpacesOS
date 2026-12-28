import QtQuick
import QtQuick.Controls.Basic

Menu {
    id: spacesMenu
    property var material: null
    required property var entries
    // Change pages within the same Wayland grab. A second popup opened
    // from a dismissed popup can immediately receive popup_done.
    property string pageAction: ""
    signal pageRequested()
    signal chosen(string action)
    // Keep the visible edge at y=56 without an invisible popup surface
    // covering the bottom of neighbouring buttons.
    function present(mark: SpaceBarButton): void { popup(mark, 0, mark.height); }
    popupType: Popup.Window
    width: 104
    topInset: 8
    topPadding: 12; bottomPadding: 10
    leftPadding: 8; rightPadding: 8; spacing: 2
    contentItem: ListView {
        model: spacesMenu.contentModel
        implicitHeight: contentHeight
        currentIndex: spacesMenu.currentIndex
        spacing: spacesMenu.spacing
        interactive: false
    }
    background: Item {
        Rectangle { anchors.fill: parent; visible: !spacesMenu.material; radius: 8; color: "#cf3d3d3d" }
        Loader {
            anchors.fill: parent
            active: !!spacesMenu.material
            sourceComponent: DockSurface { material: spacesMenu.material }
        }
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
        readonly property bool page: entry[1] === spacesMenu.pageAction
        readonly property bool keepOpen: entry[4] ?? false
        function selectHere(): void {
            if (page) spacesMenu.pageRequested();
            else spacesMenu.chosen(entry[1]);
        }
        MouseArea {
            anchors.fill: parent
            enabled: option.page || option.keepOpen
            onClicked: option.selectHere()
        }
        Keys.onPressed: event => {
            if ((page || keepOpen) && [Qt.Key_Space, Qt.Key_Return, Qt.Key_Enter].includes(event.key)) {
                event.accepted = true;
                if (!event.isAutoRepeat) option.selectHere();
            }
        }
        onTriggered: spacesMenu.chosen(entry[1])
        background: Rectangle {
            radius: 4
            color: option.highlighted || option.down ? "#452af4" : "transparent"
        }
        contentItem: Text {
            text: option.text
            Text {
                visible: option.entry[3] === true
                anchors.right: parent.right
                anchors.rightMargin: 6
                anchors.verticalCenter: parent.verticalCenter
                color: parent.color
                font: parent.font
                text: "✓"
            }
            font: option.font
            color: option.highlighted || option.down ? "white" : spacesMenu.material?.ink ?? "white"
            opacity: option.enabled ? 1 : 0.53
            verticalAlignment: Text.AlignVCenter
            textFormat: Text.PlainText
        }
    }

    Option { entry: spacesMenu.entries[0] }
    MenuSeparator {
        visible: spacesMenu.entries.length > 1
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
