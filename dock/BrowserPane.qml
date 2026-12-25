import QtQuick
import QtQuick.Controls.Basic
import "PersonalTools.js" as Tools

Item {
    id: pane
    required property DesktopState desktop
    required property bool apps
    required property var rows
    required property real factor
    required property string title
    required property bool busy
    required property bool failed
    property Item pinTarget: null
    property bool canGoUp: false
    property bool list: false
    property string category: ""
    property alias query: search.text
    readonly property var results: Tools.filter(rows, query, category)
    readonly property string family: desktop.fontFamily
    readonly property int tile: Math.round((apps ? 144 : 184) * factor)
    readonly property int columns: list ? 1 : Math.max(1, Math.floor((width + 24) / (tile + 24)))
    readonly property real pitch: columns === 1 ? width : (width - tile) / (columns - 1)
    signal chosen(var row)
    signal up()
    signal retry()

    function focusSearch(): void { search.forceActiveFocus(); }
    function restart(): void {
        grid.currentIndex = -1;
        grid.positionViewAtBeginning();
    }
    function reset(): void { query = ""; restart(); }
    function select(index: int): void {
        if (!results.length) return;
        grid.forceActiveFocus();
        grid.currentIndex = Math.max(0, Math.min(index, results.length - 1));
        grid.positionViewAtIndex(grid.currentIndex, GridView.Contain);
    }
    function open(index: int): void {
        if (pinTarget?.editing || !visible || !desktop.personal || !desktop.managerMode || failed || busy || !results[index]) return;
        grid.currentIndex = index;
        chosen(results[index]);
    }
    onQueryChanged: restart()
    onCategoryChanged: restart()
    onListChanged: Qt.callLater(() => {
        if (grid.currentIndex >= 0) grid.positionViewAtIndex(grid.currentIndex, GridView.Contain);
    })

    Rectangle {
        id: input
        height: 48; radius: 16; color: "#ededed"
        width: viewSwitch.x - 16
        Image { x: 20; anchors.verticalCenter: parent.verticalCenter; source: "assets/manager/search.png" }
        TextField {
            id: search
            objectName: pane.apps ? "app-search" : "file-search"
            x: 49; width: parent.width - x - 36; height: parent.height
            font.family: pane.family; font.pixelSize: 14; font.weight: Font.Medium
            font.variableAxes: ({ "wght": 500 })
            color: "#171717"; placeholderTextColor: "#6b6b6b"
            placeholderText: pane.apps ? qsTr("Search installed apps") : qsTr("Search this folder")
            verticalAlignment: TextInput.AlignVCenter; selectByMouse: true
            background: Item {}
            onAccepted: pane.open(grid.currentIndex < 0 ? 0 : grid.currentIndex)
            Keys.onDownPressed: pane.select(grid.currentIndex < 0 ? 0 : grid.currentIndex)
        Keys.onUpPressed: pane.select(grid.currentIndex < 0 ? grid.count - 1 : grid.currentIndex)
        }
        ManagerButton {
            visible: !!pane.query
            anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter
            width: 34; text: "×"; pixels: 18; family: pane.family; centred: true
            Accessible.name: qsTr("Clear search")
            onClicked: { pane.query = ""; pane.focusSearch(); }
        }
    }
    Rectangle {
        id: viewSwitch
        width: 88; height: 48; anchors.right: parent.right
        color: "#ebebeb"; radius: 16
        Image {
            anchors.fill: parent
            source: pane.list ? "assets/manager/list.png" : "assets/manager/grid.png"
        }
        Row {
            anchors.centerIn: parent
            Repeater {
                model: ["grid", "list"]
                ManagerButton {
                    required property string modelData
                    objectName: "view-" + modelData
                    family: pane.family; centred: true
                    width: 40; height: 40
                    Accessible.name: modelData === "list" ? qsTr("List view") : qsTr("Grid view")
                    selected: pane.list === (modelData === "list")
                    background: Rectangle {
                        color: parent.hovered ? "#0d000000" : "transparent"; radius: 8
                        border.color: parent.visualFocus ? "#686d69" : "transparent"
                    }
                    onClicked: pane.list = modelData === "list"
                }
            }
        }
    }
    Row {
        y: grid.y - 46; width: parent.width; spacing: 8
        ManagerButton {
            visible: pane.canGoUp; text: "↑"; pixels: 20; family: pane.family; width: 32; centred: true
            Accessible.name: qsTr("Parent folder")
            onClicked: pane.up()
        }
        Text {
            height: 32; verticalAlignment: Text.AlignVCenter
            width: parent.width - (pane.canGoUp ? 40 : 0) - (pane.apps ? 0 : 92)
            text: pane.title; textFormat: Text.PlainText; elide: Text.ElideLeft
            font.family: pane.family; font.pixelSize: 18; font.weight: Font.DemiBold; color: "#171717"
            font.variableAxes: ({ "wght": 600 })
        }
        ManagerButton {
            visible: !pane.apps; text: qsTr("Refresh"); width: 78; family: pane.family; centred: true
            fill: "#f3f3f3"; onClicked: pane.retry()
        }
    }
    GridView {
        id: grid
        objectName: pane.apps ? "installed-grid" : "folder-grid"
        y: Math.max(112, Math.round(144 * pane.factor))
        width: pane.list ? pane.width : pane.pitch * pane.columns + 0.5
        height: parent.height - y
        visible: !pane.busy && !pane.failed && count > 0
        clip: true; boundsBehavior: Flickable.StopAtBounds
        cellWidth: pane.pitch
        cellHeight: pane.list ? 64 : Math.round(270 * pane.factor)
        model: pane.results
        currentIndex: -1
        onCountChanged: if (!activeFocus) currentIndex = -1
        keyNavigationEnabled: true
        highlightMoveDuration: 0
        ScrollBar.vertical: ScrollBar { width: 7 }
        Keys.onReturnPressed: pane.open(currentIndex)
        Keys.onEnterPressed: pane.open(currentIndex)
        Keys.onSpacePressed: pane.open(currentIndex)
        Keys.onPressed: event => {
            if (event.key === Qt.Key_Home || event.key === Qt.Key_End) {
                pane.select(event.key === Qt.Key_Home ? 0 : grid.count - 1);
                event.accepted = true; return;
            }
            if (event.text && !event.modifiers && event.text.charCodeAt(0) >= 33) {
                pane.focusSearch();
                pane.query += event.text;
                event.accepted = true;
            }
        }
        delegate: Item {
            id: cell
            required property var modelData
            required property int index
            width: pane.list ? pane.width - 8 : pane.tile
            height: pane.list ? 60 : width + 54
            readonly property bool selected: grid.currentIndex === index
            Accessible.role: Accessible.Button
            Accessible.name: modelData.name
            Accessible.onPressAction: pane.open(index)
            Rectangle {
                id: box
                width: parent.width; height: pane.list ? parent.height : width
                radius: pane.list ? 12 : 16
                color: pointer.pressed ? "#e2e5e2" : pointer.containsMouse ? "#ebedeb"
                    : cell.selected ? "#e9ece9" : pane.list ? "transparent" : "#f3f3f3"
                border.color: cell.selected ? "#747b76" : "transparent"
                Image {
                    id: artwork
                    anchors.verticalCenter: parent.verticalCenter
                    x: pane.list ? 14 : (parent.width - width) / 2
                    width: pane.list ? 36 : Math.round(pane.factor * (pane.apps ? 58 : 84))
                    height: width
                    sourceSize: Qt.size(128, 128)
                    source: pane.apps ? pane.desktop.iconFor(cell.modelData)
                        : cell.modelData.icon
                    fillMode: Image.PreserveAspectFit; asynchronous: true; mipmap: true
                    scale: pointer.containsMouse ? 0.96 : 1
                    Behavior on scale { NumberAnimation { duration: 95 } }
                }
            }
            Text {
                id: caption
                x: pane.list ? 68 : 0; y: pane.list ? 0 : box.height + 14
                width: pane.list ? parent.width * 0.6 - x : parent.width
                height: pane.list ? parent.height : implicitHeight
                maximumLineCount: pane.apps && !pane.list ? 2 : 1
                wrapMode: maximumLineCount === 2 ? Text.Wrap : Text.NoWrap
                text: cell.modelData.name; textFormat: Text.PlainText; elide: Text.ElideRight
                font.family: pane.family; font.weight: Font.DemiBold; font.pixelSize: 14; color: "#171717"
                font.variableAxes: ({ "wght": 600 })
                horizontalAlignment: pane.list ? Text.AlignLeft : Text.AlignHCenter
                verticalAlignment: Text.AlignVCenter
            }
            Text {
                visible: pane.list || !pane.apps
                x: pane.list ? parent.width * 0.62 : 0
                y: pane.list ? 0 : caption.y + caption.height
                width: pane.list ? parent.width - x - 20 : parent.width; height: pane.list ? parent.height : 18
                text: pane.apps ? cell.modelData.categories.join(" · ") : cell.modelData.detail
                textFormat: Text.PlainText; elide: Text.ElideRight; color: "#626662"
                font.family: pane.family; font.pixelSize: pane.list ? 13 : 12
                horizontalAlignment: pane.list ? Text.AlignRight : Text.AlignHCenter
                verticalAlignment: Text.AlignVCenter
            }
            PinPointer {
                id: pointer
                targetDock: pane.pinTarget
                fromApps: true
                entry: pane.apps ? pane.desktop.toolIcon(cell.modelData) : null
                onClicked: if (!moved) pane.open(cell.index)
                ToolTip.visible: pane.visible && !pane.desktop.files.preview && !pressed && containsMouse && (caption.truncated || (!pane.apps && !cell.modelData.directory))
                ToolTip.delay: 650
                ToolTip.text: cell.modelData.name.replace(/&/g, "&amp;").replace(/</g, "&lt;") + (!pane.apps && !cell.modelData.directory ? qsTr(" · Show in Files") : "")
            }
        }
    }
    Column {
        anchors.centerIn: grid; spacing: 14
        visible: !grid.visible
        Text {
            anchors.horizontalCenter: parent.horizontalCenter
            text: pane.failed ? (pane.apps ? qsTr("Couldn’t read installed apps") : qsTr("Couldn’t open this folder"))
                : pane.busy ? qsTr("Loading…") : pane.query ? qsTr("No matches")
                : pane.apps ? qsTr("No installed apps") : qsTr("This folder is empty")
            font.family: pane.family; font.pixelSize: 18; color: "#626662"
        }
        ManagerButton {
            visible: pane.failed || !!pane.query
            anchors.horizontalCenter: parent.horizontalCenter
            family: pane.family; text: pane.failed ? qsTr("Try again") : qsTr("Clear search")
            fill: "#ebebeb"; centred: true
            onClicked: { if (pane.failed) pane.retry(); else pane.query = ""; }
        }
    }
}
