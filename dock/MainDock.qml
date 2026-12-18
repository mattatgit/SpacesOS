import QtQuick

Item {
    id: dock

    required property DockState dockState
    required property string tooltipFont
    required property var profile
    readonly property var baseItems: [
        { id: "bot", label: "Arlo" },
        { id: "spaces", label: "Spaces" },
        { id: "people", label: "People" },
        { id: "tools", label: "Tools" },
        { id: "files", label: "Files" },
        { id: "settings", label: "Settings" },
        { id: "bin", label: "Bin" }
    ]
    readonly property var items: dockState.inkpad
        ? baseItems.slice(0, 4).concat([{ id: "inkpad", label: "Inkpad", icon: dockState.inkpad.icon }], baseItems.slice(4))
        : baseItems

    objectName: "mainDock"
    implicitWidth: profile.width
    implicitHeight: dockState.profile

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
            readonly property var box: dock.profile.icons[index] ?? [0, 0, 0]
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
                if (modelData.id === "tools" && !state.applications.length)
                    return state.personalTools ? qsTr("No tools available") : qsTr("Switch to Home to open Tools");
                if (modelData.id === "files" && !state.personalTools) return qsTr("Switch to Home to open Files");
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
                if (blocked) feedback.restart();
                else dock.dockState.activate(modelData.id);
            }

            background: Rectangle {
                x: button.box[0] - button.x
                y: button.box[1]
                width: button.box[2]
                height: width
                radius: width / 2
                color: "transparent"
                border.color: "#ccffffff"
                visible: button.visualFocus
            }

            contentItem: Item {
                DockIndicator {
                    objectName: button.objectName + "-indicator"
                    x: artwork.x + (artwork.width - width) / 2
                    dockHeight: dock.height
                    visible: dock.dockState.hasWindow(button.modelData.id === "files" ? "org.gnome.Nautilus"
                        : button.modelData.id === "inkpad" ? dock.dockState.inkpad?.id ?? "" : "")
                }
                Image {
                    id: artwork
                    objectName: button.objectName + "-artwork"
                    x: button.box[0] - button.x
                    y: button.box[1]
                    width: button.box[2]
                    height: width
                    fillMode: Image.PreserveAspectFit
                    source: button.modelData.icon || "assets/" + (button.isBin ? "bin-full" : button.modelData.id) + ".png"
                    sourceSize: button.modelData.id === "inkpad" ? Qt.size(96, 96) : Qt.size(-1, -1)
                    visible: !button.isBin || dock.dockState.binFull
                    scale: button.hovered ? 0.96 : 1
                    mipmap: true
                    Behavior on scale { NumberAnimation { duration: 100; easing.type: Easing.InOutQuad } }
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
