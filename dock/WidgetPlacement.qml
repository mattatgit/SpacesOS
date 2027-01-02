import QtQuick

// The stored cell is a preference. A smaller work area only constrains the
// displayed cell until the next deliberate move. Overlays never enter this grid.
QtObject {
    id: slot
    property var board: null
    required property var settings
    required property string spaceId
    required property string widgetId
    required property rect area
    readonly property int size: 160
    readonly property int gap: 24
    readonly property int stride: size + gap
    readonly property int columns: capacity(area.width)
    readonly property int rows: capacity(area.height)
    readonly property int spanX: board?.span(widgetId).width ?? 1
    readonly property int spanY: board?.span(widgetId).height ?? 1
    readonly property int tileWidth: stride * spanX - gap
    readonly property int tileHeight: stride * spanY - gap
    readonly property bool fits: columns > 0 && rows > 0
    readonly property point origin: Qt.point(area.x + inset(area.width), area.y + inset(area.height))
    readonly property string key: spaceId ? "widgets/" + spaceId + "/" + widgetId : ""
    property var stored: null
    readonly property var saved: settings ? stored : board?.saved(widgetId) ?? null
    readonly property bool added: settings ? !!saved?.visible : !!board?.placed(widgetId)
    readonly property bool mapped: added && fits && (!board || !!board.layout[widgetId])
    readonly property point cell: board?.layout[widgetId] ?? constrain(saved?.column ?? 0, saved?.row ?? 0)
    readonly property point position: at(cell)
    property bool dragging: false
    property bool keyboard: false
    readonly property bool editing: dragging || keyboard
    property bool onGrid: true
    readonly property bool accepted: editing && onGrid && fits && (!board || board.accepts(widgetId, pending))
    property point pointer
    property point pending
    readonly property point destination: accepted ? at(pending) : position
    readonly property point face: dragging ? pointer : destination

    // Measure both sides against the actual reserved cells, not just the
    // output edges. If neither fits, the grid gap and the inner padding
    // together still fit a compact control strip without shifting any card.
    function headerSpace() {
        let above = position.y - area.y;
        let below = area.y + area.height - position.y - tileHeight;
        for (const p of Object.values(board.clockCells)) {
            if (p.x < cell.x || p.x >= cell.x + spanX) continue;
            const top = at(p).y;
            if (p.y < cell.y) above = Math.min(above,position.y - top - size);
            else below = Math.min(below,top - position.y - tileHeight);
        }
        const under = above < 40 && below > above;
        return {below:under, extension:Math.max(0, Math.min(40,under ? below : above))};
    }
    function capacity(span: real): int {
        return span < size ? 0 : Math.max(1, Math.floor((span - gap) / stride));
    }
    function inset(span: real): int {
        return Math.max(0, Math.min(gap, Math.floor((span - size) / 2)));
    }
    function constrain(column: int, row: int): point {
        return Qt.point(Math.max(0, Math.min(columns - spanX, column)), Math.max(0, Math.min(rows - spanY, row)));
    }
    function at(slot: point): point {
        return Qt.point(origin.x + stride * slot.x, origin.y + stride * slot.y);
    }
    function restore(): void {
        cancel();
        stored = null;
        if (!key || !settings) return;
        try {
            const data = JSON.parse(settings.value(key, "null"));
            if (typeof data?.visible === "boolean" && [data.column, data.row].every(
                    n => Number.isSafeInteger(n) && n >= 0 && n <= 65535)) stored = data;
        } catch (_) {} // Ignore malformed data without rewriting it on launch.
    }
    function save(visible: bool, slot: point): void {
        if (!settings && board) { board.saveTile(widgetId, visible, slot); return; }
        if (!key || !settings) return;
        stored = {visible, column: slot.x, row: slot.y};
        settings.setValue(key, JSON.stringify(stored));
        settings.sync();
    }
    function setAdded(value: bool): void {
        cancel();
        if (value !== added) save(value, Qt.point(saved?.column ?? 0, saved?.row ?? 0));
    }
    function drag(dx: real, dy: real): void {
        if (!added || !fits || keyboard) return;
        pointer = Qt.point(Math.max(area.x, Math.min(area.x + area.width - tileWidth, position.x + dx)),
                           Math.max(area.y, Math.min(area.y + area.height - tileHeight, position.y + dy)));
        pending = constrain(Math.round((pointer.x - origin.x) / stride),
                            Math.round((pointer.y - origin.y) / stride));
        dragging = true;
    }
    function pointAt(px: real, py: real): void {
        onGrid = px >= area.x && py >= area.y && px < area.x + area.width && py < area.y + area.height;
        pending = constrain(Math.round((px - origin.x - size/2) / stride),
                            Math.round((py - origin.y - size/2) / stride));
    }
    function beginKeyboard(): void {
        if (!added || !fits || dragging) return;
        pending = cell;
        keyboard = true;
    }
    function handleKey(event): void {
        if (!editing) return;
        if (event.key === Qt.Key_Escape) cancel();
        else if (!keyboard) return;
        else if (event.key === Qt.Key_Delete || event.key === Qt.Key_Backspace) setAdded(false);
        else if (event.key === Qt.Key_Return || event.key === Qt.Key_Enter || event.key === Qt.Key_Space) {
            if (!event.isAutoRepeat) commit();
        } else if (event.key === Qt.Key_Left) pending = constrain(pending.x - 1, pending.y);
        else if (event.key === Qt.Key_Right) pending = constrain(pending.x + 1, pending.y);
        else if (event.key === Qt.Key_Up) pending = constrain(pending.x, pending.y - 1);
        else if (event.key === Qt.Key_Down) pending = constrain(pending.x, pending.y + 1);
        else return;
        event.accepted = true;
    }
    function commit(): void {
        if (accepted && (!added || cell.x !== pending.x || cell.y !== pending.y)) save(true, pending);
        cancel();
    }
    function cancel(): void { keyboard = dragging = false; onGrid = true; }
    onEditingChanged: {
        if (!board) return;
        if (editing) {
            if (board.active !== slot) board.active?.cancel();
            board.active = slot;
        } else if (board.active === slot) board.active = null;
    }
    onAreaChanged: cancel()
    onKeyChanged: restore()
    Component.onCompleted: restore()
}
