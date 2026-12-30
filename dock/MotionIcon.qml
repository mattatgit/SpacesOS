import QtQuick

// The button owns input. This item only selects a cell of one decoded sheet.
Item {
    id: icon
    required property var spec
    required property bool hovered
    enum Presentation { Hidden, Outgoing, Interactive }
    required property int presentation
    readonly property bool eligible: presentation === MotionIcon.Interactive
    required property bool reduced
    // The generated map stays untouched. KWin sets its agreed timing here.
    property int dwellMs: spec.intentMs
    property real entryStepMs: spec.stepMs
    property real returnStepMs: spec.exitStepMs
    readonly property bool ready: atlas.status === Image.Ready
        && atlas.sourceSize.width === spec.columns * spec.cellWidth
        && atlas.sourceSize.height === spec.rows * spec.cellHeight
    readonly property bool available: ready || fallback.status === Image.Ready
    readonly property bool moving: play.running
    readonly property bool pending: intent.running
    readonly property int last: spec.sequence.length - 1
    property real phase: 0
    property bool suppressed: false
    readonly property int frame: {
        if (phase <= 0) return reduced ? spec.reduced[0] : spec.rest;
        if (phase >= last) return reduced ? spec.reduced[1] : spec.hold;
        return spec.sequence[Math.round(phase)];
    }
    enabled: false
    clip: true

    function freeze(): void {
        intent.stop();
        play.stop();
        suppressed = hovered;
    }
    function cancel(): void {
        freeze();
        phase = 0;
    }
    function release(): void {
        freeze();
        if (phase > 0) seek(false);
    }
    function seek(forward: bool): void {
        play.stop();
        const end = forward ? last : 0;
        if (reduced) { phase = end; return; }
        // Past the pink peak the sequence doubles back. Return directly
        // from the visible pose instead of playing the exchange again.
        if (!forward && phase > spec.count - 1) phase = frame;
        if (phase === end) return;
        play.to = end;
        play.duration = Math.max(1, Math.round(Math.abs(end - phase)
            * (forward ? entryStepMs : returnStepMs)));
        play.start();
    }
    function updateHover(): void {
        intent.stop();
        if (!hovered) suppressed = false;
        if (!eligible) { suppressed = hovered; return; }
        if (!ready || suppressed) return;
        if (hovered && phase === 0) intent.start();
        else seek(hovered);
    }
    onHoveredChanged: updateHover()
    // Losing input and losing the last visible pixel are different events.
    // On an interrupted exit, unwind directly from the frozen pose.
    onPresentationChanged: {
        if (presentation === MotionIcon.Hidden) cancel();
        else if (presentation === MotionIcon.Outgoing) freeze();
        else release();
    }
    onReadyChanged: {
        if (ready) updateHover();
        else cancel();
    }
    onReducedChanged: if (reduced && !pending && ready && eligible && !suppressed) seek(hovered)
    Timer {
        id: intent
        interval: icon.dwellMs
        onTriggered: if (icon.eligible && icon.hovered && icon.ready && !icon.suppressed) icon.seek(true)
    }
    NumberAnimation { id: play; target: icon; property: "phase"; easing.type: Easing.Linear }

    // This small synchronous decode matches cell zero, including its margins.
    // Keep it visible while the larger sheet loads or if validation fails.
    Image {
        id: fallback
        objectName: "motion-rest"
        anchors.fill: parent
        source: icon.spec.fallback
        smooth: true
        visible: !icon.ready
    }

    // Do not change source or sourceClipRect during playback. Bilinear
    // filtering and a transparent guard on every cell keep the edges clean.
    Image {
        id: atlas
        objectName: "motion-atlas"
        source: icon.spec.sheet
        asynchronous: true
        visible: icon.ready
        smooth: true
        mipmap: false
        fillMode: Image.Stretch
        width: icon.width * icon.spec.columns
        height: icon.height * icon.spec.rows
        x: -(icon.frame % icon.spec.columns) * icon.width
        y: -Math.floor(icon.frame / icon.spec.columns) * icon.height
    }
}
