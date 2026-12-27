// Desktop IDs, per-person Home pins and observed window IDs are separate.
// The packaged client may include its profile directory in its Wayland ID.
function isClient(id, config) {
    return id === "chatgpt" || id === "chatgpt (" + config + "/Codex)";
}

const categoryNames = {
    AudioVideo: "Media", Audio: "Audio", Video: "Video", Development: "Development",
    Education: "Education", Game: "Games", Graphics: "Graphics", Network: "Internet",
    Office: "Office", Science: "Science", Settings: "Settings", System: "System",
    Utility: "Utilities", WebBrowser: "Browsers", TextEditor: "Text editors",
    Email: "Email", InstantMessaging: "Messaging", FileManager: "File managers",
    Security: "Security", Photography: "Photography", Player: "Media players"
};

function installed(entries, login) {
    const rows = entries.map(entry => {
        const inkpad = /^Inkpad$/i.test(entry.name)
            || (/^org\.centaur\.App[0-9a-f]{32}$/.test(entry.id) && /^Inkpad[ -].+/i.test(entry.name));
        const categories = (entry.categories || []).map(key => categoryNames[key]).filter(Boolean);
        return { id: entry.id, wmClass: entry.wmClass, name: inkpad ? "Inkpad" : entry.name, inkpad,
            icon: entry.icon || "application-x-executable", categories: categories.length ? categories : ["Other"] };
    });
    if (login) rows.push({ id: "org.spacesos.Materials", name: "Materials Studio", categories: ["Graphics"] });
    return rows.sort((a, b) => a.name.localeCompare(b.name) || a.id.localeCompare(b.id));
}

function homeDefaults(rows, login) {
    const inkpad = rows.find(app => app.inkpad);
    const wormhole = rows.some(app => app.id === "org.spacesos.filedrop");
    return [login && "chatgpt", "org.gnome.Console", "org.centaur.Gtk4",
        wormhole ? "org.spacesos.filedrop" : "LocalSend", "org.gnome.Nautilus",
        inkpad?.id, login && "org.spacesos.Materials"].filter(Boolean);
}

function pins(rows, ids, login) {
    const lookup = new Map(rows.map(app => [app.id, app]));
    // Preserve the retry path if the installed client temporarily disappears.
    if (login && !lookup.has("chatgpt"))
        lookup.set("chatgpt", { id: "chatgpt", name: "ChatGPT", icon: "chatgpt" });
    return [...new Set(ids)].map(id => lookup.get(id)).filter(Boolean);
}

function filter(rows, query, category) {
    const key = query.trim().toLocaleLowerCase();
    return rows.filter(row => (!category || row.categories.includes(category))
        && row.name.toLocaleLowerCase().includes(key));
}

// Match only the two compositor identities. Conflicts and ambiguous
// aliases are not evidence of ownership. Wormhole has its own receiver.
function homeId(client, installed, config) {
    const matches = new Set();
    for (const raw of [client.desktop, client.app]) {
        if (!raw) continue;
        if (isClient(raw, config)) matches.add("chatgpt");
        const key = raw.replace(/\.desktop$/i, "").toLowerCase();
        if (!key) continue;
        if (key === "org.spacesos.notes") matches.add("org.spacesos.Notes");
        for (const entry of installed) {
            if (entry.id.toLowerCase() === key || entry.wmClass?.toLowerCase() === key)
                matches.add(entry.id);
        }
    }
    if (matches.size !== 1 || matches.has("org.spacesos.filedrop")
            || matches.has("org.spacesos.Materials")) return "";
    return matches.values().next().value;
}

// Running entries are a projection. Only a deliberate placement edits pins.
function withRunning(pinned, installed, running) {
    const seen = new Set(pinned.map(a => a.id));
    const result = pinned.slice();
    for (const app of installed) {
        if (!seen.has(app.id) && running(app.id)) {
            seen.add(app.id);
            result.push(Object.assign({}, app, {temporary: true}));
        }
    }
    return result;
}
