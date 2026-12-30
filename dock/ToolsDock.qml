import QtQuick
import "DockProfiles.js" as Profiles

Item {
    id: dock
    required property DockState dockState
    required property string tooltipFont
    property real materialWidth: width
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
    readonly property bool removing: overRow && !external && !dragged.temporary
        && pointer.x >= row.dividers[1] + 6 && pointer.x <= width
    readonly property int destination: {
        if (!overRow || pointer.x < row.dividers[0] || pointer.x > row.dividers[1]) return -1;
        const limit = Math.min(slots, savedCount + 1);
        for (let i = 0; i < limit; ++i)
            if (pointer.x < pinBoundary(i + 1) || (i === slots - 1 && pointer.x <= row.dividers[1])) return i;
        return -1;
    }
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
    function position(i: int): int {
        if (i === -1) return 0;
        if (i === pinCount) return slots + 1;
        if (destination < 0 || i === sourceIndex) return i + 1;
        const compact = i - (sourceIndex >= 0 && i > sourceIndex ? 1 : 0);
        return compact + (compact >= destination ? 2 : 1);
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
    readonly property var profile: Profiles.atHeight(dockState.profile)
    required property real maximumWidth
    property bool animateSlots: false
    property var layoutIds: []
    property var movingRow: null
    property real progress: 1
    onProgressChanged: if (movement.running)
        movingRow = Profiles.interpolateRow(movement.startRow, targetRow, progress)
    readonly property int layoutCount: editing ? slots : layoutIds.length
    readonly property var targetRow: Profiles.row(profile, layoutCount, maximumWidth)
    readonly property var row: movingRow ?? targetRow
    width: row.width
    function settle(): void {
        movement.stop();
        movingRow = null;
        movement.startRow = null;
    }
    function arrange(): void {
        const ids = dockState.applications.map(app => app.id);
        if (ids.length === layoutIds.length && ids.every((id, i) => layoutIds[i] === id)) return;
        // Capture the last displayed frame even if the previous move was interrupted.
        const start = animateSlots && ids.length !== layoutIds.length
            ? Profiles.origins(row, layoutIds, ids) : null;
        movement.stop();
        // Publish the old positions under their new IDs before changing the
        // target width. Even widthChanged observers see a continuous path.
        movingRow = start;
        movement.startRow = start;
        layoutIds = ids;
        if (start) movement.start();
    }
    NumberAnimation {
        id: movement
        property var startRow: null
        target: dock; property: "progress"; from: 0; to: 1
        duration: 160; easing.type: Easing.OutCubic
        onFinished: dock.settle()
    }
    onAnimateSlotsChanged: if (!animateSlots) settle()
    onProfileChanged: if (movingRow) settle()
    readonly property int hitHeight: Math.ceil(height * 52 / 64)
    readonly property int pinCount: dockState.applications.length
    readonly property bool binHovered: buttons.count > 0 && !!buttons.itemAt(buttons.count - 1)?.hovered
    readonly property real slotWidth: (row.dividers[1] - row.dividers[0] - 12) / Math.max(1, slots)
    implicitWidth: Profiles.rowWidth(profile, slots)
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
        .concat(dockState.applications, [{name: qsTr("Bin"), icon: ""}])
    onEntriesChanged: {
        arrange();
        Qt.callLater(restoreSelection);
    }
    function pinBoundary(index: int): real {
        return index >= slots ? row.dividers[1] - 6 : Profiles.bounds(row, index + 1)[0];
    }

    Item { id: tips; z: 1; width: parent.width; anchors.bottom: parent.top; anchors.bottomMargin: 8 }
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
            readonly property int slot: dock.position(index - 1)
            readonly property var box: dock.row.icons[slot] ?? [0,0,0]
            readonly property var bounds: Profiles.bounds(dock.row, Math.min(slot, dock.row.icons.length - 1))
            x: bounds[0]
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
            width: bounds[1] - bounds[0]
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
                // Don't paint a running bar on its own while a new slot is still closed.
                visible: button.box[2] > 0
                // A wider Main tray must not pull the middle apps past
                // their Tools endpoints during a simultaneous reversal.
                transform: Translate {
                    x: Profiles.shift(dock.row, button.slot, !button.index || button.bin
                        ? dock.materialWidth : Math.min(dock.width, dock.materialWidth))
                }
                DockIndicator {
                    objectName: button.objectName + "-indicator"
                    x: artwork.x + (artwork.width - width) / 2
                    dockHeight: dock.height
                    app: button.modelData.id ?? ""
                    running: !!app && dock.dockState.runningMark(app)
                    pending: !!app && dock.dockState.launches.pending(app)
                    reducedMotion: dock.dockState.reducedMotion
                    presented: dock.opacity > 0 && button.opacity > 0 && !!dock.Window.window?.visible
                }
                Image {
                    id: artwork
                    objectName: "tool-art-" + button.index
                    x: button.box[0] - button.bounds[0]
                    y: button.box[1]
                    width: button.box[2]; height: width
                    source: button.modelData.icon
                    sourceSize: Qt.size(128, 128)
                    fillMode: Image.PreserveAspectFit
                    mipmap: true
                    transform: Translate {
                        y: dock.returnHovered ? -4 : 0
                        Behavior on y { enabled: !dock.dockState.reducedMotion; NumberAnimation { duration: 100 } }
                    }
                    scale: button.hovered && !dock.editing ? 0.96 : 1
                    Behavior on scale { enabled: !dock.dockState.reducedMotion; NumberAnimation { duration: 100 } }
                }
            }
        }
    }
    readonly property var dropBox: row.icons[Math.max(0, destination) + 1] ?? profile.icons[1]
    Rectangle {
        visible: dock.destination >= 0
        x: dock.dropBox[0]; y: dock.dropBox[1]
        width: dock.dropBox[2]; height: width; radius: width / 5
        color: "#22000000"; border.color: "#80ffffff"
    }
    Image {
        visible: dock.editing
        z: 3
        x: Math.max(-dock.x, Math.min(dock.parent.width - dock.x - width, dock.pointer.x - width / 2))
        y: Math.max(-dock.y, Math.min(dock.parent.height - dock.y - height, dock.pointer.y - height / 2))
        readonly property int slot: dock.destination >= 0 ? dock.destination : Math.max(0, dock.sourceIndex)
        width: dock.row.icons[slot + 1]?.[2] ?? dock.profile.icons[1][2]
        height: width; mipmap: true; sourceSize: Qt.size(128, 128)
        opacity: dock.removing ? 0.45 : 0.86
        source: dock.dragged?.icon ?? ""
        fillMode: Image.PreserveAspectFit
    }
}
