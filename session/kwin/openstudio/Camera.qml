import QtQuick

// All coordinates on this side of the transform are logical Space units.
QtObject {
    id: camera
    required property real vw
    required property real vh
    required property real startScale
    property real topInset: 0
    property bool reduced: false
    property real worldWidth: 7200
    property real worldHeight: 4800
    property real cx: 3600
    property real cy: 2400
    property real zoom: startScale
    property bool all: false
    property bool following: false
    property var history: []
    property size fitMargins: Qt.size(20, 20)
    readonly property real fit: Math.max(.01, Math.min(
        (vw-2*fitMargins.width)/worldWidth, (vh-2*fitMargins.height)/worldHeight))
    readonly property real left: vw/2 - cx*zoom
    readonly property real top: topInset + vh/2 - cy*zoom
    readonly property bool travelling: travel.running
    property var origin
    property var goal
    property real progress: 0
    signal navigating()

    function clamp(v, limit) { return Math.max(0, Math.min(limit, v)); }
    function logical(x, y) { return {x:(x-left)/zoom, y:(y-top)/zoom}; }
    function current() { return {x:cx, y:cy, scale:zoom, all:all}; }
    function remember() {
        history = history.slice(-15).concat([current()]);
    }
    function place(x,y,s) {
        cx = clamp(x,worldWidth);
        cy = clamp(y,worldHeight);
        zoom = Math.max(fit,Math.min(3,s));
    }
    function stop() {
        travel.stop();
        following = false;
        burst.stop();
    }
    function manual(save) {
        stop();
        if (save) remember();
        all = false;
        navigating();
    }
    function go(target,save=true) {
        stop();
        if (save) remember();
        origin = current();
        all = !!target.all;
        goal = all ? {x:worldWidth/2,y:worldHeight/2,scale:fit} : target;
        if (reduced) place(goal.x,goal.y,goal.scale);
        else travel.restart();
        navigating();
    }
    function back() {
        if (!history.length) { stop(); return; }
        const target = history[history.length-1];
        history = history.slice(0,-1);
        go(target,false);
    }
    function start() { go({x:worldWidth/2,y:worldHeight/2,scale:1}); }
    function actualSize() { focusAt(cx,cy); }
    function focusAt(x,y) { go({x,y,scale:1}); }
    function zoomAt(x,y,factor) {
        const spot = logical(x,y);
        manual(!burst.running);
        burst.start();
        const s = Math.min(3,Math.max(fit,zoom*factor));
        if (s <= fit) {
            all = true;
            place(worldWidth/2,worldHeight/2,fit);
        } else place(spot.x+(vw/2-x)/s,spot.y+(topInset+vh/2-y)/s,s);
    }
    function track(view) {
        if (!view || !following) return;
        all = view.scale <= fit;
        place(view.x,view.y,view.scale);
    }
    onFitChanged: {
        if (all) { travel.stop(); place(worldWidth/2, worldHeight/2, fit); }
        else if (zoom < fit) zoom = fit;
    }
    onProgressChanged: {
        if (!origin || !goal) return;
        const p = progress;
        // Interpolate viewport extent so a distant jump moves mostly
        // while the overview is still visible.
        const s = 1 / ((1-p)/origin.scale + p/goal.scale);
        place(origin.x+(goal.x-origin.x)*p,origin.y+(goal.y-origin.y)*p,s);
    }
    readonly property Timer burst: Timer { interval: 280 }
    readonly property NumberAnimation travel: NumberAnimation {
        target: camera; property: "progress"; from: 0; to: 1
        duration: 340; easing.type: Easing.InOutCubic
    }
}
