import QtQuick
import "DockProfiles.js" as DockProfiles

Item {
    id: view

    required property DockState dockState
    // The login maps a temporary keyboard surface. Unmapping it restores
    // the previous KWin client without moving or remapping the dock.
    property Item composerLayer: null
    property string tooltipFont: "Inter Tight"
    property int edgeInset: 8
    readonly property var profile: DockProfiles.atHeight(dockState.profile)
    readonly property Item currentDock: dockState.arloOpen ? commandInput : dockState.spacesOpen ? spaces : dockState.toolsOpen ? tools : main
    readonly property alias returnTarget: returnArea
    readonly property alias glassTarget: glass
    readonly property alias arloMotion: main.arloMotion
    readonly property alias toolsMotionIcon: main.toolsMotion
    readonly property alias settingsMotion: main.settingsMotion
    readonly property bool editingTools: tools.editing
    readonly property bool animateLevels: dockState.continuousDock && !dockState.reducedMotion && !dockState.arloOpen
    // Incoming and outgoing rows share one glass surface. Only pixels move.
    // Button geometry and the bottom return band stay fixed throughout.
    property real toolsMix: dockState.toolsOpen ? 1 : 0
    // A window can add or remove a temporary entry during a reversal.
    // Animate count independently so a resize still follows the divider.
    property real presentedCount: tools.slots
    Behavior on presentedCount {
        enabled: view.animateLevels && view.toolsMix > 0 && !tools.editing
        NumberAnimation { duration: 160; easing.type: Easing.OutCubic }
    }
    property real spacesMix: dockState.spacesOpen ? 1 : 0
    readonly property real mainMix: Math.max(0, 1 - toolsMix - spacesMix)
    readonly property bool changing: toolsMotion.running || spacesMotion.running
    Behavior on toolsMix {
        enabled: view.animateLevels
        NumberAnimation { id: toolsMotion; duration: 200; easing.type: Easing.InOutCubic }
    }
    Behavior on spacesMix {
        enabled: view.animateLevels
        NumberAnimation { id: spacesMotion; duration: 200; easing.type: Easing.InOutCubic }
    }
    function strength(mix: real): real { return Math.min(1, Math.max(0, (mix - 0.32) / 0.58)); }
    // The resting artwork defines a fixed boundary. Hover lift must never
    // move the hit region or expose an application under the pointer.
    readonly property int returnHeight: dockState.subDockOpen
        ? edgeInset + (dockState.toolsOpen ? tools.height - tools.hitHeight : spaces.height - spaces.hitHeight) : 0
    implicitWidth: Math.max(main.implicitWidth, spaces.implicitWidth, tools.implicitWidth)
    readonly property Item activityTarget: activity.visible ? activity : null
    property real availableHeight: 480
    readonly property alias conversation: commandInput.conversation
    readonly property Item requestTarget: commandInput.requestTarget
    readonly property Item replyTarget: commandInput.replyTarget
    readonly property real contentHeight: activity.visible ? currentDock.height + activity.height + 12
        : commandInput.visible ? commandInput.stackHeight : currentDock.height
    implicitHeight: Math.max(120 + edgeInset, contentHeight + edgeInset + 18)
    property bool unobstructed: false
    // Only reconstruct the shell's own wallpaper. Never sample other clients.
    readonly property Item backdrop: home.status === Image.Ready && home.source.toString() ? home : null
    Image {
        id: home
        visible: false
        width: view.width; height: view.availableHeight + 48
        source: view.unobstructed && view.dockState.arloOpen ? view.dockState.navigation.activeSpace.wallpaper : ""
        sourceClipRect: view.dockState.navigation.activeSpace.viewport
        fillMode: Image.PreserveAspectCrop
        mipmap: true
    }

    property int stepIndex: -1
    readonly property bool stepping: stepIndex >= 0
    readonly property string stepId: main.items[stepIndex]?.id ?? ""
    function finishStep(): void {
        stepIndex = -1;
        dockState.spacesOpen = dockState.toolsOpen = false;
        if (dockState.arlo) dockState.arlo.opened = false;
        view.forceActiveFocus(Qt.OtherFocusReason);
    }
    function focusMain(): void {
        if (tools.editing || !dockState.personalTools || dockState.managerMode || dockState.quickOpen) return;
        if (dockState.continuousDock && dockState.toolsOpen) {
            dockState.toolsNavigating = true;
            tools.focusFirst();
            return;
        }
        finishStep();
        stepIndex = main.items.findIndex(item => item.id === "tools");
        Qt.callLater(() => { if (stepping) main.focusPrimary(stepIndex); });
    }
    function step(direction: int): void {
        if (tools.editing || !dockState.personalTools || dockState.managerMode || dockState.quickOpen) return;
        const count = main.items.length;
        const index = stepping ? (stepIndex + direction + count) % count : direction > 0 ? 0 : count - 1;
        stepIndex = index;
        dockState.spacesOpen = dockState.toolsOpen = false;
        if (dockState.arlo) dockState.arlo.opened = false;
        const id = main.items[index].id;
        // Only transient sub-docks open on traversal. Never click Bin or
        // dispatch an app, menu action or workspace selection by stepping.
        if (["bot","tools","spaces"].includes(id)) dockState.activate(id);
        else Qt.callLater(() => { if (stepIndex === index) main.focusPrimary(index); });
    }
    Connections {
        target: view.dockState
        function onToolsNavigatingChanged(): void {
            if (view.dockState.continuousDock && !view.dockState.toolsNavigating) {
                tools.keyboardItem = "";
                if (view.stepId === "tools") view.stepIndex = -1;
                if (view.dockState.toolsOpen) view.forceActiveFocus(Qt.OtherFocusReason);
            }
        }
        function onToolsOpenChanged(): void {
            if (view.dockState.toolsOpen) Qt.callLater(() => {
                if (view.dockState.toolsNavigating) tools.focusFirst();
            });
        }
        function onArloOpenChanged(): void {
            if (view.stepId === "bot" && !view.dockState.arloOpen) view.stepIndex = -1;
        }
        function onSubDockOpenChanged(): void {
            if (!view.dockState.subDockOpen && ["spaces","tools"].includes(view.stepId)) view.stepIndex = -1;
        }
        function onPersonalToolsChanged(): void {
            if (view.stepping && !view.dockState.personalTools) view.finishStep();
        }
    }
    Shortcut {
        sequence: "Escape"
        enabled: view.stepping && !tools.editing
        onActivated: view.finishStep()
    }
    function focusSpaces(reason: int): void { main.focusSpaces(reason); }

    function toolsKey(event): void {
        if (!dockState.toolsOpen) {
            if (stepping) {
                if (event.key === Qt.Key_Escape) finishStep();
                else main.navigate(event);
            }
            return;
        }
        if (event.key === Qt.Key_Escape) {
            if (tools.editing) tools.cancel();
            else closeSpaces(Qt.BacktabFocusReason);
        } else if (!tools.editing && event.matches(StandardKey.Undo)) {
            if (tools.editor && dockState.arlo?.pinUndo) tools.editor.undo();
        } else if (!tools.editing) tools.navigate(event);
    }

    function closeSpaces(reason: int): void {
        if (stepping) { finishStep(); return; }
        if (dockState.toolsOpen) {
            dockState.toolsOpen = false;
            if (!composerLayer) main.focusTools(reason);
            return;
        }
        if (!dockState.spacesOpen)
            return;

        dockState.spacesOpen = false;
        main.focusSpaces(reason);
    }

    Shortcut {
        sequence: "Escape"
        enabled: !view.stepping && view.dockState.subDockOpen && !tools.editing
        onActivated: view.closeSpaces(Qt.BacktabFocusReason)
    }

    DockSurface {
        id: glass
        width: view.changing && !view.dockState.arloOpen
            ? Math.round(main.width * view.mainMix + tools.width * view.toolsMix + spaces.width * view.spacesMix)
            : view.currentDock.width
        height: view.currentDock.height
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: parent.bottom
        anchors.bottomMargin: view.edgeInset
        backdrop: view.backdrop
        bottomOffset: view.edgeInset
        // On pale wallpaper, ease the glass towards the message tint's
        // density without remapping the dock or changing its outline.
        readonly property var dockPaint: view.dockState.materials?.paint("dock") ?? null
        readonly property var arloPaint: view.dockState.materials?.paint("arlo") ?? null
        material: !dockPaint || !arloPaint || main.composerMix === 0 ? dockPaint
            : Object.assign({}, dockPaint, {opacity: dockPaint.opacity
                + Math.max(0, arloPaint.opacity - dockPaint.opacity) * main.composerMix})
        tint: view.dockState.materials ? "#323232" : view.profile.tint
        outline: view.profile.outline
        shadowColor: view.profile.shadow
    }

    ArloInput {
        id: commandInput
        parent: view.composerLayer ?? view
        z: view.composerLayer ? 1 : 0
        dockState: view.dockState
        profile: view.profile
        family: dockState.arloFamily
        backdrop: view.backdrop
        inset: view.edgeInset
        availableHeight: view.availableHeight
        width: Math.min(implicitWidth, view.width - 16)
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: parent.bottom
        anchors.bottomMargin: view.edgeInset
        visible: view.dockState.arloOpen
        // Type immediately, but reveal the letters only once the other
        // artwork has cleared the text column.
        opacity: Math.max(0, 2 * main.composerMix - 1)
    }
    ArloActivity {
        id: activity
        parent: view.composerLayer ?? view
        z: view.composerLayer ? 1 : 0
        controller: view.dockState.arlo
        family: commandInput.family
        maximumListHeight: Math.max(42, Math.min(250, view.availableHeight - view.currentDock.height - 168))
        visible: commandInput.visible && commandInput.historyOpen
        width: commandInput.width
        anchors.horizontalCenter: commandInput.horizontalCenter
        anchors.bottom: commandInput.top
        anchors.bottomMargin: 12
        onClosed: {
            commandInput.historyOpen = false;
            commandInput.focusInput();
        }
    }
    Shortcut {
        sequence: "Escape"
        enabled: !view.composerLayer && view.dockState.arloOpen && !view.stepping
        onActivated: view.dockState.arlo.opened = false
    }

    // Track pointer location independently of which row currently accepts
    // clicks. Re-enabling Main under a stationary pointer isn't a fresh entry.
    HoverHandler {
        id: pointer
        enabled: view.dockState.continuousDock
        blocking: false
    }

    MainDock {
        id: main
        keyboardIndex: view.composerLayer && enabled ? view.stepIndex : -1
        onKeyboardMoved: index => view.stepIndex = index
        cursor: pointer.hovered ? Qt.point(pointer.point.position.x - x, pointer.point.position.y - y)
            : Qt.point(-1, -1)
        materialWidth: view.changing ? glass.width : width

        dockState: view.dockState
        profile: view.profile
        tooltipFont: view.tooltipFont
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: parent.bottom
        anchors.bottomMargin: view.edgeInset
        visible: enabled || opacity > 0
        enabled: !view.dockState.arloOpen && !view.dockState.subDockOpen
        opacity: view.spacesMix > 0 ? view.strength(view.mainMix) : view.mainMix
    }

    SpacesDock {
        id: spaces

        dockState: view.dockState
        tooltipFont: view.tooltipFont
        returnHovered: returnArea.containsMouse
        width: Math.min(implicitWidth, parent.width - 16)
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: parent.bottom
        anchors.bottomMargin: view.edgeInset
        enabled: view.dockState.spacesOpen
        visible: enabled || opacity > 0
        opacity: view.strength(view.spacesMix)
    }

    ToolsDock {
        id: tools
        z: editing ? 2 : 0
        materialWidth: view.changing ? glass.width : width
        dockState: view.dockState
        tooltipFont: view.tooltipFont
        returnHovered: enabled && !editing && returnArea.containsMouse
        width: Math.min(DockProfiles.rowWidth(view.profile, view.presentedCount), parent.width - 16)
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: parent.bottom
        anchors.bottomMargin: view.edgeInset
        enabled: view.dockState.toolsOpen
        visible: enabled || opacity > 0
        opacity: view.spacesMix > 0 ? view.strength(view.toolsMix) : view.toolsMix
    }

    DockEnds {
        dockState: view.dockState
        width: view.dockState.arloOpen ? main.width : glass.width
        height: main.height
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: main.bottom
        visible: opacity > 0
        enabled: !view.dockState.spacesOpen && !view.dockState.arloOpen
        opacity: view.strength(1 - view.spacesMix)
        trailingOpacity: main.otherOpacity
        inset: tools.row.inset * view.toolsMix
        binHovered: tools.enabled ? tools.binHovered : main.binHovered
        lifted: tools.returnHovered
        removing: tools.removing
    }

    // Consume any secondary press while the old row is dominant. The explicit
    // return band above this guard can reverse the motion on the very next frame.
    MouseArea {
        anchors.fill: glass
        visible: pressed || (view.changing && view.currentDock.opacity < 0.5)
        acceptedButtons: Qt.AllButtons
        preventStealing: true
    }

    Shortcut {
        sequence: "Ctrl+Z"
        enabled: view.dockState.toolsOpen && tools.Window.active && !tools.editing
            && !!tools.editor && !!view.dockState.arlo?.pinUndo
        onActivated: tools.editor.undo()
    }
    MouseArea {
        id: returnArea

        objectName: "spacesReturn"
        z: 10
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        height: view.returnHeight
        preventStealing: true
        hoverEnabled: true
        visible: view.dockState.subDockOpen && !tools.editing

        onClicked: view.closeSpaces(Qt.MouseFocusReason)
    }

    Connections {
        target: view.dockState

        function onSpacesOpenChanged(): void {
            if (view.dockState.spacesOpen) {
                if (view.dockState.arlo) view.dockState.arlo.opened = false;
                spaces.focusSelection(Qt.OtherFocusReason);
            }
        }
    }
}
