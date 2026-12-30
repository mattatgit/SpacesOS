import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Window

Rectangle {
    id: viewer
    required property var files
    property bool windowed: false
    readonly property var row: files.preview
    readonly property string family: files.desktop.fontFamily
    readonly property real density: Screen.devicePixelRatio || 1
    readonly property bool rotated: photo.implicitWidth && (photo.implicitWidth > photo.implicitHeight) !== (row?.width > row?.height)
    readonly property real naturalWidth: Math.max(1, (rotated ? row?.height : row?.width) || 1) / density
    readonly property real naturalHeight: Math.max(1, (rotated ? row?.width : row?.height) || 1) / density
    readonly property real fit: Math.max(0.001, Math.min(pan.width/naturalWidth, pan.height/naturalHeight))
    property real manual: 0
    readonly property real zoom: manual || fit
    readonly property real maxZoom: Math.max(4, fit*2)
    property bool info: false
    // Ask only instantiated, visible thumbnails. Re-resolve on close because
    // Recent can change order while a preview is open.
    property real progress: 0
    property bool starting: true
    property var origin: null
    property bool closing: false
    function locate() {
        const result = { view: viewer, rect: null };
        if (row) files.locateImage(row.key, result);
        origin = result.rect;
    }
    function dismissImage() {
        if (closing) return;
        if (files.desktop.reducedMotion || photo.status !== Image.Ready) { files.closePreview(); return; }
        locate();
        closing = true;
        transition.restart();
    }
    function startWhenReady() {
        if (!starting || closing || !row || photo.status === Image.Loading || photo.status === Image.Null) return;
        starting = false;
        const box = files.openingRect;
        files.openingRect = null;
        if (files.desktop.reducedMotion || photo.status === Image.Error) { progress = 1; return; }
        if (box) {
            const p = viewer.mapFromItem(null, box.x, box.y);
            origin = Qt.rect(p.x, p.y, box.width, box.height);
        } else locate();
        transition.start();
    }
    Component.onCompleted: Qt.callLater(startWhenReady)
    NumberAnimation {
        id: transition
        target: viewer; property: "progress"
        to: viewer.closing ? 0 : 1
        duration: viewer.closing ? 175 : 225
        easing.type: Easing.InOutCubic
        onFinished: if (viewer.closing) viewer.files.closePreview()
    }
    color: Qt.rgba(1,1,1,progress)
    enabled: !closing
    function magnify(value: real): void {
        const u = (pan.contentX + pan.width/2) / Math.max(pan.width, pan.contentWidth);
        const v = (pan.contentY + pan.height/2) / Math.max(pan.height, pan.contentHeight);
        manual = value > 0 ? Math.min(maxZoom, Math.max(0.25, value)) : 0;
        pan.contentX = Math.max(0, Math.min(pan.contentWidth-pan.width, pan.contentWidth*u - pan.width/2));
        pan.contentY = Math.max(0, Math.min(pan.contentHeight-pan.height, pan.contentHeight*v - pan.height/2));
    }
    onRowChanged: { manual = 0; pan.contentX = pan.contentY = 0; }
    MouseArea { anchors.fill: parent; onWheel: e => e.accepted = true }
    component Key: Shortcut { enabled: viewer.visible && (viewer.windowed || viewer.files.desktop.managerMode === "files") }
    Key { sequence: "Left"; onActivated: viewer.files.step(-1) }
    Key { sequence: "Right"; onActivated: viewer.files.step(1) }
    Key { sequence: "Ctrl+0"; onActivated: viewer.magnify(0) }
    Key { sequence: "Ctrl+1"; onActivated: viewer.magnify(1) }
    Key { sequence: "Ctrl++"; onActivated: viewer.magnify(viewer.zoom * 1.25) }
    Key { sequence: "Ctrl+-"; onActivated: viewer.magnify(viewer.zoom / 1.25) }
    Key { sequence: "Ctrl+I"; onActivated: viewer.info = !viewer.info }
    component Tool: ManagerButton {
        height: 32; width: 32; centred: true; family: viewer.family; fill: "white"
        id: tool
        opacity: enabled ? 1 : 0.38
        artworkOpacity: 1
        ink: "#252a27"
        background: Rectangle {
            radius: 8
            color: tool.down ? "#cdd5ce" : tool.selected ? (tool.hovered ? "#d2dcd4" : "#dce5de")
                : tool.hovered && tool.enabled ? "#e2e7e3" : "white"
            border.color: tool.visualFocus ? "#395c46" : "transparent"
            Behavior on color { ColorAnimation { duration: viewer.files.desktop.reducedMotion ? 0 : 75 } }
        }
    }
    Rectangle {
        id: toolbar
        opacity: viewer.progress
        height: 48; width: parent.width; radius: 16; color: "#ededed"
        Row {
            id: controls
            x: 8; y: 8; spacing: 8
            Tool { text: "×"; pixels: 20; Accessible.name: qsTr("Close preview"); onClicked: viewer.dismissImage() }
            Rectangle {
                width: Math.min(224, viewer.width * 0.23); height: 32; radius: 8; color: "white"
                Tool { vector: "minus"; enabled: viewer.zoom > 0.25; Accessible.name: qsTr("Zoom out"); onClicked: viewer.magnify(viewer.zoom / 1.25) }
                Slider {
                    id: scale
                    x: 32; width: parent.width-64; height: 32; padding: 0
                    Accessible.name: qsTr("Zoom")
                    from: 0.25; to: viewer.maxZoom; value: viewer.zoom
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
                Tool { anchors.right: parent.right; vector: "plus"; enabled: viewer.zoom < viewer.maxZoom; Accessible.name: qsTr("Zoom in"); onClicked: viewer.magnify(viewer.zoom * 1.25) }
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
            Tool {
                vector: "info"; selected: viewer.info
                Accessible.name: qsTr("Image information")
                Accessible.checked: viewer.info
                onClicked: viewer.info = !viewer.info
            }
            Tool {
                vector: viewer.files.starred(viewer.row) ? "starred" : "star"
                Accessible.name: qsTr("Toggle favourite"); onClicked: viewer.files.request("star",viewer.row)
            }
            Tool {
                width: 64; visible: !viewer.files.desktop.kwin && viewer.files.desktop.personal && viewer.row?.space === "home"
                text: qsTr("Open ↗"); pixels: 12; Accessible.name: qsTr("Open in default application")
                onClicked: viewer.files.open(viewer.row)
            }
        }
    }
    Flickable {
        id: pan
        anchors { top: toolbar.bottom; bottom: parent.bottom; left: parent.left; right: parent.right; margins: 24 }
        clip: viewer.progress === 1; boundsBehavior: Flickable.StopAtBounds
        contentWidth: Math.max(width,viewer.naturalWidth * viewer.zoom)
        contentHeight: Math.max(height,viewer.naturalHeight * viewer.zoom)
        Image {
            id: photo
            readonly property real targetWidth: viewer.naturalWidth * viewer.zoom
            readonly property real targetHeight: viewer.naturalHeight * viewer.zoom
            readonly property real mix: viewer.origin ? 1 - viewer.progress : 0
            readonly property real fraction: mix ? Math.min(viewer.origin.width/targetWidth, viewer.origin.height/targetHeight) : 1
            width: targetWidth * (1 + mix*(fraction-1))
            height: targetHeight * (1 + mix*(fraction-1))
            x: (parent.width-targetWidth)/2 * (1-mix)
                + (mix ? mix*(viewer.origin.x + (viewer.origin.width-targetWidth*fraction)/2 + pan.contentX - pan.x) : 0)
            y: (parent.height-targetHeight)/2 * (1-mix)
                + (mix ? mix*(viewer.origin.y + (viewer.origin.height-targetHeight*fraction)/2 + pan.contentY - pan.y) : 0)
            opacity: viewer.starting ? 0 : viewer.origin ? 1 : viewer.progress
            retainWhileLoading: true
            onStatusChanged: Qt.callLater(viewer.startWhenReady)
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
        visible: photo.status === Image.Error
        text: qsTr("Couldn’t display this image.")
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
