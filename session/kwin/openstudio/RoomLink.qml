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
    readonly property bool core: !!Quickshell.env("SPACES_CORE_SEAT")
    property string role: ""
    property string reason: ""
    property string presenceId: seat
    property string personId: ""
    property string personName: ""
    property string peerPersonId: ""
    property string peerId: ""
    property string peerName: ""
    readonly property bool canPublish: ready || (core && joined && reason === "idle")
    readonly property bool canEdit: ready && (!core || role === "editor" || role === "owner")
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
        if (!socket.connected || !(op === "view" ? canPublish : canEdit)) return;
        socket.write(JSON.stringify(Object.assign({space:"ithos", op},payload))+"\n");
        socket.flush();
    }
    function publish() {
        if (!canPublish) return;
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
    function suspend(why = "offline") {
        ready = false;
        reason = why;
        // Idle clears the board too. Allow only a view to request readmission.
        if (why === "idle") dirty = true;
        peer = null;
        personId = personName = peerPersonId = peerId = peerName = role = "";
        held = "";
        holds = {};
        camera.stop();
        disconnected();
        if (core) {
            // Do not leave a former member's board or editor in the scene.
            keys = [];
            objects = {};
            palette = [];
            design = {title:"", tone:0, revision:0};
            presenceId = "";
        }
    }
    function identify(id, person) {
        if (id === presenceId) return;
        peerId = id;
        peerPersonId = person?.id ?? "";
        peerName = person?.name ?? "";
        // Same display name, different people. Use the shortest distinguishing
        // prefix (at least four characters) of the stable Core identity.
        if (peerName === personName && peerPersonId && peerPersonId !== personId) {
            let n = 4;
            while (peerPersonId.slice(0,n) === personId.slice(0,n)) ++n;
            peerName += " · " + peerPersonId.slice(0,n).toUpperCase();
        }
    }
    function receive(m) {
        if (m.space !== "ithos") return;
        if (m.op === "away") {
            suspend(m.reason ?? "home");
        } else if (m.op === "snapshot") {
            camera.worldWidth = m.size[0]; camera.worldHeight = m.size[1];
            objects = m.items;
            design = m.design;
            palette = m.palette;
            const active = {};
            for (const h of m.holds) active[h.id] = h;
            holds = active;
            if (!keys.length) keys = Object.keys(objects);
            reason = "";
            role = m.role ?? "editor";
            presenceId = m.presence_id ?? seat;
            const me = m.people?.[presenceId];
            personId = me?.id ?? "";
            personName = me?.name ?? "";
            peerId = core ? "" : other;
            peerPersonId = peerName = "";
            for (const id of Object.keys(m.people ?? {})) identify(id, m.people[id]);
            peer = m.views[peerId] ?? null;
            ready = true;
            publish();
        } else if (m.op === "arrived") {
            identify(m.who, m.person);
        } else if (m.op === "pose") {
            holds = Object.assign({},holds,{[m.pose.id]:m.pose});
        } else if (m.op === "settled") {
            objects = Object.assign({},objects,{[m.item.id]:m.item});
            const active = Object.assign({},holds);
            delete active[m.item.id];
            holds = active;
            released(m.item.id);
        } else if (m.op === "presence" && m.who === peerId) {
            peer = m.view;
            camera.track(peer);
        } else if (m.op === "gone" && m.who === peerId) {
            peer = null;
            if (core) peerPersonId = peerId = peerName = "";
            camera.following = false;
        } else if (m.op === "denied") {
            if (m.id) released(m.id);
            notice(m.reason);
        } else if (m.op === "design") {
            design = m.design;
            if (m.who === presenceId && m.field === "title") applied();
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
        interval: 24; running: room.canPublish && room.dirty
        onTriggered: room.publish()
    }
    Timer {
        interval: 1300; running: room.ready; repeat: true
        onTriggered: {
            // A stationary Viewer may only send view, never an editor lease.
            if (room.held) room.send("ping",{id:room.held});
            else room.publish();
        }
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
