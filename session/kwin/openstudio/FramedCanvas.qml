import QtQuick

// One viewport-sized layer over the shared wallpaper, even when most of
// the Space is off screen. The work, presence and shell stay above this.
Canvas {
    id: frame
    required property Camera camera
    readonly property real leftEdge: camera.left
    readonly property real topEdge: camera.top
    readonly property real span: camera.worldWidth * camera.zoom
    readonly property real rise: camera.worldHeight * camera.zoom
    readonly property real radius: 16
    readonly property real level: Math.max(0, Math.log2(camera.zoom / camera.fit))
    readonly property real wash: {
        const t = Math.max(0, Math.min(1, Math.log(camera.zoom) / Math.log(Math.min(.99, camera.fit))));
        return t*t*(3-2*t);
    }

    // At working scale the wallpaper is unaltered unless an edge is visible.
    visible: wash > 0 || leftEdge > -radius || topEdge > -radius
        || leftEdge + span < width + radius || topEdge + rise < height + radius
    onVisibleChanged: if (visible) requestPaint()
    onLeftEdgeChanged: if (visible) requestPaint()
    onTopEdgeChanged: if (visible) requestPaint()
    onSpanChanged: if (visible) requestPaint()
    onRiseChanged: if (visible) requestPaint()
    onLevelChanged: if (visible) requestPaint()
    onWidthChanged: if (visible) requestPaint()
    onHeightChanged: if (visible) requestPaint()

    // The frame is the outside grid line. Use integer indices to avoid
    // accumulated rounding error, including on fractionally scaled outputs.
    function drawGrid(c, subdivision, incoming, intensity) {
        if (intensity <= 0) return;
        const columns = 60 * subdivision, rows = 40 * subdivision;
        const dx = span / columns, dy = rise / rows;
        const x0 = Math.max(1, Math.ceil((-1-leftEdge)/dx));
        const y0 = Math.max(1, Math.ceil((-1-topEdge)/dy));
        const x1 = Math.min(columns-1, Math.floor((width+1-leftEdge)/dx));
        const y1 = Math.min(rows-1, Math.floor((height+1-topEdge)/dy));
        c.fillStyle = "#282b2d";
        c.globalAlpha = .27 * wash * intensity;
        c.beginPath();
        for (let j = y0; j <= y1; ++j) {
            const y = topEdge + j*dy;
            for (let i = x0; i <= x1; ++i) {
                if (incoming && !(i%2 || j%2)) continue;
                const x = leftEdge + i*dx;
                c.moveTo(x+1, y);
                c.arc(x, y, 1, 0, 2*Math.PI);
            }
        }
        c.fill();
    }

    onPaint: {
        const c = getContext("2d");
        c.reset();
        c.beginPath();
        c.roundedRect(leftEdge, topEdge, span, rise, radius, radius);
        c.fillStyle = "#eae9e4";
        c.globalAlpha = .51 * wash;
        c.fill();
        // Reuse the same path as a hole in the darker surround.
        c.rect(0, 0, width, height);
        c.fillRule = Qt.OddEvenFill;
        c.fillStyle = "#0c0d10";
        c.globalAlpha = .55;
        c.fill();
        if (wash <= 0) return;

        // Crossfade only the new intersections. Existing dots never shift.
        const octave = Math.floor(level);
        const base = Math.pow(2, octave);
        const t = Math.max(0, (level-octave-.62)/.38);
        drawGrid(c, base, false, 1);
        drawGrid(c, base*2, true, t*t*(3-2*t));
    }
}
