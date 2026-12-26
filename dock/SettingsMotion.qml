import QtQuick

// Coordinates below refer to the 1254 px source painting. Prepare four small
// textures once. Only the two knob positions and track opacity change on hover.
Item {
    id: motion
    required property Image original
    required property bool hovered
    required property bool reduced
    readonly property bool ready: bed.ready && colour.ready && upper.ready && lower.ready
    property real travel: 0
    readonly property bool moving: glide.running
    readonly property real unit: width / 1254
    objectName: "settings-motion"
    enabled: false

    function move(to: real): void {
        glide.stop();
        if (reduced) { travel = 0; return; }
        if (travel === to) return;
        glide.to = to;
        glide.duration = Math.max(35, Math.round((to ? 170 : 130) * Math.abs(to - travel)));
        glide.start();
    }
    function cancel(): void {
        dwell.stop();
        glide.stop();
        travel = 0;
    }
    function intent(): void {
        dwell.stop();
        if (!hovered || reduced) move(0);
        else if (travel > 0) move(1);
        else dwell.start();
    }
    onHoveredChanged: intent()
    onReducedChanged: intent()
    Timer { id: dwell; interval: 60; onTriggered: if (motion.hovered && !motion.reduced) motion.move(1) }
    NumberAnimation { id: glide; target: motion; property: "travel"; easing.type: Easing.InOutCubic }

    component Piece: Canvas {
        property bool ready: false
        property real span: 1254
        width: 192; height: width
        transformOrigin: Item.TopLeft
        scale: motion.unit * span / width
        smooth: true
        antialiasing: true
        // An additional offscreen layer is displaced on fractional software renders.
        layer.enabled: GraphicsInfo.api !== GraphicsInfo.Software
        layer.mipmap: true
        layer.smooth: true
        readonly property url asset: motion.original.source
        readonly property real factor: 256 / 1254
        Component.onCompleted: loadImage(asset, Qt.size(256, 256))
        onImageLoaded: requestPaint()
        onPainted: if (isImageLoaded(asset)) ready = true
        function begin(): var {
            const c = getContext("2d");
            c.reset();
            c.scale(width / span, width / span);
            return c;
        }
    }

    // Reconstruct only the hidden halves from the clear side of each track.
    // The original outer casing stays in place underneath the patches.
    Piece {
        id: bed
        opacity: motion.ready && motion.travel > 0 ? 1 : 0
        onPaint: {
            if (!isImageLoaded(asset)) return;
            const c = begin();
            c.beginPath();
            c.rect(218, 235, 407, 380);
            c.rect(625, 735, 411, 366);
            c.clip();
            c.translate(1250, 0);
            c.scale(-1, 1);
            c.drawImage(asset, 0, 0, 1254, 1254);
        }
    }
    Piece {
        id: colour
        opacity: bed.opacity * motion.travel
        onPaint: {
            if (!isImageLoaded(asset)) return;
            const c = begin();
            // Lift the blue recess from the unobstructed half below.
            c.save();
            c.beginPath();
            c.roundedRect(266, 281, 714, 287, 143, 143);
            c.clip();
            c.translate(623, 281);
            for (let side = 0; side < 2; ++side) {
                c.drawImage(asset, 265 * factor, 779 * factor, 357 * factor, 274 * factor, -357, 0, 359, 287);
                c.scale(-1, 1);
            }
            c.restore();

            // The original hides the right end of the lower channel. Match
            // its neutral inset to the upper clay without mirroring a knob.
            const grey = c.createLinearGradient(0, 766, 0, 1066);
            grey.addColorStop(0, "#aaa9ac");
            grey.addColorStop(0.14, "#d8d8da");
            grey.addColorStop(0.45, "#e1e1e3");
            grey.addColorStop(0.90, "#dddddf");
            grey.addColorStop(1, "#eae9eb");
            c.fillStyle = grey;
            c.beginPath();
            c.roundedRect(252, 768, 740, 297, 148, 148);
            c.fill();
        }
    }
    component Knob: Piece {
        required property int cx
        required property int cy
        required property int radius
        required property int distance
        span: 400
        width: 80
        opacity: bed.opacity
        x: (cx - span / 2 + distance * motion.travel) * motion.unit
        y: (cy - span / 2) * motion.unit
        onPaint: {
            if (!isImageLoaded(asset)) return;
            const c = begin();
            c.translate(span / 2, span / 2);
            const shade = c.createRadialGradient(0, 6, radius - 8, 0, 6, radius + 32);
            shade.addColorStop(0, "#b0000000");
            shade.addColorStop(0.35, "#51000000");
            shade.addColorStop(1, "transparent");
            c.fillStyle = shade;
            c.fillRect(-200, -200, 400, 400);
            c.beginPath();
            c.arc(0, 0, radius, 0, Math.PI * 2, false);
            c.clip();
            c.drawImage(asset, -cx, -cy, 1254, 1254);
        }
    }
    Knob { id: upper; cx: 408; cy: 424; radius: 149; distance: 428 }
    Knob { id: lower; cx: 837; cy: 919; radius: 143; distance: -429 }
}
