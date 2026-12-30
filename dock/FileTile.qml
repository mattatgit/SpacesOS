import QtQuick
import QtQuick.Controls.Basic

Item {
    id: tile
    required property var row
    required property LocalFolder files
    required property bool compact
    required property bool list
    property string collection: files.section
    property string poster: ""
    function loadPoster(): void {
        poster = visible && row?.video ? files.posters.request(row) : "";
    }
    Component.onCompleted: loadPoster()
    onRowChanged: if (files) loadPoster()
    onVisibleChanged: if (files) loadPoster()
    Connections {
        target: tile.files.posters
        function onReady(key, url) { if (key === tile.row?.poster) tile.poster = url; }
    }
    property bool keyboard: false
    property color shelfInk: "#171717"
    readonly property bool showStar: hover.hovered || keyboard || star.visualFocus || star.pressed
    HoverHandler { id: hover }
    readonly property bool favourite: files.starred(row)
    readonly property string family: files.desktop.fontFamily
    readonly property bool selected: files.selected === row.key
    readonly property string detail: {
        if (row.noteNumber) {
            const time = Qt.formatDateTime(new Date(row.modified * 1000), "HH:mm");
            return row.noteNumber + " · " + time + " · " + row.detail;
        }
        if (row.note) return row.detail;
        const when = row.used ?? row.contributed;
        if (!when) return row.detail;
        return (row.by ? row.by + " · " : "") + Qt.formatDateTime(new Date(when), "d MMM, h:mm ap");
    }
    Accessible.role: Accessible.Button
    Accessible.name: row.note ? row.name + ", " + detail : row.name
    function openTile() {
        const w = thumbnail.paintedWidth, h = thumbnail.paintedHeight;
        const p = thumbnail.mapToItem(null, (thumbnail.width-w)/2, (thumbnail.height-h)/2);
        files.choose(row, collection, !compact && w && h ? Qt.rect(p.x, p.y, w, h) : null);
    }
    Accessible.onPressAction: openTile()
    activeFocusOnTab: true
    Keys.onSpacePressed: event => { if (!event.isAutoRepeat) files.quickLook(row,collection); }
    Keys.onReturnPressed: openTile()
    Connections {
        target: tile.files
        function onRestoreSelection(collection: string): void {
            if (tile.files.section === "Overview" && !tile.compact && tile.selected && tile.collection === collection)
                Qt.callLater(() => { if (tile.visible) tile.forceActiveFocus(); });
        }
    }
    Rectangle {
        id: box
        width: parent.width
        height: tile.list ? parent.height : width
        radius: tile.compact ? 8 : 12
        color: tile.selected ? "#ebebeb" : hover.hovered ? "#efefef"
            : tile.list ? "transparent" : tile.compact ? "white" : "#f3f3f3"
        border.color: tile.keyboard || tile.activeFocus ? "#818981" : "transparent"
        Image {
            id: thumbnail
            anchors.verticalCenter: parent.verticalCenter
            x: tile.list ? 12 : (parent.width - width) / 2
            width: tile.list ? 38 : (tile.row.image || tile.poster) ? parent.width * 0.88 : parent.width * 0.49
            height: width
            source: tile.poster || tile.row.image || tile.files.artwork(tile.row)
            fillMode: Image.PreserveAspectFit
            sourceSize: Qt.size(360,360)
            asynchronous: true; cache: false; autoTransform: true; mipmap: true
        }
        Rectangle {
            anchors.centerIn: thumbnail
            visible: !!tile.row.video
            width: tile.list ? 18 : 30; height: width; radius: width/2
            color: "#80000000"; border.color: "#6cffffff"
            Text {
                anchors.centerIn: parent; anchors.horizontalCenterOffset: 1
                font.pixelSize: tile.list ? 10 : 15; text: "▶"; color: "white"
            }
        }
    }
    Connections {
        target: tile.files
        function onLocateImage(key, result) {
            if (tile.compact || !tile.visible || tile.row.key !== key || thumbnail.status !== Image.Ready
                    || result.rect || thumbnail.Window.window !== result.view.Window.window) return;
            const w = thumbnail.paintedWidth, h = thumbnail.paintedHeight;
            const centre = thumbnail.mapToItem(result.view, thumbnail.width/2, thumbnail.height/2);
            for (let item = tile.parent; item; item = item.parent) {
                if (!item.clip) continue;
                const p = result.view.mapToItem(item, centre.x, centre.y);
                if (p.x < 0 || p.y < 0 || p.x > item.width || p.y > item.height) return;
            }
            if (w && h) result.rect = Qt.rect(centre.x-w/2, centre.y-h/2, w, h);
        }
    }
    Column {
        x: tile.list ? 62 : 0
        y: tile.list ? (tile.height - height) / 2 : box.height + 7
        width: tile.list ? tile.width - 106 : tile.width
        spacing: 3
        Text {
            width: parent.width
            color: tile.list ? "#171717" : tile.shelfInk; text: tile.row.name; textFormat: Text.PlainText
            elide: Text.ElideMiddle; font.family: tile.family; font.pixelSize: tile.compact ? 12 : 14
            font.weight: tile.selected ? Font.DemiBold : Font.Medium
            horizontalAlignment: tile.list ? Text.AlignLeft : Text.AlignHCenter
        }
        Text {
            width: parent.width
            color: tile.compact && !tile.list ? Qt.alpha(tile.shelfInk,0.8) : "#727872"; text: tile.detail; textFormat: Text.PlainText
            elide: Text.ElideRight; font.family: tile.family; font.pixelSize: tile.compact ? 10 : 11
            horizontalAlignment: tile.list ? Text.AlignLeft : Text.AlignHCenter
        }
    }
    MouseArea {
        id: pointer
        anchors.fill: parent; hoverEnabled: true; preventStealing: true
        property point initial
        property bool moved
        onPressed: mouse => { moved = false; initial = Qt.point(mouse.x,mouse.y); }
        onPositionChanged: mouse => {
            if (pressed && !moved && Math.hypot(mouse.x-initial.x, mouse.y-initial.y) >= Qt.styleHints.startDragDistance) {
                moved = true;
                tile.files.offer(pointer,tile.row);
            }
        }
        onClicked: mouse => {
            if (moved) return;
            if (mouse.modifiers & Qt.ControlModifier) {
                tile.files.selected = tile.row.key;
                tile.forceActiveFocus();
            } else tile.openTile();
        }
        // The shared Qt tooltip may still be waiting to show when a
        // thumbnail opens. File names stay on the tile and Accessible.name.
    }
    ToolButton {
        id: star
        visible: !!tile.row.id
        opacity: tile.showStar ? 1 : 0
        focusPolicy: Qt.StrongFocus
        anchors.right: parent.right; anchors.rightMargin: 3
        y: tile.list ? (parent.height - height)/2 : 3
        width: 30; height: 30; padding: 7
        Accessible.name: tile.favourite ? qsTr("Remove from Favourites") : qsTr("Add to Favourites")
        background: Rectangle { radius: 8; color: star.hovered || star.visualFocus ? "#e7ebe8" : "#dfffffff" }
        contentItem: Image {
            source: tile.favourite ? "assets/manager/starred.svg" : "assets/manager/star.svg"
            opacity: tile.favourite || star.hovered ? 1 : 0.64
        }
        onClicked: tile.files.request("star",tile.row)
    }
}
