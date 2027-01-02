import QtQuick
import Quickshell

QtObject {
    id: style
    required property var settings
    required property string prefix
    required property bool engaged
    required property bool reducedMotion
    property bool preview: false
    readonly property bool solid: Quickshell.env("SPACES_REDUCED_TRANSPARENCY") === "1"
        || Qt.styleHints.accessibility?.contrastPreference === 1
    function read(key, initial, minimum) {
        if (!settings) return initial;
        const value = Number(settings.value(prefix + key, initial));
        return Number.isFinite(value) && value >= minimum && value <= 100 ? value : initial;
    }
    property int strength: read("opacity",65,20)
    property int colour: read("colour",60,0)
    function change(alpha, saturation) {
        strength = alpha;
        colour = saturation;
        settings.setValue(prefix + "opacity", strength);
        settings.setValue(prefix + "colour", colour);
        settings.sync();
    }
    readonly property int duration: reducedMotion ? 0 : engaged ? 160 : 230
    property bool initialized: false
    Component.onCompleted: Qt.callLater(() => initialized = true)
    property real fade: solid || (engaged && !preview) ? 1 : strength / 100
    property real saturation: engaged && !preview ? 1 : colour / 100
    Behavior on fade { enabled: style.initialized && !style.preview; NumberAnimation { duration: style.duration; easing.type: Easing.OutCubic } }
    Behavior on saturation { enabled: style.initialized && !style.preview; NumberAnimation { duration: style.duration; easing.type: Easing.OutCubic } }
}
