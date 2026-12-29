import QtQuick
import Quickshell
import Quickshell.Io

Scope {
    id: room
    required property string seat
    required property var camera
    required property var pointer
    property bool joined: true
    property bool ready: false
    property var objects: ({})
    property var keys: []
    property var holds: ({})
    property var design: ({title:"", tone:0, revision:0})
    property var palette: []
    property var peer: null
    property string held: ""
    property bool dirty: true
    readonly property string other: seat === "iris" ? "leo" : "iris"
    signal notice(string message)
    signal released(string key)
    signal applied()
    signal disconnected()

    function send(op, payload={}) {
        if (!ready || !socket.connected) return;
        socket.write(JSON.stringify(Object.assign({space:"ithos", op},payload))+"\n");
        socket.flush();
    }
    function publish() {
        if (!ready) return;
        dirty = false;
        send("view", {x:camera.cx, y:camera.cy, scale:camera.zoom, pointer});
    }
    function leave() {
        joined = false;
        socket.connected = false;
    }
    function join() {
        joined = true;
        socket.connected = true;
    }
    function suspend() {
        ready = false;
        peer = null;
        held = "";
        holds = {};
        camera.stop();
        disconnected();
    }
    function receive(m) {
        if (m.space !== "ithos") return;
        if (m.op === "away") {
            suspend();
        } else if (m.op === "snapshot") {
            camera.worldWidth = m.size[0]; camera.worldHeight = m.size[1];
            objects = m.items;
            design = m.design;
            palette = m.palette;
            const active = {};
            for (const h of m.holds) active[h.id] = h;
            holds = active;
            if (!keys.length) keys = Object.keys(objects);
            peer = m.views[other] ?? null;
            ready = true;
            publish();
        } else if (m.op === "pose") {
            holds = Object.assign({},holds,{[m.pose.id]:m.pose});
        } else if (m.op === "settled") {
            objects = Object.assign({},objects,{[m.item.id]:m.item});
            const active = Object.assign({},holds);
            delete active[m.item.id];
            holds = active;
            released(m.item.id);
        } else if (m.op === "presence") {
            peer = m.view;
            camera.track(peer);
        } else if (m.op === "gone") {
            peer = null;
            camera.following = false;
        } else if (m.op === "denied") {
            if (m.id) released(m.id);
            notice(m.reason);
        } else if (m.op === "design") {
            design = m.design;
            if (m.who === seat && m.field === "title") applied();
        }
    }
    onPointerChanged: dirty = true
    Connections {
        target: room.camera
        function onCxChanged() { room.dirty = true; }
        function onCyChanged() { room.dirty = true; }
        function onZoomChanged() { room.dirty = true; }
    }
    Timer {
        interval: 24; running: room.ready && room.dirty
        onTriggered: room.publish()
    }
    Timer {
        interval: 1300; running: room.ready; repeat: true
        onTriggered: room.send("ping",{id:room.held})
    }
    Timer {
        interval: 800; running: room.joined && !socket.connected; repeat: true
        onTriggered: socket.connected = true
    }
    Socket {
        id: socket
        path: Quickshell.env("SPACES_OPEN_STUDIO") + "/" + room.seat
        parser: SplitParser { onRead: line => room.receive(JSON.parse(line)) }
        Component.onCompleted: connected = true
        onConnectionStateChanged: {
            if (connected) return;
            room.suspend();
        }
    }
}
