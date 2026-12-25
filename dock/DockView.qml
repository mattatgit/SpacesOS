import QtQuick
import "DockProfiles.js" as DockProfiles

Item {
    id: view

    required property DockState dockState
    property string tooltipFont: "Inter Tight"
    property int edgeInset: 8
    readonly property var profile: DockProfiles.atHeight(dockState.profile)
    readonly property Item currentDock: dockState.arloOpen ? commandInput : dockState.spacesOpen ? spaces : dockState.toolsOpen ? tools : main
    readonly property alias returnTarget: returnArea
    // The resting artwork defines a fixed boundary. Hover lift must never
    // move the hit region or expose an application under the pointer.
    readonly property int returnHeight: dockState.subDockOpen
        ? edgeInset + (dockState.toolsOpen ? tools.height - tools.hitHeight : spaces.height - spaces.hitHeight) : 0
    implicitWidth: Math.max(main.implicitWidth, spaces.implicitWidth, tools.implicitWidth)
    readonly property Item activityTarget: activity.visible ? activity : null
    property real availableHeight: 480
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

    function closeSpaces(reason: int): void {
        if (stepping) { finishStep(); return; }
        if (dockState.toolsOpen) {
            dockState.toolsOpen = false;
            main.focusTools(reason);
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
        anchors.fill: view.currentDock
        backdrop: view.backdrop
        bottomOffset: view.edgeInset
        material: view.dockState.materials?.paint(view.dockState.arloOpen ? "arlo" : "dock") ?? null
        tint: view.dockState.materials ? "#323232" : view.profile.tint
        outline: view.profile.outline
        shadowColor: view.profile.shadow
    }

    ArloInput {
        id: commandInput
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
        onVisibleChanged: if (visible && !dockState.reducedMotion) arrive.restart()
        NumberAnimation { id: arrive; target: commandInput; property: "opacity"; from: 0; to: 1; duration: 160; easing.type: Easing.OutCubic }
    }
    ArloActivity {
        id: activity
        controller: view.dockState.arlo
        family: commandInput.family
        maximumListHeight: Math.max(42, Math.min(250, view.availableHeight - view.currentDock.height - 168))
        visible: commandInput.visible && commandInput.historyOpen
        width: commandInput.width
        anchors.horizontalCenter: view.currentDock.horizontalCenter
        anchors.bottom: view.currentDock.top
        anchors.bottomMargin: 12
        onClosed: {
            commandInput.historyOpen = false;
            commandInput.focusInput();
        }
    }
    Shortcut {
        sequence: "Escape"
        enabled: view.dockState.arloOpen && !view.stepping
        onActivated: view.dockState.arlo.opened = false
    }

    MainDock {
        id: main

        dockState: view.dockState
        profile: view.profile
        tooltipFont: view.tooltipFont
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: parent.bottom
        anchors.bottomMargin: view.edgeInset
        visible: !view.dockState.subDockOpen && (!view.dockState.arloOpen || opacity > 0)
        enabled: !view.dockState.arloOpen
        opacity: view.dockState.arloOpen ? 0 : 1
        Behavior on opacity {
            enabled: !view.dockState.reducedMotion
            NumberAnimation { duration: 125; easing.type: Easing.OutCubic }
        }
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
        visible: view.dockState.spacesOpen
    }

    ToolsDock {
        id: tools
        dockState: view.dockState
        tooltipFont: view.tooltipFont
        returnHovered: !editing && returnArea.containsMouse
        width: Math.min(implicitWidth, parent.width - 16)
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: parent.bottom
        anchors.bottomMargin: view.edgeInset
        visible: view.dockState.toolsOpen
        onVisibleChanged: if (visible) focusFirst()
    }

    Shortcut {
        sequence: "Ctrl+Z"
        enabled: tools.visible && tools.Window.active && !tools.editing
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
