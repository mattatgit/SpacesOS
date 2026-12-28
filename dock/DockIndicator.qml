import QtQuick

Rectangle {
    id: mark
    required property real dockHeight
    readonly property real factor: dockHeight / 64
    property string app: ""
    property bool running: true
    property bool pending: false
    property bool reducedMotion: false
    property bool presented: true
    readonly property bool animatable: visible && presented && !reducedMotion
    readonly property bool moving: pulse.running || expand.running
    property real expansion: 1
    property string waitingFor: ""
    readonly property int stage: running ? 2 : pending ? 1 : 0

    y: 56 * factor
    width: height * (1 + expansion)
    height: 4 * factor
    radius: height / 2
    color: "white"
    visible: stage !== 0

    function sync(): void {
        if (stage === 1 && animatable && waitingFor === app && pulse.running) return;
        const widen = stage === 2 && animatable && app && waitingFor === app;
        pulse.stop();
        expand.stop();
        waitingFor = stage === 1 && animatable ? app : "";
        if (widen) {
            expand.start();
        } else {
            expansion = stage === 1 ? 0 : 1;
            opacity = 1;
            if (stage === 1 && animatable) pulse.start();
        }
    }
    onStageChanged: sync()
    onAnimatableChanged: sync()
    onAppChanged: sync()
    SequentialAnimation {
        id: pulse
        loops: Animation.Infinite
        NumberAnimation { target: mark; property: "opacity"; to: 0.55; duration: 600; easing.type: Easing.InOutSine }
        NumberAnimation { target: mark; property: "opacity"; to: 1; duration: 600; easing.type: Easing.InOutSine }
    }
    ParallelAnimation {
        id: expand
        NumberAnimation { target: mark; property: "expansion"; to: 1; duration: 160; easing.type: Easing.OutCubic }
        NumberAnimation { target: mark; property: "opacity"; to: 1; duration: 160; easing.type: Easing.OutCubic }
    }
}
