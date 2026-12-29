import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Effects
import Quickshell

FocusScope {
    id: board
    required property string seat
    required property bool reduced
    readonly property alias camera: cam
    readonly property alias link: room
    readonly property alias marker: marker
    readonly property string peerName: seat === "iris" ? "Leo" : "Iris"
    readonly property color ownColor: seat === "iris" ? "#6852de" : "#00796e"
    readonly property color peerColor: seat === "iris" ? "#00796e" : "#6852de"
    readonly property real soften: Math.max(0, Math.min(1,(1-cam.zoom)/.9))
    readonly property var visibleArea: ({x:-cam.left/cam.zoom, y:-cam.top/cam.zoom,
        right:(width-cam.left)/cam.zoom, bottom:(height-cam.top)/cam.zoom})
    property int previewTone: -1
    property string dragId: ""
    property string dropping: ""
    property var dragPose: ({x:0,y:0})
    property var grab
    property bool cancelled: false
    property bool panning: false
    property bool spaceHeld: false
    property point panFrom
    property var oldView
    property string message: ""
    property bool picking: false
    readonly property var pointer: {
        if (!hover.hovered || !Window.active || !room.ready) return null;
        const p = cam.logical(hover.point.position.x,hover.point.position.y);
        return p.x >= 0 && p.y >= 0 && p.x<=cam.worldWidth && p.y<=cam.worldHeight ? p : null;
    }
    clip: true
    focus: true
    Camera {
        id: cam; vw: board.width; vh: board.height
        startScale: board.seat === "iris" ? 1 : .39
        reduced: board.reduced
        onNavigating: { mapLife.restart(); board.previewTone = -1; }
    }
    RoomLink {
        id: room; seat: board.seat; camera: cam; pointer: board.pointer
        onNotice: text => board.say(text)
        onReleased: key => {
            if (key === board.dropping) board.dropping = "";
            if (key === board.dragId) board.dropLocal();
        }
        onDisconnected: {
            board.dropLocal();
            board.dropping = "";
            board.previewTone = -1;
            board.spaceHeld = false;
            board.panning = false;
        }
    }
    function say(text) { message = text; toastLife.restart(); }
    function focusCanvas() { focusSink.forceActiveFocus(); }
    function interact() {
        focusCanvas();
        cam.stop();
        cancelled = false;
    }
    function beginPan(p) {
        interact();
        panning = false; panFrom = p; oldView = cam.current();
    }
    function pan(p) {
        if (!oldView) return;
        if (!panning) {
            if (Math.hypot(p.x-panFrom.x,p.y-panFrom.y) < 3) return;
            cam.manual(true);
            panning = true;
        }
        cam.place(oldView.x+(panFrom.x-p.x)/cam.zoom,oldView.y+(panFrom.y-p.y)/cam.zoom,cam.zoom);
        mapLife.restart();
    }
    function begin(key, p, pickup=false) {
        const item = room.objects[key];
        const point = cam.logical(p.x,p.y);
        dragPose = {x:item.x, y:item.y};
        dragId = key;
        room.held = key;
        picking = pickup;
        grab = {x:point.x-item.x, y:point.y-item.y};
        room.send("begin",{id:key});
    }
    function drag(p) {
        if (!dragId) return;
        const item = room.objects[dragId], point = cam.logical(p.x,p.y);
        dragPose = {x:cam.clamp(point.x-grab.x,cam.worldWidth-item.w),
                    y:cam.clamp(point.y-grab.y,cam.worldHeight-item.h)};
        if (!moves.running) moves.start();
    }
    function dropLocal() {
        moves.stop();
        dragId = room.held = "";
        cancelled = true;
        picking = false;
    }
    function finish(commit) {
        if (!dragId) return;
        if (commit) dropping = dragId;
        room.send(commit ? "commit" : "cancel", {id:dragId,x:dragPose.x,y:dragPose.y});
        dropLocal();
    }
    function jumpObject(key) {
        const o = room.holds[key] ?? room.objects[key], item = room.objects[key];
        cam.focusAt(o.x+item.w/2,o.y+item.h/2);
    }
    function jump(p) {
        const obj = content.childAt((p.x-cam.left)/cam.zoom,(p.y-cam.top)/cam.zoom);
        if (obj?.key) jumpObject(obj.key);
        else {
            const spot = cam.logical(p.x,p.y);
            cam.focusAt(spot.x,spot.y);
        }
    }
    function visit() {
        const p = room.peer?.pointer ?? room.peer;
        if (p) cam.focusAt(p.x,p.y);
    }
    function follow() {
        focusSink.forceActiveFocus();
        if (cam.following) { cam.stop(); return; }
        if (!room.peer) return;
        cam.stop(); cam.remember();
        cam.following = true;
        cam.track(room.peer);
    }
    function context(p,key="") {
        interact();
        popup.point = p; popup.key = key;
        popup.popup(p.x,p.y);
    }
    Timer {
        id: moves; interval: 16
        onTriggered: if (board.dragId) room.send("move",{id:board.dragId,x:board.dragPose.x,y:board.dragPose.y})
    }
    Item { id: focusSink; focus: true }
    Keys.onPressed: event => {
        if (Window.activeFocusItem?.objectName === "sleeve-title") return;
        if (event.key === Qt.Key_Escape) {
            finish(false); panning = false; oldView = null; cam.stop(); focusSink.forceActiveFocus();
        } else if (event.key === Qt.Key_Z) {
            jump(hover.hovered ? hover.point.position : Qt.point(width/2,height/2));
        } else if (event.key === Qt.Key_A) cam.go({all:true});
        else if (event.key === Qt.Key_S || event.key === Qt.Key_Home) cam.start();
        else if (event.key === Qt.Key_Backspace) cam.back();
        else if (event.key === Qt.Key_Space) spaceHeld = true;
        else if (event.key === Qt.Key_Plus || event.key === Qt.Key_Equal) cam.zoomAt(width/2,height/2,1.25);
        else if (event.key === Qt.Key_Minus) cam.zoomAt(width/2,height/2,.8);
        else return;
        event.accepted = true;
    }
    Keys.onReleased: e => { if (e.key === Qt.Key_Space) spaceHeld = false; }
    onActiveFocusChanged: if (!activeFocus) spaceHeld = false

    Image {
        id: wallpaper
        anchors.fill: parent; source: "file://" + Quickshell.shellPath("../../../dock/assets/ithos-wallpaper.jpg")
        fillMode: Image.PreserveAspectCrop; mipmap:true
        layer.enabled: board.soften > 0
        layer.effect: MultiEffect {
            blurEnabled: true; blurMax:48; blur: board.soften; autoPaddingEnabled:false
        }
    }
    Rectangle { anchors.fill: parent; color:"#15211f"; opacity: .12+board.soften*.23 }
    Canvas {
        id: dots
        anchors.fill: parent
        opacity: board.soften*.78
        visible: opacity > 0
        readonly property real gap: 96*cam.zoom*Math.pow(2,Math.ceil(Math.log2(19/(96*cam.zoom))))
        readonly property real dx: cam.left % gap
        readonly property real dy: cam.top % gap
        onDxChanged: requestPaint()
        onDyChanged: requestPaint()
        onGapChanged: requestPaint()
        onVisibleChanged: requestPaint()
        onPaint: {
            const c=getContext("2d"); c.reset(); c.fillStyle="#deeeee";
            c.beginPath();
            for(let x=dx;x<width;x+=gap)
                for(let y=dy;y<height;y+=gap) {
                    if (x<cam.left || y<cam.top || x>cam.left+cam.worldWidth*cam.zoom || y>cam.top+cam.worldHeight*cam.zoom) continue;
                    c.moveTo(x+1,y); c.arc(x,y,1,0,Math.PI*2);
                }
            c.fill();
        }
    }
    Rectangle {
        x:cam.left; y:cam.top; width:cam.worldWidth*cam.zoom; height:cam.worldHeight*cam.zoom
        color:"transparent"; border.color:"#63ffffff"; border.width:1
    }
    MouseArea {
        anchors.fill: parent; acceptedButtons: Qt.LeftButton|Qt.MiddleButton|Qt.RightButton
        cursorShape: board.panning ? Qt.ClosedHandCursor : Qt.OpenHandCursor
        onPressed: m => {
            if (m.button===Qt.RightButton) board.context(Qt.point(m.x,m.y));
            else board.beginPan(Qt.point(m.x,m.y));
        }
        onPositionChanged: m => {
            if (pressedButtons & (Qt.LeftButton | Qt.MiddleButton)) board.pan(Qt.point(m.x,m.y));
        }
        onReleased: { board.panning = false; board.oldView = null; }
        onCanceled: { board.panning = false; board.oldView = null; }
    }
    Item {
        id: content
        readonly property var scene: board
        x: cam.left; y:cam.top; scale:cam.zoom; transformOrigin: Item.TopLeft
        width: cam.worldWidth; height:cam.worldHeight
        Repeater {
            id: pieces
            model: room.keys
            Work { required property string modelData; key:modelData; board: content.scene }
        }
    }
    HoverHandler { id:hover }
    WheelHandler {
        target:null
        acceptedDevices: PointerDevice.Mouse | PointerDevice.TouchPad
        onWheel: e => {
            const dy = e.pixelDelta.y || e.angleDelta.y/3;
            if (e.pixelDelta.y && !(e.modifiers & Qt.ControlModifier)) {
                cam.manual(!wheelPan.running);
                wheelPan.restart();
                cam.place(cam.cx-e.pixelDelta.x/cam.zoom,cam.cy-e.pixelDelta.y/cam.zoom,cam.zoom);
            } else cam.zoomAt(e.x,e.y, Math.exp(dy*.005));
            if (board.dragId) board.drag(Qt.point(e.x,e.y));
        }
    }
    Timer { id: wheelPan; interval: 300 }
    PinchHandler {
        target: null
        onScaleChanged: delta => cam.zoomAt(centroid.position.x,centroid.position.y,delta)
    }
    MouseArea {
        anchors.fill: parent
        visible: board.picking
        hoverEnabled: true
        cursorShape: Qt.ClosedHandCursor
        onPositionChanged: m => board.drag(Qt.point(m.x,m.y))
        onClicked: board.finish(true)
    }
    Presence { id: marker; board: content.scene }
    Timer { id:mapLife; interval:1250 }
    MiniMap {
        camera:cam; room:room
        anchors.right: parent.right; anchors.margins:14
        y: board.width>565 ? board.height-height-14 : 14
        visible: opacity>0
        opacity: mapLife.running && !cam.all ? 1:0
        Behavior on opacity { enabled: !board.reduced; NumberAnimation { duration:140 } }
    }
    Rectangle {
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: parent.bottom; anchors.bottomMargin:14
        height:40; width: controls.width+10; radius:20; color:"#f6fbfaf8"
        z:20
        Row {
            id:controls; anchors.centerIn: parent; spacing:2
            Chip { text:"Back"; enabled: cam.history.length>0; onClicked: cam.back() }
            Chip { text:"Start"; onClicked: cam.start() }
            Chip { text:"All"; chosen:cam.all; onClicked: cam.go({all:true}) }
            Chip { text:"−"; onClicked: cam.zoomAt(board.width/2,board.height/2,.8) }
            Chip { text: Math.round(cam.zoom*100)+"%"; width:58; onClicked:cam.focusAt(cam.cx,cam.cy) }
            Chip { text:"+"; onClicked: cam.zoomAt(board.width/2,board.height/2,1.25) }
        }
    }
    Timer { id:toastLife; interval:1900 }
    Rectangle {
        anchors.horizontalCenter: parent.horizontalCenter; y:12; height:32; radius:16
        width: toast.width+28; color:"#ed1d2222"; visible: toastLife.running || cam.following
        Text {
            id:toast; anchors.centerIn:parent; color:"white"; font.family:"Inter Tight"; font.pixelSize:13
            text: toastLife.running ? board.message : "Following "+board.peerName+"  ·  Esc to leave"
        }
    }
    Menu {
        id: popup
        property string key
        property point point
        width: 180
        MenuItem {
            text: "View at 100%       Z"
            onTriggered: if (popup.key) board.jumpObject(popup.key); else board.jump(popup.point)
        }
        MenuItem {
            visible: !!popup.key; height: visible ? implicitHeight : 0
            text: "Pick up"
            onTriggered: {
                board.begin(popup.key,popup.point,true);
                board.say("Click to place  ·  Esc to cancel");
            }
        }
        MenuItem { text:"Show all"; onTriggered:cam.go({all:true}) }
        MenuItem { text:"Return to start"; onTriggered:cam.start() }
        MenuItem { text:"Back"; enabled:!!cam.history.length; onTriggered:cam.back() }
    }
}
