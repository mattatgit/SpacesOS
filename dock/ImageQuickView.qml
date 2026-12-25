import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Window

Rectangle {
    id: viewer
    required property LocalFolder files
    readonly property var row: files.preview
    readonly property string family: files.desktop.fontFamily
    readonly property real density: Screen.devicePixelRatio || 1
    readonly property bool rotated: photo.implicitWidth && (photo.implicitWidth > photo.implicitHeight) !== (row?.width > row?.height)
    readonly property real naturalWidth: Math.max(1, (rotated ? row?.height : row?.width) || 1) / density
    readonly property real naturalHeight: Math.max(1, (rotated ? row?.width : row?.height) || 1) / density
    readonly property real fit: Math.min(pan.width/naturalWidth, pan.height/naturalHeight)
    property real manual: 0
    readonly property real zoom: manual || fit
    readonly property real maxZoom: Math.max(4, fit*2)
    property bool info: false
    color: "white"
    function magnify(value: real): void {
        const u = (pan.contentX + pan.width/2) / Math.max(pan.width, pan.contentWidth);
        const v = (pan.contentY + pan.height/2) / Math.max(pan.height, pan.contentHeight);
        manual = value > 0 ? Math.min(maxZoom, Math.max(0.01, value)) : 0;
        pan.contentX = Math.max(0, Math.min(pan.contentWidth-pan.width, pan.contentWidth*u - pan.width/2));
        pan.contentY = Math.max(0, Math.min(pan.contentHeight-pan.height, pan.contentHeight*v - pan.height/2));
    }
    onRowChanged: { manual = 0; pan.contentX = pan.contentY = 0; }
    MouseArea { anchors.fill: parent; onWheel: e => e.accepted = true }
    component Key: Shortcut { enabled: viewer.visible && viewer.files.desktop.managerMode === "files" }
    Key { sequence: "Left"; onActivated: viewer.files.step(-1) }
    Key { sequence: "Right"; onActivated: viewer.files.step(1) }
    Key { sequence: "Ctrl+0"; onActivated: viewer.magnify(0) }
    Key { sequence: "Ctrl+1"; onActivated: viewer.magnify(1) }
    Key { sequence: "Ctrl++"; onActivated: viewer.magnify(viewer.zoom * 1.25) }
    Key { sequence: "Ctrl+-"; onActivated: viewer.magnify(viewer.zoom / 1.25) }
    Key { sequence: "Ctrl+I"; onActivated: viewer.info = !viewer.info }
    component Tool: ManagerButton {
        height: 32; width: 32; centred: true; family: viewer.family; fill: "white"
        opacity: enabled ? 1 : 0.4
        ToolTip.visible: hovered && !!Accessible.name
        ToolTip.text: Accessible.name
    }
    Rectangle {
        id: toolbar
        height: 48; width: parent.width; radius: 16; color: "#ededed"
        Row {
            id: controls
            x: 8; y: 8; spacing: 8
            Tool { text: "×"; pixels: 20; Accessible.name: qsTr("Close preview"); onClicked: viewer.files.closePreview() }
            Rectangle {
                width: Math.min(224, viewer.width * 0.23); height: 32; radius: 8; color: "white"
                Tool { vector: "minus"; Accessible.name: qsTr("Zoom out"); onClicked: viewer.magnify(viewer.zoom / 1.25) }
                Slider {
                    id: scale
                    x: 32; width: parent.width-64; height: 32; padding: 0
                    Accessible.name: qsTr("Zoom")
                    from: 0.01; to: viewer.maxZoom; value: viewer.zoom
                    onMoved: viewer.magnify(value)
                    background: Rectangle {
                        y: 12; width: scale.width; height: 8; radius: 4
                        color: "#fafafa"; border.color: "#ebebeb"
                        Rectangle { width: parent.width*scale.visualPosition; height: 8; radius: 4; color: "#9ea39e" }
                    }
                    handle: Rectangle {
                        x: scale.visualPosition * (scale.availableWidth-width); y: 4
                        width: 24; height: 24; radius: 12; color: "white"; border.color: "#ebebeb"
                        Rectangle { anchors.centerIn: parent; width: 12; height: 12; radius: 6; color: "#9ea39e" }
                    }
                }
                Tool { anchors.right: parent.right; vector: "plus"; Accessible.name: qsTr("Zoom in"); onClicked: viewer.magnify(viewer.zoom * 1.25) }
            }
            Tool {
                width: 60; text: Math.round(viewer.zoom*100) + "%"; pixels: 12
                Accessible.name: qsTr("Actual size"); onClicked: viewer.magnify(1)
            }
            Tool { text: qsTr("Fit"); width: 40; pixels: 12; Accessible.name: qsTr("Fit image"); onClicked: viewer.magnify(0) }
        }
        Column {
            anchors.centerIn: parent
            width: Math.max(0, parent.width-2*(controls.width+16))
            Text {
                width: parent.width; horizontalAlignment: Text.AlignHCenter; elide: Text.ElideMiddle
                text: viewer.row?.name ?? ""; textFormat: Text.PlainText
                color: "#171717"; font.family: viewer.family; font.weight: Font.DemiBold; font.pixelSize: 16
            }
            Text {
                width: parent.width; horizontalAlignment: Text.AlignHCenter; elide: Text.ElideRight
                text: viewer.row ? Qt.formatDateTime(new Date(viewer.row.modified*1000),"MMMM d, h:mm ap") : ""
                font.family: viewer.family; font.pixelSize: 11; color: "#757b76"
            }
        }
        Row {
            anchors.right: parent.right; anchors.rightMargin: 8; y: 8; spacing: 8
            Tool { text: "←"; Accessible.name: qsTr("Previous image"); enabled: viewer.files.imageIndex > 0; onClicked: viewer.files.step(-1) }
            Tool { text: "→"; Accessible.name: qsTr("Next image"); enabled: viewer.files.imageIndex >= 0 && viewer.files.imageIndex+1 < viewer.files.sequence.length; onClicked: viewer.files.step(1) }
            Tool { text: "ⓘ"; Accessible.name: qsTr("Image information"); onClicked: viewer.info = !viewer.info }
            Tool {
                vector: viewer.files.starred(viewer.row) ? "starred" : "star"
                Accessible.name: qsTr("Toggle favourite"); onClicked: viewer.files.request("star",viewer.row)
            }
            Tool {
                width: 64; visible: viewer.files.desktop.personal && viewer.row?.space === "home"
                text: qsTr("Open ↗"); pixels: 12; Accessible.name: qsTr("Open in default application")
                onClicked: viewer.files.open(viewer.row)
            }
        }
    }
    Flickable {
        id: pan
        anchors { top: toolbar.bottom; topMargin: 24; bottom: parent.bottom; left: parent.left; right: parent.right }
        clip: true; boundsBehavior: Flickable.StopAtBounds
        contentWidth: Math.max(width,viewer.naturalWidth * viewer.zoom)
        contentHeight: Math.max(height,viewer.naturalHeight * viewer.zoom)
        Image {
            id: photo
            anchors.centerIn: parent
            width: viewer.naturalWidth * viewer.zoom
            height: viewer.naturalHeight * viewer.zoom
            source: viewer.row?.image ?? ""
            sourceSize: Qt.size(Math.min(viewer.row?.width ?? 1,4096), Math.min(viewer.row?.height ?? 1,4096))
            asynchronous: true; cache: false; autoTransform: true; mipmap: true
            fillMode: Image.PreserveAspectFit
            TapHandler { onDoubleTapped: viewer.magnify(viewer.manual ? 0 : 1) }
        }
        ScrollBar.vertical: ScrollBar {}
        ScrollBar.horizontal: ScrollBar {}
    }
    Text {
        anchors.centerIn: parent; font.family: viewer.family; color: "#626662"
        visible: photo.status !== Image.Ready
        text: photo.status === Image.Error ? qsTr("Couldn’t display this image.") : qsTr("Loading image…")
    }
    Rectangle {
        visible: viewer.info
        anchors.right: parent.right; y: 56; width: 270; height: details.height + 32
        radius: 16; color: "#fafafa"; border.color: "#ebebeb"
        Column {
            id: details
            x: 16; y: 16; width: parent.width - 32; spacing: 9
            Text {
                width: parent.width; wrapMode: Text.WrapAnywhere; textFormat: Text.PlainText
                text: viewer.row ? [viewer.row.id, viewer.row.mime + " · " + viewer.row.detail,
                    viewer.row.width + " × " + viewer.row.height + " px",
                    Qt.formatDateTime(new Date(viewer.row.modified*1000),"d MMMM yyyy, h:mm ap")].join("\n") : ""
                color: "#171717"; font.family: viewer.family; font.pixelSize: 14
            }
            Tool { text: qsTr("Show in folder"); width: 136; onClicked: viewer.files.reveal(viewer.row) }
        }
    }
}
