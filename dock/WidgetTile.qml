import QtQuick
import Quickshell
import Quickshell.Wayland

// A passive, tile-sized desktop surface. The pointer grab remains at the
// original cell during a drag, so movement never feeds back into local deltas.
PanelWindow {
    id: panel
    required property WidgetPlacement placement
    required property real corner
    required property var library
    readonly property bool dark: library.appearance === "dark"
    readonly property bool glass: library.live && Quickshell.env("SPACES_REDUCED_TRANSPARENCY") !== "1"
    readonly property color ink: dark ? "#ffffff" : "#171717"
    readonly property var material: {
        const spec = Object.assign({shadowBlur:0, shadowOpacity:0, dx:0, dy:0,
            tint:"#FAFAFA", opacity:100}, library.paint("widget", !glass), {radius: corner});
        // The studio owns the original light reference. Derive the dark
        // companion here without changing its sample or preset format.
        return dark ? Object.assign({}, spec, {
            tint: glass ? "#151617" : "#323232", opacity: glass ? 68 : 100,
            first: "#FFFFFF", edgeOpacity: 33, ink: ink
        }) : spec;
    }
    anchors { left: true; top: true }
    margins { left: Math.round(placement.face.x); top: Math.round(placement.face.y) }
    implicitWidth: placement.size; implicitHeight: placement.size
    WlrLayershell.layer: WlrLayer.Bottom
    WlrLayershell.namespace: "spaces-widget"
    WlrLayershell.keyboardFocus: WlrKeyboardFocus.None
    exclusionMode: ExclusionMode.Ignore
    color: "transparent"
    mask: Region { width: 0; height: 0 }
    property Region tileGlass: Region { item: surface; radius: surface.corner }
    BackgroundEffect.blurRegion: glass ? tileGlass : null
    DockSurface {
        id: surface
        anchors.fill: parent
        material: panel.material
        tint: panel.dark ? "#323232" : "#fafafa"
        shadowColor: "transparent"
    }
    Rectangle {
        anchors.fill: parent
        radius: surface.corner
        color: "transparent"
        border.color: panel.ink; border.width: 2
        visible: panel.placement.keyboard || (!!panel.placement.board?.draft.keyboard
            && panel.placement.board.draft.widgetId === panel.placement.widgetId)
    }
}
