import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Effects
import QtQuick.Shapes

Item {
    id: strip
    required property var board
    required property Item backdrop
    readonly property var camera: board.camera
    width: row.width + 10; height: 46

    RectangularShadow {
        anchors.fill: parent; radius: 15; blur: 15; color: "#40000000"
    }
    ShaderEffectSource {
        id: sample
        anchors.fill: parent; visible: false
        sourceItem: strip.backdrop
        sourceRect: Qt.rect(strip.x, strip.y, strip.width, strip.height)
    }
    Rectangle {
        id: clipMask
        anchors.fill: parent; visible: false; layer.enabled: true; radius: 15
    }
    MultiEffect {
        anchors.fill: parent
        source: sample; autoPaddingEnabled: false
        blurEnabled: true; blurMax: 32; blur: 1
        maskEnabled: true; maskSource: clipMask
    }
    Rectangle {
        anchors.fill: parent; radius: 15; color: "#850e1115"
        border.width: 1; border.color: "#45ffffff"
        MouseArea { anchors.fill: parent; acceptedButtons: Qt.AllButtons }
    }

    component Action: AbstractButton {
        id: control
        required property string label
        property string path: ""
        property bool selected: false
        width: 36; height: 36
        Accessible.name: label
        hoverEnabled: true; focusPolicy: Qt.TabFocus
        background: Rectangle {
            radius: 10
            color: control.down ? "#52ffffff" : control.hovered ? "#30ffffff"
                : control.selected ? "#26ffffff" : "transparent"
            border.width: control.visualFocus ? 1 : 0; border.color: "white"
        }
        contentItem: Item {
            Shape {
                width: 18; height: 18; anchors.centerIn: parent
                visible: !!control.path
                preferredRendererType: Shape.CurveRenderer
                ShapePath {
                    fillColor: "transparent"; strokeColor: "white"; strokeWidth: 1.7
                    capStyle: ShapePath.RoundCap; joinStyle: ShapePath.RoundJoin
                    PathSvg { path: control.path }
                }
            }
            Text {
                anchors.centerIn: parent; text: control.text; color: "white"
                font.family: "Inter Tight"; font.weight: Font.DemiBold; font.pixelSize: 14
            }
        }
        ToolTip.visible: hovered && !down
        ToolTip.delay: 700; ToolTip.text: label
    }
    component Divider: Item {
        width: 11; height: 36
        Rectangle { width: 1; height: 18; anchors.centerIn: parent; color: "#59ffffff" }
    }
    function zoom(factor) {
        board.focusCanvas();
        camera.zoomAt(camera.vw/2, camera.topInset+camera.vh/2, factor);
    }
    Row {
        id: row
        x: 5; y: 5
        Action { label: "Zoom out"; path: "M3 9 H15"; onClicked: strip.zoom(.8) }
        Action {
            label: "100% here"; width: 56
            text: Math.round(strip.camera.zoom*100) + "%"
            onClicked: { strip.board.focusCanvas(); strip.camera.actualSize(); }
        }
        Action { label: "Zoom in"; path: "M3 9 H15 M9 3 V15"; onClicked: strip.zoom(1.25) }
        Divider {}
        Action {
            label: "All"; selected: strip.camera.all
            path: "M2 6 V2 H6 M12 2 H16 V6 M16 12 V16 H12 M6 16 H2 V12"
            onClicked: { strip.board.focusCanvas(); strip.camera.go({all:true}); }
        }
        Divider {}
        Action {
            label: "Home view"; path: "M1.5 8 L9 1.75 L16.5 8 M3.5 6.5 V16 H7 V11 H11 V16 H14.5 V6.5"
            onClicked: { strip.board.focusCanvas(); strip.camera.start(); }
        }
    }
}
