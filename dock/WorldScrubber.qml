import QtQuick
import QtQuick.Effects

Item {
    id: scrub
    required property color ink
    required property double live
    property double preview: 0
    readonly property double instant: preview || live
    readonly property bool reviewing: preview !== 0
    readonly property real range: 12 * 3600000
    readonly property real fraction: Math.max(0, Math.min(1, .5 + (instant - live) / (range*2)))
    readonly property int delta: Math.round((instant - live)/60000)
    readonly property string difference: (delta < 0 ? "−" : "+") + Math.floor(Math.abs(delta)/60)
        + ":" + String(Math.abs(delta)%60).padStart(2, "0")
    function reset() { preview = 0; }
    function constrain(ms) { return Math.min(live + range, Math.max(live - range, ms)); }
    function nudge(minutes) {
        preview = constrain(instant + minutes * 60000);
        if (preview === live) reset();
    }
    function seek(pos) {
        if (Math.abs(pos - 0.5) < 0.005) { reset(); return; }
        // Snap wall time, including in :30 and :45 zones. Keyboard nudges
        // retain one-minute precision and never write through to the clock.
        const candidate = live + (Math.min(1, Math.max(0,pos)) * 2 - 1) * range;
        preview = constrain(Math.round(candidate / 900000) * 900000);
    }
    Accessible.role: Accessible.Slider
    Accessible.name: qsTr("Preview time, %1").arg(reviewing ? difference : qsTr("Now"))
    Accessible.onIncreaseAction: nudge(1)
    Accessible.onDecreaseAction: nudge(-1)
    // The track spans the content insets, with a round cap beyond each
    // endpoint. Keep the same neutral treatment while previewing.
    Rectangle {
        y: -1; width: parent.width; height: 1
        color: scrub.ink.hslLightness > .5 ? Qt.alpha(scrub.ink, .09) : "#f3f3f3"
    }
    Rectangle {
        anchors.centerIn: parent
        width: parent.width + height; height: 4; radius: 2
        color: "#9ea39e"
    }
    Item {
        id: head
        anchors.verticalCenter: parent.verticalCenter
        x: scrub.fraction * scrub.width - width / 2
        width: 16; height: width
        // The broad blur of a 16 px disc is very faint. Qt's analytical
        // shadow keeps full density at the edge, so attenuate this layer.
        RectangularShadow {
            anchors.fill: parent
            radius: 8; blur: 50
            color: "#04000000"
        }
        RectangularShadow {
            anchors.fill: parent
            radius: 8; blur: 4
            color: "#80000000"
        }
        Rectangle {
            anchors.fill: parent
            radius: 8; color: "white"
            Rectangle {
                anchors.centerIn: parent
                width: 8; height: width
                radius: 4; color: "#cdd1cd"
            }
        }
    }
    MouseArea {
        anchors.fill: parent
        anchors.leftMargin: -head.width / 2
        anchors.rightMargin: -head.width / 2
        cursorShape: Qt.PointingHandCursor
        onPressed: event => scrub.seek((event.x + x) / scrub.width)
        onPositionChanged: event => { if (pressed) scrub.seek((event.x + x) / scrub.width); }
    }
}
