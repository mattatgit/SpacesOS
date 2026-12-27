import QtQuick
import "DockProfiles.js" as Profiles

Item {
    id: dock
    required property DockState dockState
    required property string tooltipFont
    property real materialWidth: width
    function shift(center: real): real {
        return width > 0 ? (center / width - 0.5) * (materialWidth - width) : 0;
    }
    required property bool returnHovered
    readonly property var editor: dockState.pinEditor
    property Item owner: null
    property var dragged: null
    property bool external: false
    property string token
    property point pointer
    readonly property bool editing: !!dragged
    readonly property int sourceIndex: editing ? dockState.applications.findIndex(a => a.id === dragged.id) : -1
    readonly property int savedCount: dockState.applications.filter(a => !a.temporary).length
    readonly property int slots: pinCount + (editing && sourceIndex < 0 ? 1 : 0)
    readonly property bool overRow: editing && pointer.y >= 0 && pointer.y < hitHeight
    readonly property bool removing: overRow && !external && !dragged.temporary && pointer.x >= pinBoundary(slots) + gap
        && pointer.x <= width
    readonly property int destination: !overRow || pointer.x < pinBoundary(0) - gap / 2
        || pointer.x > pinBoundary(Math.min(slots, savedCount + 1)) + gap / 2 ? -1
        : Math.max(0, Math.min(savedCount, slots - 1, Math.floor((pointer.x - pinBoundary(0)) / slotWidth)))
    function begin(area, key, app, fromApps) {
        if (!editor?.ready || editor.editToken !== key || !dockState.personalTools) return;
        token = key;
        external = fromApps;
        owner = area;
        dragged = app;
        forceActiveFocus(Qt.MouseFocusReason);
    }
    function track(p): void { pointer = mapFromItem(null, p.x, p.y); }
    function cancel(): void {
        const wasEditing = editing;
        owner = null;
        dragged = null;
        if (wasEditing && visible && !external) focusFirst();
    }
    function drop(): void {
        const index = destination;
        const bin = removing;
        const id = dragged.id;
        const before = dockState.applications.filter(a => !a.temporary && a.id !== id)[index]?.id ?? null;
        cancel();
        if (bin || index >= 0) editor.commit(token, id, bin, before);
    }
    function position(i: int): real {
        if (i === -1) return inset;
        if (i === pinCount) return pinBoundary(slots) + gap;
        if (destination < 0 || i === sourceIndex) return pinBoundary(i);
        const compact = i - (sourceIndex >= 0 && i > sourceIndex ? 1 : 0);
        return pinBoundary(compact + (compact >= destination ? 1 : 0));
    }
    Keys.onEscapePressed: event => {
        event.accepted = editing;
        if (editing) cancel();
    }
    onVisibleChanged: if (!visible) cancel()
    Connections {
        target: dock.editor
        function onEditTokenChanged(): void { dock.cancel(); }
    }
    readonly property real inset: height * 0.094
    readonly property real gap: height * 0.1875
    readonly property real slotWidth: Math.min(height * 0.8125, (width - 2 * (inset + gap)) / (slots + 2))
    readonly property real iconSize: Math.max(1, Math.min(slotWidth - 4, height * 0.625))
    readonly property int hitHeight: Math.ceil((height + iconSize) / 2)
    readonly property int pinCount: dockState.applications.length
    implicitWidth: 2 * (inset + gap) + (slots + 2) * height * 0.8125
    implicitHeight: dockState.profile
    // Keep a stable delegate for Apps and each occupied slot while
    // running marks and the catalogue refresh across the Wayland focus handoff.
    property string keyboardItem: ""
    function focusFirst(): void {
        keyboardItem = "apps-grid";
        buttons.itemAt(0)?.forceActiveFocus(Qt.TabFocusReason);
    }
    function navigate(event): void {
        let current = buttons.itemAt(0);
        for (let i = 0; i < buttons.count; ++i) {
            const item = buttons.itemAt(i);
            if (item?.objectName === keyboardItem) current = item;
        }
        if (!current) return;
        switch (event.key) {
        case Qt.Key_Left: case Qt.Key_Backtab: current.moveFocus(-1); break;
        case Qt.Key_Right: case Qt.Key_Tab: current.moveFocus(1); break;
        case Qt.Key_Enter: case Qt.Key_Return: case Qt.Key_Space:
            if (!event.isAutoRepeat && keyboardItem) current.click();
            break;
        }
    }
    function restoreSelection(): void {
        if (!visible || editing || !keyboardItem) return;
        for (let i = 0; i < buttons.count; ++i) {
            const item = buttons.itemAt(i);
            if (item?.objectName === keyboardItem) {
                item.forceActiveFocus(Qt.TabFocusReason);
                return;
            }
        }
        focusFirst();
    }
    readonly property var entries: [{name: qsTr("Apps"), icon: Qt.resolvedUrl("assets/manager/apps.png")}]
        .concat(dockState.applications, [{name: qsTr("Bin"),
            icon: Qt.resolvedUrl(dockState.binFull ? "assets/bin-full.png" : "assets/bin-empty.png")}])
    onEntriesChanged: Qt.callLater(restoreSelection)
    // Slot geometry is independent of animated button positions.
    function pinBoundary(index: int): real { return inset + gap + (index + 1) * slotWidth; }

    Item { id: tips; z: 1; width: parent.width; anchors.bottom: parent.top; anchors.bottomMargin: 8 }
    Repeater {
        model: 2
        DockDivider {
            id: divider
            artOffset: dock.shift(divider.centerX)
            required property int index
            dockState: dock.dockState
            centerX: index ? dock.pinBoundary(dock.slots) + dock.gap / 2 : dock.pinBoundary(0) - dock.gap / 2
            source: "assets/" + Profiles.atHeight(dock.height).divider
        }
    }
    readonly property var controller: dockState.windowController
    SpacesMenu {
        id: actions
        material: dock.controller ? dock.dockState.materials?.paint("menu", true) ?? null : null
        property var selected: null
        property bool legacy: false
        property var app: null
        property string revision: ""
        width: 190; font.family: dock.tooltipFont; font.pixelSize: 14
        entries: {
            const rows = [[app?.temporary ? qsTr("Keep in Tools") : qsTr("Remove from Tools"), "pin"]];
            if (legacy || selected) rows.unshift([qsTr("Bring to Front"), "front"]);
            if (legacy || selected?.closeable) rows.push([qsTr("Quit"), "quit"]);
            return rows;
        }
        onChosen: choice => {
            if (!app || !dock.dockState.personalTools || !dock.dockState.toolsOpen
                    || (dock.controller && !dock.controller.safe)) return;
            if (choice === "pin") dock.editor.commit(revision, app.id, !app.temporary, null);
            else if (dock.controller) dock.controller.perform(choice, app.id, selected);
            else if (!legacy || !dock.dockState.hasWindow(app.id)) return;
            else if (choice === "quit") dock.dockState.quitRequested(app.id);
            else {
                if (dock.dockState.continuousDock) dock.dockState.yieldTools();
                else dock.dockState.toolsOpen = false;
                if (["chatgpt","org.spacesos.Materials"].includes(app.id)) dock.dockState.applicationRequested(app.id);
                else dock.dockState.runningRequested(app.id);
            }
        }
    }
    Connections {
        target: dock.dockState
        function onApplicationsChanged(): void { if (actions.visible) actions.close(); }
    }
    Repeater {
        id: buttons
        model: dock.entries.length
        DockButton {
            id: button
            required property int index
            readonly property var modelData: dock.entries[index] ?? ({name:"", icon:""})
            onVisualFocusChanged: if (visualFocus) dock.keyboardItem = objectName
            HoverHandler {
                onPointChanged: if (hovered && !dock.editing) dock.keyboardItem = ""
            }
            readonly property bool bin: index === dock.pinCount + 1
            objectName: index === 0 ? "apps-grid" : bin ? "tools-bin" : "launch-" + modelData.id
            x: dock.position(index - 1)
            Behavior on x {
                enabled: dock.editing && !dock.dockState.reducedMotion
                NumberAnimation { duration: 110; easing.type: Easing.OutCubic }
            }
            opacity: dock.editing && index > 0 && index - 1 === dock.sourceIndex ? 0 : 1
            TapHandler {
                acceptedButtons: Qt.RightButton
                enabled: !!dock.editor && dock.dockState.personalTools && !dock.editing && !!button.modelData.id
                    && (!dock.controller || dock.controller.safe)
                onTapped: {
                    actions.app = button.modelData;
                    actions.selected = dock.controller?.target(button.modelData.id) ?? null;
                    actions.legacy = !dock.controller && dock.dockState.hasWindow(button.modelData.id);
                    actions.revision = dock.editor.editToken;
                    actions.popup(button, (button.width - actions.width)/2, -actions.implicitHeight - 6);
                }
            }
            PinPointer {
                enabled: !!dock.editor && button.index > 0 && !button.bin
                targetDock: dock
                entry: button.modelData
                onClicked: if (!moved) button.click()
            }
            width: dock.slotWidth
            height: dock.hitHeight
            label: bin && dock.removing ? qsTr("Remove from Tools") : modelData.name
            notice: bin && dock.removing ? label : ""
            tooltipVisible: dock.editing ? (bin && dock.removing) : !actions.visible && (dock.keyboardItem ? dock.keyboardItem === objectName : hovered)
            tooltipFont: dock.tooltipFont
            tooltipLayer: tips
            onClicked: {
                if (!index) dock.dockState.appsRequested();
                else if (bin) dock.dockState.activate("bin");
                else if (!dock.controller && modelData.temporary && !["chatgpt","org.spacesos.Materials"].includes(modelData.id))
                    dock.dockState.runningRequested(modelData.id);
                else dock.dockState.applicationRequested(modelData.id);
            }
            onMoveFocus: step => {
                const next = buttons.itemAt((index + step + buttons.count) % buttons.count);
                dock.keyboardItem = next.objectName;
                next.forceActiveFocus(step > 0 ? Qt.TabFocusReason : Qt.BacktabFocusReason);
            }
            background: Item {}
            contentItem: Item {
                transform: Translate { x: dock.shift(button.x + button.width / 2) }
                DockIndicator {
                    objectName: button.objectName + "-indicator"
                    anchors.horizontalCenter: parent.horizontalCenter
                    dockHeight: dock.height
                    visible: !!button.modelData.id && dock.dockState.runningMark(button.modelData.id)
                }
                Rectangle {
                    anchors.centerIn: parent
                    anchors.verticalCenterOffset: (dock.height - button.height) / 2 - (dock.returnHovered ? 4 : 0)
                    Behavior on anchors.verticalCenterOffset { enabled: !dock.dockState.reducedMotion; NumberAnimation { duration: 100 } }
                    width: dock.iconSize; height: width; radius: width / 5
                    gradient: Gradient {
                        GradientStop { position: 0; color: button.bin ? "transparent" : "#4df3f3f3" }
                        GradientStop { position: 1; color: button.bin ? "transparent" : "#4dc1c1c1" }
                    }
                    border.color: button.bin && dock.removing ? "#d44937" : "transparent"
                    border.width: dock.removing ? 2 : 1
                    Image {
                        anchors.centerIn: parent
                        width: parent.width * (button.bin ? 0.9 : 0.8); height: width
                        source: button.modelData.icon
                        sourceSize: Qt.size(96, 96)
                        fillMode: Image.PreserveAspectFit; mipmap: true
                        scale: button.hovered ? 0.96 : 1
                        Behavior on scale { NumberAnimation { duration: 100 } }
                    }
                }
            }
        }
    }
    Rectangle {
        visible: dock.destination >= 0 || (dock.editing && !dock.pinCount)
        x: dock.pinBoundary(Math.max(0, dock.destination)) + (dock.slotWidth - width) / 2
        anchors.verticalCenter: parent.verticalCenter
        width: dock.iconSize; height: width; radius: width / 5
        color: "#22000000"; border.color: "#80ffffff"
    }
    Image {
        visible: dock.editing
        z: 3
        x: Math.max(-dock.x, Math.min(dock.parent.width - dock.x - width, dock.pointer.x - width / 2))
        y: Math.max(-dock.y, Math.min(dock.parent.height - dock.y - height, dock.pointer.y - height / 2))
        width: dock.iconSize; height: width; mipmap: true
        opacity: dock.removing ? 0.45 : 0.86
        source: dock.dragged?.icon ?? ""
        fillMode: Image.PreserveAspectFit
    }
}
