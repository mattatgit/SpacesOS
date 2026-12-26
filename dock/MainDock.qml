import QtQuick
import "MotionAssets.js" as MotionAssets

Item {
    id: dock

    required property DockState dockState
    required property string tooltipFont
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

    readonly property var arloMotion: buttons.count === items.length ? buttons.itemAt(0)?.motion ?? null : null
    readonly property var settingsMotion: buttons.count === items.length ? buttons.itemAt(5)?.motion ?? null : null
    objectName: "mainDock"
    implicitWidth: profile.width
    implicitHeight: dockState.profile

    function focusPrimary(index: int): void { buttons.itemAt(index)?.forceActiveFocus(Qt.TabFocusReason); }

    function focusSpaces(reason: int): void {
        buttons.itemAt(1).forceActiveFocus(reason);
    }

    function focusTools(reason: int): void { buttons.itemAt(3).forceActiveFocus(reason); }

    Item {
        id: tooltips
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
            readonly property bool bot: modelData.id === "bot"
            readonly property bool settings: modelData.id === "settings"
            readonly property string mode: dock.dockState.iconMode
            readonly property bool rendered: (bot && (mode === "B" || mode === "C"))
                || (settings && mode === "C")
            readonly property bool procedural: settings && (mode === "B" || (!mode && dock.dockState.settingsStudy))
            readonly property var motion: study.item
            readonly property bool eligible: enabled && visible && !blocked && !!Window.window?.visible
            onEligibleChanged: if (procedural && !eligible) motion?.cancel()
            Connections {
                target: dock.dockState.navigation
                function onEntered(spaceId: string): void { button.motion?.cancel(); }
            }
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

            onMoveFocus: step => buttons.itemAt((index + step + buttons.count) % buttons.count)
                .forceActiveFocus(step > 0 ? Qt.TabFocusReason : Qt.BacktabFocusReason)
            onClicked: {
                motion?.cancel();
                if (blocked) feedback.restart();
                else dock.dockState.activate(modelData.id);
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
                    visible: (!button.isBin || dock.dockState.binFull)
                        && !(button.rendered && button.motion?.available)
                    scale: button.hovered && !study.active && !dock.dockState.reducedMotion
                        && !(button.mode && (button.bot || button.settings)) ? 0.96 : 1
                    mipmap: true
                    Behavior on scale { NumberAnimation { duration: 100; easing.type: Easing.InOutQuad } }
                }

                Loader {
                    id: study
                    anchors.fill: artwork
                    active: button.rendered || (button.procedural && artwork.status === Image.Ready)
                    sourceComponent: button.rendered ? renderedIcon : button.procedural ? switches : null
                }
                Component {
                    id: renderedIcon
                    MotionIcon {
                        objectName: button.objectName + "-motion"
                        spec: button.bot ? MotionAssets.arlo : MotionAssets.settings
                        hovered: button.hovered
                        eligible: button.eligible
                        reduced: dock.dockState.reducedMotion
                    }
                }
                Component {
                    id: switches
                    SettingsMotion {
                        original: artwork
                        hovered: button.hovered && button.eligible
                        reduced: dock.dockState.reducedMotion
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
