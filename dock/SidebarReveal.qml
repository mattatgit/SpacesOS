import QtQuick

// Both panels live on one timeline. A new destination always starts at
// the rendered position, including a reversal before the first full frame.
Item {
    id: group
    required property bool opened
    required property bool permitted
    required property bool reducedMotion
    readonly property bool interactive: opened && permitted
    property real progress: 0
    readonly property bool showing: permitted && (interactive || progress > 0)
    enabled: interactive
    visible: showing
    x: 36 * (1 - progress)
    opacity: progress
    function conceal(): void {
        slide.stop();
        progress = 0;
    }
    function updateSlide(): void {
        slide.stop();
        const destination = opened && permitted ? 1 : 0;
        if (!permitted || reducedMotion || progress === destination) {
            progress = destination;
            return;
        }
        slide.from = progress;
        slide.to = destination;
        slide.start();
    }
    onOpenedChanged: updateSlide()
    onPermittedChanged: updateSlide()
    onReducedMotionChanged: updateSlide()
    NumberAnimation {
        id: slide
        target: group; property: "progress"
        duration: 100
        easing.type: Easing.BezierSpline
        easing.bezierCurve: [0, 0, 0.58, 1, 1, 1]
    }
}
