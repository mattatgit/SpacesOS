import QtQuick
import QtQuick.Window

// An ordinary xdg-toplevel from the first frame. Promotion only releases
// the temporary slot. The surface, decoder, scrubber and zoom stay alive.
Window {
    id: win
    required property var folder
    required property var sequence
    required property string collection
    readonly property var desktop: folder.desktop
    readonly property var posters: folder.posters
    property var preview: null
    property var openingRect: null
    property int token: 0
    property bool kept: false
    property bool done: false
    property bool waiting: false
    readonly property int imageIndex: sequence.findIndex(r => r.key === preview?.key)
    readonly property var content: viewer.item
    transientParent: null
    flags: Qt.Window
    title: preview?.name ?? qsTr("Quick Look")
    color: "white"
    width: Math.min(920, Screen.width * 0.78)
    height: Math.min(640, Screen.height * 0.76)
    minimumWidth: 540
    minimumHeight: 320
    function request(op, row) {
        if (done || !folder.viewersAllowed || !row || waiting) return;
        waiting = op !== "watch";
        token = ++folder.viewerSerial;
        folder.write(JSON.stringify({viewer:token, context:folder.context, op, ref:row}) + "\n");
    }
    function receive(data) {
        waiting = false;
        if (data.failed || data.preview?.problem) {
            folder.notice(data.preview?.problem ?? qsTr("File changed or access ended."));
            finish(true);
            return;
        }
        folder.viewerFavourites = data.favourites;
        folder.snapshot = Object.assign({},folder.snapshot,{favourites:data.favourites});
        if (data.preview) {
            preview = data.preview;
            if (!visible) { show(); requestActivate(); }
        }
        if (folder.showing && !folder.busy && !folder.awaiting)
            folder.request(folder.searching ? "validate" : "refresh");
    }
    function step(delta) {
        if (imageIndex >= 0) request("preview",sequence[imageIndex+delta]);
    }
    function starred(row) { return folder.starred(row); }
    function locateImage(key,result) {} // The origin is in a different window.
    function reveal(row) {
        finish(false);
        desktop.openManager("files");
        folder.reveal(row);
    }
    function keep() {
        if (!preview || kept || done) return;
        kept = true;
        desktop.managerMode = "";
        desktop.sidebarOpen = false;
        folder.temporary = null;
    }
    function finish(restore) {
        if (done) return;
        done = true;
        if (viewer.item?.stop) viewer.item.stop();
        viewer.active = false;
        hide();
        folder.viewers = folder.viewers.filter(w => w !== win);
        if (!folder.viewers.length) folder.viewerFavourites = [];
        if (folder.temporary === win) {
            folder.temporary = null;
            if (restore && folder.showing) folder.restoreSelection(collection);
        }
        destroy();
    }
    function closePreview() { finish(true); }
    onClosing: closePreview()
    component Key: Shortcut { enabled: win.active && !win.kept; autoRepeat: false }
    Key { sequence: "Escape"; onActivated: win.closePreview() }
    Key { sequence: "Space"; onActivated: win.closePreview() }
    Shortcut { sequence: "Ctrl+W"; enabled: win.active; onActivated: win.closePreview() }
    Key { sequence: "Left"; enabled: win.active && !!win.preview?.video; onActivated: win.step(-1) }
    Key { sequence: "Right"; enabled: win.active && !!win.preview?.video; onActivated: win.step(1) }
    Item {
        id: strip
        visible: !win.kept
        width: parent.width; height: visible ? 44 : 0
        Text {
            x: 16; anchors.verticalCenter: parent.verticalCenter
            text: qsTr("Quick Look"); color: "#565957"; font.family: win.desktop.fontFamily
            font.pixelSize: 14; font.weight: Font.Medium
        }
        ManagerButton {
            objectName: "keep-open"
            anchors.right: parent.right; anchors.rightMargin: 8; y: 6
            text: qsTr("Keep Open"); family: win.desktop.fontFamily; centred: true
            fill: "#ebefeb"; ink: "#171717"
            onClicked: win.keep()
        }
    }
    Loader {
        id: viewer
        anchors { left: parent.left; right: parent.right; top: strip.bottom; bottom: parent.bottom; margins: 8 }
        active: !!win.preview && !win.done
        sourceComponent: win.preview?.video ? movie : still
        Component { id: movie; VideoPreview { files: win } }
        Component { id: still; ImageQuickView { files: win; windowed: true } }
    }
}
