import QtQuick
import QtQuick.Effects
import QtQuick.Shapes

Item {
    id: surface

    property Item backdrop: null
    property real bottomOffset: 0
    required property color tint
    property color outline: "transparent"
    property color shadowColor: "#26000000"
    readonly property int shadowMargin: 20

    // The Figma shadow falls outside the glass, leaving the tint uniform inside.
    Item {
        id: shadow
        anchors.fill: parent
        anchors.margins: -surface.shadowMargin
        layer.enabled: true
        layer.effect: MultiEffect {
            maskEnabled: true
            maskInverted: true
            maskSource: shadowMask
        }

        RectangularShadow {
            anchors.fill: parent
            anchors.margins: surface.shadowMargin
            radius: 16
            blur: 15
            color: surface.shadowColor
        }
    }

    Item {
        id: shadowMask
        anchors.fill: shadow
        visible: false
        layer.enabled: true

        Rectangle {
            anchors.fill: parent
            anchors.margins: surface.shadowMargin
            radius: 16
        }
    }

    Loader {
        anchors.fill: parent
        active: surface.backdrop !== null
        sourceComponent: Component {
            Item {
                ShaderEffectSource {
                    id: sample
                    anchors.fill: parent
                    visible: false
                    sourceItem: surface.backdrop
                    sourceRect: sourceItem ? Qt.rect((sourceItem.width - width) / 2,
                        sourceItem.height - surface.bottomOffset - height, width, height) : Qt.rect(0, 0, 0, 0)
                }
                Rectangle {
                    id: rounded
                    anchors.fill: parent
                    visible: false; layer.enabled: true; radius: 16
                }
                MultiEffect {
                    anchors.fill: parent
                    source: sample
                    autoPaddingEnabled: false
                    blurEnabled: true; blurMax: 48; blur: 0.9
                    maskEnabled: true; maskSource: rounded
                }
            }
        }
    }

    Shape {
        anchors.fill: parent
        preferredRendererType: Shape.CurveRenderer

        ShapePath {
            fillColor: surface.tint
            strokeColor: surface.outline
            strokeWidth: 0.5

            PathRectangle {
                x: 0.25
                y: 0.25
                width: surface.width - 0.5
                height: surface.height - 0.5
                radius: 16
            }
        }
    }
}
