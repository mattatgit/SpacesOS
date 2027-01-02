import QtQuick
import QtQuick.Shapes
import QtQuick.Effects

// Shared 18-unit drawings for compact rows and cards. A vector renderer
// keeps strokes at display resolution even on a fractional-scale panel.
Item {
    id: glyph
    required property string section
    required property color ink
    required property url portrait

    Image {
        id: photo
        anchors.fill: parent
        visible: status === Image.Ready
        source: glyph.section === "user" ? glyph.portrait : ""
        fillMode: Image.PreserveAspectCrop
        layer.enabled: visible
        layer.effect: MultiEffect { maskEnabled: true; maskSource: avatarMask }
    }
    Rectangle {
        id: avatarMask
        anchors.fill: parent; radius: 4; visible: false; layer.enabled: photo.visible
    }
    Image {
        anchors.centerIn: parent
        visible: glyph.section === "about"
        width: 14; height: 14
        sourceSize: Qt.size(28,28)
        source: visible ? "assets/menu-spaces.svg" : ""
        layer.enabled: visible && glyph.ink.hslLightness < 0.5
        layer.effect: MultiEffect { brightness: -1 }
    }
    Item {
        visible: glyph.section === "power"
        anchors.centerIn: parent; width: 16; height: 9
        Rectangle { width: 13; height: 9; radius: 1; color: glyph.ink; opacity: 0.45 }
        Rectangle { width: 7; height: 9; radius: 1; color: glyph.ink }
        Rectangle { x: 14; y: 2; width: 2; height: 5; radius: 1; color: glyph.ink; opacity: 0.55 }
    }
    Shape {
        width: 18; height: 18; anchors.centerIn: parent
        scale: glyph.width / 18
        visible: !photo.visible && glyph.section !== "about"
        preferredRendererType: Shape.CurveRenderer
        ShapePath {
            readonly property bool solid: ["lock", "wifi", "bt"].includes(glyph.section)
            fillColor: solid ? glyph.ink : "transparent"
            fillRule: ShapePath.OddEvenFill
            strokeColor: solid ? "transparent" : glyph.ink
            strokeWidth: 1.5
            capStyle: ShapePath.RoundCap
            joinStyle: ShapePath.RoundJoin
            PathSvg {
                path: {
                    switch (glyph.section) {
                    case "user":
                        return "M9 2a3.5 3.5 0 1 0 0 7a3.5 3.5 0 1 0 0-7 M2.5 16c.6-6.5 12.4-6.5 13 0";
                    case "look":
                        // Eight rounded sun rays enclosing a crescent.
                        return "M8 2Q9 .7 10 2L11.4 3.5 14 3.3Q15 3.3 14.8 4.5L14.6 6.5 16.2 8Q17.4 9 16.2 10L14.6 11.5 14.8 13.7Q15 15 13.7 14.8L11.5 14.6 10 16Q9 17.4 8 16L6.5 14.6 4.3 14.8Q3 15 3.2 13.7L3.4 11.5 1.8 10Q.6 9 1.8 8L3.4 6.5 3.2 4.3Q3 3 4.3 3.2L6.5 3.4Z M9 5.4a3.6 3.6 0 1 1 0 7.2Z";
                    case "access":
                        return "M1.5 9Q4.5 4 9 4Q13.5 4 16.5 9Q13.5 14 9 14Q4.5 14 1.5 9Z M9 6.6a2.4 2.4 0 1 1 0 4.8a2.4 2.4 0 1 1 0-4.8Z";
                    case "pad":
                        return "M3.4 13.5Q1.5 13.5 1.5 11.5V4Q1.5 1.5 4 1.5H14Q16.5 1.5 16.5 4V11Q16.5 12.5 15.6 13 M8.3 16.5L5 12.8C4 11.3 5.4 10.4 6.6 11.4L8 12.4V6.2a1.2 1.2 0 0 1 2.4 0V9L13.1 9.8Q15.4 10.3 14.8 12.8L14 16.5Z";
                    case "saver":
                        return "M3 1H15Q17 1 17 3V15Q17 17 15 17H3Q1 17 1 15V3Q1 1 3 1Z M1 8L4 5 7.5 8.5 11.5 4.5 14.5 7.5 17 5 M1 13L4 10 7.5 13.5 11.5 9.5 14.5 12.5 17 10";
                    case "lock":
                        return "M4.7 7V6a4.3 4.3 0 0 1 8.6 0V7Q15 7 15 9V14Q15 16 13 16H5Q3 16 3 14V9Q3 7 4.7 7Z M6.5 7V6a2.5 2.5 0 0 1 5 0V7Z";
                    case "display":
                        return "M4 3H14Q16 3 16 5V10Q16 12 14 12H4Q2 12 2 10V5Q2 3 4 3Z M9 12V15 M6.5 15H11.5";
                    case "wifi":
                        return "M2 6Q9 .8 16 6L14.4 7.8Q9 3.9 3.6 7.8Z M4.4 9Q9 5.5 13.6 9L12 10.9Q9 8.7 6 10.9Z M7 12.2Q9 10.8 11 12.2L9 14.6Z";
                    case "bt":
                        return "M8.1 2.5Q8.1 1.4 9.1 2.1L13.3 5.6Q14 6.3 13.3 6.9L10.6 9 13.3 11.2Q14 11.9 13.3 12.5L9.1 15.9Q8.1 16.6 8.1 15.5V10.8L5.4 13 4.3 11.7 7.7 9 4.3 6.3 5.4 5 8.1 7.2Z M9.7 4.7V7.7L11.6 6.2Z M9.7 10.3V13.3L11.6 11.8Z";
                    case "plug":
                        return "M4 1v4 M8 1v4 M2 5h8v1a4 4 0 0 1-8 0Z M6 10v3a3 3 0 0 0 6 0v-2a2 2 0 0 1 4 0v4";
                    case "clock":
                        return "M9 1.8a7.2 7.2 0 1 1 0 14.4a7.2 7.2 0 1 1 0-14.4Z M9 5.5V9L12 11.5";
                    case "brightness":
                        return "M9 5a4 4 0 1 1 0 8a4 4 0 1 1 0-8 M9 1v1.5 M9 15.5V17 M1 9h1.5 M15.5 9H17 M3.3 3.3l1.1 1.1 M13.6 13.6l1.1 1.1 M3.3 14.7l1.1-1.1 M13.6 4.4l1.1-1.1";
                    case "muted":
                        return "M3 6H5L10 3V15L5 12H3V6Z M13 7L17 11 M13 11L17 7";
                    case "sound":
                        return "M3 6H5L9 2.8Q10 2.2 10 3.5V14.5Q10 15.8 9 15.2L5 12H3Q1.5 12 1.5 10.5V7.5Q1.5 6 3 6Z M5 6V12 M12.6 7.7Q14 9 12.6 10.3 M15 6Q18 9 15 12";
                    case "dock":
                        return "M3 5H15Q17 5 17 7V11Q17 13 15 13H3Q1 13 1 11V7Q1 5 3 5Z M5 8V10 M9 8V10 M13 8V10";
                    default: return "";
                    }
                }
            }
        }
    }
}
