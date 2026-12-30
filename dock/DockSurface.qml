import QtQuick
import QtQuick.Effects
import QtQuick.Shapes

Item {
    id: surface

    property Item backdrop: null
    property real bottomOffset: 0
    property var material: null
    readonly property real corner: Math.min(width/2, height/2, material?.radius ?? 16)
    property color tint: "transparent"
    property color outline: "transparent"
    property color shadowColor: "#26000000"
    readonly property int shadowMargin: material ? Math.ceil(material.shadowBlur + Math.max(Math.abs(material.dx), Math.abs(material.dy)) + 3) : 20

    // The Figma shadow falls outside the glass, leaving the tint uniform inside.
    Item {
        id: shadow
        visible: !surface.material || surface.material.shadowOpacity > 0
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
            radius: surface.corner
            blur: surface.material?.shadowBlur ?? 15
            offset: Qt.vector2d(surface.material?.dx ?? 0, surface.material?.dy ?? 0)
            color: surface.material ? Qt.alpha(surface.material.shadow, surface.material.shadowOpacity/100) : surface.shadowColor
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
            radius: surface.corner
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
                    visible: false; layer.enabled: true; radius: surface.corner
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
            fillColor: surface.material ? Qt.alpha(surface.material.tint, surface.material.opacity/100) : surface.tint
            strokeColor: surface.material ? "transparent" : surface.outline
            strokeWidth: 0.5

            PathRectangle {
                x: surface.material ? 0 : 0.25
                y: x
                width: surface.width - 2*x
                height: surface.height - 2*y
                radius: surface.corner
            }
        }
    }

    // A gradient ring keeps the interior clear and the foreground unfiltered.
    Shape {
        id: ring
        anchors.fill: parent
        readonly property real edge: surface.material?.edge ?? 0
        readonly property real inset: surface.material?.inside ? 0 : -edge/2
        visible: edge > 0
        preferredRendererType: Shape.CurveRenderer
        opacity: (surface.material?.edgeOpacity ?? 0) / 100
        ShapePath {
            strokeWidth: -1
            fillRule: ShapePath.OddEvenFill
            fillGradient: LinearGradient {
                x1: 0; y1: 0; x2: ring.width; y2: ring.height * 0.022
                GradientStop { position: 0; color: surface.material?.first ?? "transparent" }
                GradientStop { position: 1; color: (surface.material?.gradient ? surface.material.last : surface.material?.first) ?? "transparent" }
            }
            PathRectangle {
                x: ring.inset; y: x
                width: ring.width - 2*x; height: ring.height - 2*y
                radius: Math.max(0, surface.corner - x)
            }
            PathRectangle {
                x: ring.inset + ring.edge; y: x
                width: Math.max(0, ring.width - 2*x); height: Math.max(0,ring.height - 2*y)
                radius: Math.max(0, surface.corner - x)
            }
        }
    }
}
