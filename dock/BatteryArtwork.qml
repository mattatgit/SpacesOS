import QtQuick

Item {
    id: battery
    required property real level
    required property bool charging
    required property bool full
    property bool darkInk: false
    readonly property bool partial: !charging && !full && level < 100 && level !== 50
    readonly property real fillWidth: 20 * Math.max(0, Math.min(100, level)) / 100
    implicitWidth: 24; implicitHeight: 24
    // The supplied half variant fixes the alpha of both the unfilled
    // body and terminal. Reveal only the body of a second full export.
    Image {
        anchors.fill: parent
        source: battery.charging ? (battery.darkInk ? "assets/battery-charging-dark.svg" : "assets/battery-charging.svg")
            : !battery.full && battery.level === 50 ? "assets/battery-half.svg" : "assets/battery-full.svg"
        opacity: battery.partial ? 0.5 : 1
    }
    Item {
        visible: battery.partial
        width: battery.fillWidth
        height: 24; clip: true
        Image { width: 24; height: 24; source: "assets/battery-full.svg" }
    }
}
