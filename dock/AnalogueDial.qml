import QtQuick

// The study's 134-unit face sits 10 units inside a 154-unit tile.
// Keep the type and geometry live at fractional output scales.
Item {
    id: dial
    required property date time
    required property string family
    required property color ink
    readonly property color accent: "#f55a24"
    readonly property real unit: Math.min(width, height) / 154
    property var wall: null
    readonly property int minute: wall?.minute ?? time.getMinutes()
    readonly property int hour: (wall?.hour ?? time.getHours()) % 12
    readonly property real hourAngle: hour * 30 + minute / 2

    component Radial: Item {
        id: spoke
        required property real forward
        required property real thickness
        property real end: 0
        property color paint: dial.ink
        anchors.centerIn: parent
        Rectangle {
            width: spoke.thickness * dial.unit
            height: (spoke.forward - spoke.end) * dial.unit
            x: -width / 2
            y: -spoke.forward * dial.unit
            radius: width / 2
            antialiasing: true
            color: spoke.paint
        }
    }
    Repeater {
        model: 60
        Radial {
            required property int index
            readonly property bool major: index % 5 === 0
            rotation: index * 6
            forward: 63
            end: forward - (major ? 5 : 2.7)
            thickness: major ? 1.6 : 1
            opacity: major ? 0.86 : 0.39
        }
    }
    Repeater {
        model: 12
        Text {
            required property int index
            readonly property real angle: (index + 1) * Math.PI / 6
            x: (dial.width - implicitWidth) / 2 + Math.sin(angle) * 47 * dial.unit
            y: dial.height / 2 + (5 - Math.cos(angle) * 47) * dial.unit - baselineOffset * scale
            text: index + 1
            font.family: dial.family
            font.pixelSize: 15
            font.weight: Font.DemiBold
            font.variableAxes: ({ "wght": 610 })
            font.hintingPreference: Font.PreferNoHinting
            transformOrigin: Item.Top
            scale: 14.8 * dial.unit / font.pixelSize
            renderType: Text.CurveRendering
            color: dial.ink
            Accessible.ignored: true
        }
    }
    Radial { rotation: dial.hourAngle; forward: 31; end: -5; thickness: 4 }
    Radial { rotation: dial.minute * 6; forward: 49; end: -6; thickness: 3 }
    Radial { rotation: (dial.wall?.second ?? dial.time.getSeconds()) * 6; forward: 54; end: -10; thickness: 1.5; paint: dial.accent }
    Rectangle {
        anchors.centerIn: parent
        anchors.alignWhenCentered: false
        width: 6 * dial.unit; height: width; radius: width / 2
        antialiasing: true; color: dial.accent
        Rectangle {
            anchors.centerIn: parent
            anchors.alignWhenCentered: false
            width: 2.7 * dial.unit; height: width; radius: width / 2
            antialiasing: true; color: "white"
        }
    }
}
