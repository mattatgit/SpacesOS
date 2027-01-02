import QtQuick
import Spaces.Time 1.0

// Only identifiers are stored. The first row always follows this device.
// A named city can share a zone with another city and still have its own tile.
QtObject {
    id: world
    required property WidgetPlacement local
    required property bool twentyFour
    readonly property ZoneRules rules: ZoneRules {}
    readonly property var catalogue: makeCatalogue()
    readonly property var choices: Object.keys(catalogue).sort((a,b) =>
        catalogue[a].name.localeCompare(catalogue[b].name))
    property var favourites: []
    readonly property var rows: ["clock", ...favourites]
    readonly property string tileKey: local.spaceId ? "widgets/" + local.spaceId + "/cities" : ""
    property var tiles: ({})
    // Keep the original clock preferences and reflow order. Fit the wider
    // widget around the reserved cells without overwriting saved positions.
    property var upNext: null
    readonly property var clockCells: arrange()
    readonly property var footprint: fitWidget()
    readonly property var layout: upNext?.added && footprint
        ? Object.assign({}, clockCells, {upNext: footprint.cell}) : clockCells
    function span(id) {
        return id === "upNext" && footprint ? footprint.size : Qt.size(1,1);
    }
    function fitWidget() {
        if (!local?.fits || !upNext) return null;
        const pref = upNext.saved;
        const occupied = Object.values(clockCells);
        for (let rows = Math.min(local.rows, upNext.requestedRows); rows > 0; --rows) {
            for (let cols = Math.min(local.columns, 6); cols > 0; --cols) {
                let best = null, cost = Infinity;
                for (let y = 0; y <= local.rows - rows; ++y) {
                    for (let x = 0; x <= local.columns - cols; ++x) {
                        if (occupied.some(p => p.x >= x && p.x < x+cols && p.y >= y && p.y < y+rows)) continue;
                        const distance = Math.abs(x - (pref?.column ?? 0)) + Math.abs(y - (pref?.row ?? 0));
                        if (distance < cost) { best = Qt.point(x,y); cost = distance; }
                    }
                }
                if (best) return {cell:best, size:Qt.size(cols,rows)};
            }
        }
        return null;
    }
    function toggleUpNext() {
        if (upNext.added) upNext.setAdded(false);
        else if (footprint) upNext.save(true,footprint.cell);
    }
    property WidgetPlacement active: null
    readonly property WidgetPlacement draft: WidgetPlacement {
        settings: null
        spaceId: world.local.spaceId
        widgetId: "clock"
        area: world.local.area
        board: world
    }

    function cityName(zone) { return zone.split("/").pop().replace(/_/g, " "); }
    function makeCatalogue() {
        const result = {};
        function add(id, name, zone) { result[id] = {id, name, zone}; }
        for (const zone of rules.locations()) add(zone, cityName(zone), zone);
        add("UTC", "UTC", "UTC");
        // IANA names the representative location, not every city in the zone.
        for (const [name, zone] of [
            ["Chiang Mai", "Asia/Bangkok"], ["Sapporo", "Asia/Tokyo"],
            ["Osaka", "Asia/Tokyo"], ["Kyoto", "Asia/Tokyo"], ["Beijing", "Asia/Shanghai"],
            ["Delhi", "Asia/Kolkata"], ["Mumbai", "Asia/Kolkata"], ["Bengaluru", "Asia/Kolkata"],
            ["Wellington", "Pacific/Auckland"],
            ["San Francisco", "America/Los_Angeles"], ["Seattle", "America/Los_Angeles"],
            ["Boston", "America/New_York"], ["Washington DC", "America/New_York"],
            ["Manchester", "Europe/London"],
            ["Edinburgh", "Europe/London"], ["Barcelona", "Europe/Madrid"],
            ["Frankfurt", "Europe/Berlin"], ["Munich", "Europe/Berlin"],
            ["Canberra", "Australia/Sydney"], ["Gold Coast", "Australia/Brisbane"]
        ]) {
            add("city:" + name, name, zone);
        }
        return result;
    }
    function search(query) {
        const q = query.trim().toLowerCase().replace(/_/g, " ");
        return choices.filter(id => !favourites.includes(id) &&
            (catalogue[id].name + " " + catalogue[id].zone.replace(/_/g," ")).toLowerCase().includes(q));
    }
    function read(key, fallback) {
        if (!key || !local?.settings) return fallback;
        try { return JSON.parse(local.settings.value(key, "null")) ?? fallback; }
        catch (_) { return fallback; }
    }
    function write(key, value) {
        local.settings.setValue(key, JSON.stringify(value));
        local.settings.sync();
    }
    function known(id) { return typeof id === "string" && Object.prototype.hasOwnProperty.call(catalogue,id); }
    function restoreList() {
        const ids = read("worldClock/favourites", []);
        favourites = Array.isArray(ids) ? ids.filter((id, i) => known(id) && ids.indexOf(id) === i) : [];
    }
    function restoreTiles() {
        active?.cancel();
        const saved = read(tileKey, {});
        const valid = {};
        for (const id of Object.keys(saved)) {
            const cell = saved[id];
            if (known(id) && [cell?.column,cell?.row].every(n =>
                Number.isSafeInteger(n) && n >= 0 && n <= 65535)) valid[id] = cell;
        }
        tiles = valid;
    }
    function add(id) {
        if (!known(id) || favourites.includes(id)) return;
        favourites = [...favourites, id];
        write("worldClock/favourites", favourites);
    }
    function edit(id, delta) {
        const next = favourites.slice();
        const i = next.indexOf(id);
        if (i < 0 || i + delta < 0 || i + delta >= next.length) return;
        next.splice(i, 1);
        if (delta !== 0) next.splice(i + delta, 0, id);
        favourites = next;
        write("worldClock/favourites", next);
    }

    function saved(id) { return id === "upNext" ? upNext.saved : id === "clock" ? local.saved : tiles[id]; }
    function placed(id) { return id === "upNext" ? upNext.added : id === "clock" ? local.added : !!tiles[id]; }
    function saveTile(id, visible, slot) {
        if (!tileKey || (visible && !accepts(id, slot))) return;
        if (id === "upNext") { upNext.save(visible,slot); return; }
        if (id === "clock") {
            local.save(visible, slot);
            return;
        }
        if (!known(id)) return;
        const changed = Object.assign({}, tiles);
        if (visible) changed[id] = {column: slot.x, row: slot.y};
        else delete changed[id];
        tiles = changed;
        write(tileKey, tiles);
    }
    function free(taken, slot) {
        return Object.keys(taken).every(id => {
            const p = taken[id], size = span(id);
            return slot.x < p.x || slot.x >= p.x + size.width || slot.y < p.y || slot.y >= p.y + size.height;
        });
    }
    function available(taken) {
        for (let y = 0; y < local.rows; ++y)
            for (let x = 0; x < local.columns; ++x)
                if (free(taken, Qt.point(x,y))) return Qt.point(x,y);
        return null;
    }
    function arrange() {
        const result = {}, displaced = [];
        if (!local?.fits) return result;
        // Reserve in-bounds preferences before reflowing clipped clocks.
        // Never write a temporary reflow back to the user's Space.
        const ids = Object.keys(tiles);
        if (local.added) ids.unshift("clock");
        for (const id of ids) {
            const s = saved(id);
            const pos = Qt.point(s.column, s.row);
            if (pos.x < local.columns && pos.y < local.rows && free(result,pos)) result[id] = pos;
            else displaced.push(id);
        }
        for (const id of displaced) {
            const s = saved(id);
            const nearest = local.constrain(s.column, s.row);
            const pos = free(result,nearest) ? nearest : available(result);
            if (pos) result[id] = pos;
        }
        return result;
    }
    function accepts(id, pos) {
        const size = span(id);
        return local.fits && pos && pos.x >= 0 && pos.y >= 0
            && pos.x + size.width <= local.columns && pos.y + size.height <= local.rows
            && Object.keys(layout).every(k => {
                const p = layout[k], other = span(k);
                return k === id || p.x >= pos.x + size.width || pos.x >= p.x + other.width
                    || p.y >= pos.y + size.height || pos.y >= p.y + other.height;
            });
    }
    function start(id, keyboard) {
        active?.cancel();
        draft.widgetId = id;
        const s = saved(id);
        const last = s ? Qt.point(s.column,s.row) : null;
        const slot = layout[id] ?? (accepts(id, last) ? last : available(layout));
        if (!slot || !tileKey) return false;
        draft.pending = slot;
        draft.keyboard = keyboard;
        draft.dragging = !keyboard;
        return true;
    }

    function at(id, instant) {
        return rules.at(id === "clock" ? "" : catalogue[id].zone, instant);
    }
    function digits(n) { return String(n).padStart(2,"0"); }
    function timeText(t) { return (twentyFour ? digits(t.hour) : t.hour % 12 || 12) + ":" + digits(t.minute); }
    function suffix(t) { return twentyFour ? "" : t.hour < 12 ? "am" : "pm"; }
    function offset(minutes) {
        const m = Math.abs(minutes);
        return "UTC" + (minutes < 0 ? "−" : "+") + Math.floor(m/60) + (m%60 ? ":" + digits(m%60) : "");
    }
    function relation(t, today) {
        const diff = t.day - today;
        return diff === 0 ? qsTr("Today") : diff === 1 ? qsTr("Tomorrow")
            : diff === -1 ? qsTr("Yesterday") : t.date;
    }
    onTileKeyChanged: restoreTiles()
    Component.onCompleted: { restoreList(); restoreTiles(); }
}
