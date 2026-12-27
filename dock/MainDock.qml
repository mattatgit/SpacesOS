import QtQuick
import "MotionAssets.js" as MotionAssets

Item {
    id: dock

    required property DockState dockState
    required property string tooltipFont
    // Arlo and the first divider never leave this surface. The keyboard
    // overlay takes input, while the original player holds its exact pose.
    property real composerMix: dockState.arloOpen ? 1 : 0
    readonly property real otherOpacity: Math.max(0, 1 - 2 * composerMix)
    Behavior on composerMix {
        enabled: !dock.dockState.reducedMotion
        NumberAnimation { duration: 175; easing.type: Easing.InOutSine }
    }
    property real materialWidth: width
    function shift(center: real): real {
        return width > 0 ? (center / width - 0.5) * (materialWidth - width) : 0;
    }
    required property var profile
    readonly property var items: [
        { id: "bot", label: "Arlo" },
        { id: "spaces", label: "Spaces" },
        { id: "people", label: "People" },
        { id: "tools", label: "Tools" },
        { id: "files", label: "Files" },
        { id: "settings", label: "Settings" },
        { id: "bin", label: "Bin" }
    ]

    required property point cursor
    // Escape can restore keyboard focus to Tools. A subsequent pointer
    // gesture takes over the name cue without moving keyboard focus.
    property bool keyboardCue: false
    // Opening the composer changes the layer's input mask. Wayland can
    // synthesize a leave and re-entry at the same point as it closes.
    property point activatedAt: Qt.point(-1, -1)
    readonly property bool stationary: activatedAt.x >= 0
    onCursorChanged: {
        keyboardCue = false;
        if (stationary && enabled && (cursor.x !== -1 || cursor.y !== -1)
                && (Math.abs(cursor.x - activatedAt.x) > 1
                    || (cursor.y >= 0 && cursor.y < height && Math.abs(cursor.y - activatedAt.y) > 1)))
            activatedAt = Qt.point(-1, -1);
    }
    readonly property var arloMotion: buttons.count === items.length ? buttons.itemAt(0)?.motion ?? null : null
    readonly property var toolsMotion: buttons.count === items.length ? buttons.itemAt(3)?.motion ?? null : null
    readonly property var settingsMotion: buttons.count === items.length ? buttons.itemAt(5)?.motion ?? null : null
    objectName: "mainDock"
    implicitWidth: profile.width
    implicitHeight: dockState.profile

    property int keyboardIndex: -1
    signal keyboardMoved(int index)
    function navigate(event): void {
        if (keyboardIndex < 0) return;
        switch (event.key) {
        case Qt.Key_Left: case Qt.Key_Backtab: keyboardMoved((keyboardIndex + buttons.count - 1) % buttons.count); break;
        case Qt.Key_Right: case Qt.Key_Tab: keyboardMoved((keyboardIndex + 1) % buttons.count); break;
        case Qt.Key_Enter: case Qt.Key_Return: case Qt.Key_Space:
            if (!event.isAutoRepeat) buttons.itemAt(keyboardIndex)?.click();
            break;
        }
    }

    function focusPrimary(index: int): void { buttons.itemAt(index)?.forceActiveFocus(Qt.TabFocusReason); }

    function focusSpaces(reason: int): void {
        buttons.itemAt(1).forceActiveFocus(reason);
    }

    function focusTools(reason: int): void { buttons.itemAt(3).forceActiveFocus(reason); }

    Item {
        id: tooltips
        visible: dock.enabled
        z: 1
        width: parent.width
        anchors.bottom: parent.top
        anchors.bottomMargin: 8
    }

    Repeater {
        model: 2

        DockDivider {
            id: divider
            artOffset: dock.shift(divider.centerX)
            required property int index
            objectName: "main-divider-" + index
            opacity: index === 0 ? 1 : dock.otherOpacity
            dockState: dock.dockState
            centerX: dock.profile.dividers[index]
            source: "assets/" + dock.profile.divider
        }
    }

    Repeater {
        id: buttons
        model: dock.items

        DockButton {
            id: button
            required property int index
            required property var modelData
            readonly property var box: dock.profile.icons[index]
            readonly property var spec: !dock.dockState.continuousDock ? null
                : modelData.id === "bot" ? MotionAssets.arlo
                : modelData.id === "tools" ? MotionAssets.tools
                : modelData.id === "settings" ? MotionAssets.settings : null
            readonly property var motion: player.item
            readonly property bool isBin: modelData.id === "bin"

            // Divide inter-icon gaps evenly, reserving each divider's drag target.
            readonly property var nextBox: dock.profile.icons[index + 1]
            readonly property var previousBox: dock.profile.icons[index - 1]
            readonly property real end: !nextBox ? dock.width
                : index === 0 ? dock.profile.dividers[0] - 6
                : index === dock.items.length - 2 ? dock.profile.dividers[1] - 6
                : Math.round((box[0] + box[2] + nextBox[0]) / 2)
            x: !previousBox ? 0 : index === 1 ? dock.profile.dividers[0] + 6
                : index === dock.items.length - 1 ? dock.profile.dividers[1] + 6
                : Math.round((previousBox[0] + previousBox[2] + box[0]) / 2)
            width: end - x
            height: dock.height
            objectName: modelData.id
            opacity: index === 0 ? 1 : dock.otherOpacity
            readonly property string unavailable: {
                const state = dock.dockState;
                if (modelData.id === "bot" && state.arlo && !state.arlo.personal) return state.arloUnavailable;
                if (modelData.id === "tools" && !state.personalTools)
                    return qsTr("Switch to Home to open Tools");
                if (modelData.id === "files" && !state.canBrowseFiles) return qsTr("Choose a Space to open Files");
                if (modelData.id === "people" && !state.navigation.inside) return qsTr("Choose a Space to see people");
                return "";
            }
            readonly property bool blocked: unavailable.length > 0
            label: blocked ? unavailable : modelData.label
            notice: blocked && feedback.running ? label : ""
            Timer { id: feedback; interval: 2500 }
            description: isBin ? (dock.dockState.binFull ? "Full" : "Empty") : ""
            tooltipFont: dock.tooltipFont
            tooltipLayer: tooltips
            onVisualFocusChanged: if (visualFocus) dock.keyboardCue = true
            tooltipVisible: !!notice || (dock.keyboardIndex >= 0 ? index === dock.keyboardIndex : dock.dockState.continuousDock
                ? (dock.keyboardCue ? visualFocus : hovered) : hovered || visualFocus)

            onMoveFocus: step => buttons.itemAt((index + step + buttons.count) % buttons.count)
                .forceActiveFocus(step > 0 ? Qt.TabFocusReason : Qt.BacktabFocusReason)
            onClicked: {
                // The latest hover sample can lag the press by a few pixels
                // when KWin coalesces motion. Anchor to the actual click.
                const point = !motion ? null : hovered && !visualFocus
                    ? Qt.point(x + pressX, y + pressY)
                    : motion.hovered ? Qt.point(dock.cursor.x, dock.cursor.y) : null;
                if (blocked) feedback.restart();
                else dock.dockState.activate(modelData.id);
                if (point) dock.activatedAt = point;
                // Settings keeps Main visible behind its menu.
                if (motion?.eligible) motion.release();
            }

            background: Item { visible: false }

            contentItem: Item {
                transform: Translate { x: dock.shift(button.x + button.width / 2) }
                Image {
                    id: artwork
                    objectName: button.objectName + "-artwork"
                    x: button.box[0] - button.x
                    y: button.box[1]
                    width: button.box[2]
                    height: width
                    fillMode: Image.PreserveAspectFit
                    source: "assets/" + (button.isBin ? "bin-full" : button.modelData.id) + ".png"
                    visible: (!button.isBin || dock.dockState.binFull) && !player.item?.available
                    scale: button.hovered && !player.active ? 0.96 : 1
                    mipmap: true
                    Behavior on scale { NumberAnimation { duration: 100; easing.type: Easing.InOutQuad } }
                }

                Loader {
                    id: player
                    anchors.fill: artwork
                    active: !!button.spec
                    sourceComponent: MotionIcon {
                        id: animation
                        objectName: button.objectName + "-motion"
                        spec: button.spec
                        dwellMs: 150
                        entryStepMs: button.modelData.id === "settings" ? 250 / last : spec.stepMs
                        returnStepMs: button.modelData.id === "settings" ? 200 / last : spec.exitStepMs
                        hovered: !dock.stationary && dock.cursor.x >= button.x && dock.cursor.x < button.x + button.width
                            && dock.cursor.y >= 0 && dock.cursor.y < button.height
                        presentation: !button.visible || !button.Window.window?.visible || button.blocked
                            ? MotionIcon.Hidden : dock.enabled ? MotionIcon.Interactive
                            : dock.opacity > 0 && button.opacity > 0 ? MotionIcon.Outgoing : MotionIcon.Hidden
                        reduced: dock.dockState.reducedMotion
                        Connections {
                            target: dock.dockState.navigation
                            function onEntered(spaceId: string): void { animation.cancel(); }
                        }
                    }
                }

                // Keep both Bin textures ready and switch visibility in the same slot.
                Image {
                    objectName: button.isBin ? "bin-empty-artwork" : ""
                    anchors.fill: artwork
                    source: button.isBin ? "assets/bin-empty.png" : ""
                    visible: button.isBin && !dock.dockState.binFull
                    fillMode: Image.PreserveAspectFit
                    scale: artwork.scale
                    mipmap: true
                }
            }
        }
    }
}
