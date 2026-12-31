import QtQuick
import QtQuick.Effects

Item {
    id: portrait
    required property string seat
    required property color accent
    // The two halves of this local sample sheet are fictional people.
    property url photo: Qt.resolvedUrl("portraits.jpg")
    Rectangle {
        anchors.fill: parent
        color: portrait.accent; radius: width / 2
        Text {
            visible: picture.status !== Image.Ready
            anchors.centerIn: parent
            text: portrait.seat.substring(0, 1).toUpperCase()
            color: "#101817"; font.family: "Inter Tight"; font.bold: true
            font.pixelSize: Math.round(portrait.height * .48)
        }
    }
    Rectangle {
        id: crop
        anchors.fill: parent; radius: width / 2
        layer.enabled: true; visible: false
        layer.textureSize: Qt.size(96,96)
    }
    Image {
        id: picture
        anchors.fill: parent
        source: portrait.photo
        sourceClipRect: Qt.rect(portrait.seat === "iris" ? 0 : 128, 0, 128, 128)
        fillMode: Image.PreserveAspectCrop
        mipmap: true; visible: status === Image.Ready
        layer.enabled: true
        layer.textureSize: Qt.size(96,96)
        layer.effect: MultiEffect { maskEnabled: true; maskSource: crop }
    }
    Rectangle {
        anchors.fill: parent; radius: width / 2
        color: "transparent"; border.color: portrait.accent; border.width: 1.5
    }
}
