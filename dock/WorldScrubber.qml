import QtQuick

Item {
    id: scrub
    required property color ink
    required property string family
    required property color accent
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
    Rectangle {
        width: parent.width; height: 1
        color: Qt.alpha(scrub.ink,0.13)
    }
    Item {
        id: rail
        x: 5; y: 12; width: parent.width-10; height: 2
        Rectangle { anchors.fill: parent; radius: 1; color: Qt.alpha(scrub.ink,0.26) }
        Repeater {
            model: 9
            Rectangle {
                required property int index
                x: Math.round(index*rail.width/8)
                width: 1; height: index === 4 ? 10 : 6
                anchors.verticalCenter: parent.verticalCenter
                color: Qt.alpha(scrub.ink,0.45)
            }
        }
        Rectangle {
            x: (scrub.fraction < .5 ? scrub.fraction : .5)*rail.width
            width: Math.abs(scrub.fraction-.5)*rail.width
            height: 2; color: scrub.accent
        }
        Rectangle {
            anchors.verticalCenter: parent.verticalCenter
            x: Math.round(scrub.fraction*rail.width) - width/2
            width: seekArea.pressed ? 14 : 11; height: width
            radius: width/2
            color: scrub.reviewing ? scrub.accent : scrub.ink
        }
    }
    MouseArea {
        id: seekArea
        anchors.fill: parent
        anchors.bottomMargin: 15
        cursorShape: Qt.PointingHandCursor
        onPressed: event => scrub.seek((event.x-rail.x)/rail.width)
        onPositionChanged: event => { if (pressed) scrub.seek((event.x-rail.x)/rail.width); }
    }
    Repeater {
        model: ["−12h", scrub.reviewing ? scrub.difference : qsTr("Now"), "+12h"]
        Text {
            required property string modelData
            required property int index
            y: 21
            x: index*(parent.width-width)/2
            text: modelData
            color: index === 1 ? scrub.ink : Qt.alpha(scrub.ink,0.78)
            font.family: scrub.family; font.pixelSize: 10; font.weight: Font.Medium
        }
    }
}
