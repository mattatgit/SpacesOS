import QtQuick
import "DockProfiles.js" as Profiles

// One pair of handles and one Bin ride the glass throughout Main ↔ Tools.
// The buttons underneath retain the keyboard order and accessibility labels.
Item {
    id: ends
    required property DockState dockState
    required property bool binHovered
    property real inset: 0
    property bool lifted: false
    property bool removing: false
    property real trailingOpacity: 1
    readonly property var profile: Profiles.atHeight(dockState.profile)
    readonly property var bin: profile.icons[6]

    Repeater {
        model: 2
        DockDivider {
            required property int index
            objectName: "main-divider-" + index
            dockState: ends.dockState
            centerX: index ? ends.width - (ends.profile.width - ends.profile.dividers[1]) + ends.inset : ends.profile.dividers[0] - ends.inset
            source: "assets/" + ends.profile.divider
            opacity: index ? ends.trailingOpacity : 1
        }
    }

    Item {
        x: ends.width - (ends.profile.width - ends.bin[0]) + ends.inset
        y: ends.bin[1]
        transform: Translate {
            y: ends.lifted ? -4 : 0
            Behavior on y { enabled: !ends.dockState.reducedMotion; NumberAnimation { duration: 100 } }
        }
        width: ends.bin[2]; height: width
        opacity: ends.trailingOpacity
        scale: ends.binHovered ? 0.96 : 1
        Behavior on scale { enabled: !ends.dockState.reducedMotion; NumberAnimation { duration: 100; easing.type: Easing.InOutQuad } }
        Image {
            objectName: "bin-artwork"
            anchors.fill: parent
            source: "assets/bin-full.png"
            visible: ends.dockState.binFull
            fillMode: Image.PreserveAspectFit
            mipmap: true
        }
        Image {
            objectName: "bin-empty-artwork"
            anchors.fill: parent
            source: "assets/bin-empty.png"
            visible: !ends.dockState.binFull
            fillMode: Image.PreserveAspectFit
            mipmap: true
        }
        Rectangle {
            anchors.fill: parent
            visible: ends.removing
            radius: width / 5
            color: "transparent"
            border.color: "#d44937"
            border.width: 2
        }
    }
}
