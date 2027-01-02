import QtQuick
import QtQuick.Shapes

Shape {
    id: glyph
    required property string symbol
    required property color ink
    property bool filled: false
    width: 18; height: 18
    preferredRendererType: Shape.CurveRenderer
    ShapePath {
        strokeWidth: 1.6; strokeColor: glyph.ink
        fillColor: glyph.filled ? glyph.ink : "transparent"
        joinStyle: ShapePath.RoundJoin; capStyle: ShapePath.RoundCap
        PathSvg {
            path: ({
                search:"M12 12L16 16 M13 7.5A5.5 5.5 0 1 1 2 7.5A5.5 5.5 0 1 1 13 7.5",
                down:"M4.5 7L9 11.5L13.5 7", left:"M11 4L6 9L11 14", right:"M7 4L12 9L7 14",
                tick:"M3.5 9.5L7.5 13.5L15 4.5", clear:"M4 4L14 14M14 4L4 14",
                filter:"M2 4H16M5 9H13M7.5 14H10.5",
                layout:"M2 3H16V15H2ZM2 9H16M9 3V15",
                copy:"M6 6H15V16H6ZM3 12H2V2H11V3",
                star:"M9 1.4L11.4 6.3L16.8 7.1L12.9 10.9L13.8 16.3L9 13.8L4.2 16.3L5.1 10.9L1.2 7.1L6.6 6.3Z",
                issue:"M16.5 9A7.5 7.5 0 1 1 1.5 9A7.5 7.5 0 1 1 16.5 9 M10.5 9A1.5 1.5 0 1 1 7.5 9A1.5 1.5 0 1 1 10.5 9"
            })[glyph.symbol] ?? ""
        }
    }
}
