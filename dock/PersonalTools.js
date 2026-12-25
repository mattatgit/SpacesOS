// The packaged Wayland client may include its profile directory in its ID.
function isClient(id, config) {
    return id === "chatgpt" || id === "chatgpt (" + config + "/Codex)";
}

function catalogue(entries, keepClient = false) {
    const find = id => entries.find(entry => entry.id === id);
    const result = [];
    const client = find("chatgpt");
    if (client || keepClient)
        result.push({ id: "chatgpt", name: "ChatGPT", icon: client?.icon || "chatgpt" });
    // Centaur deployments append a release label and have a stable, generated ID.
    const inkpad = entries.find(entry => entry.id && /^Inkpad$/i.test(entry.name))
        || entries.find(entry => /^org\.centaur\.App[0-9a-f]{32}$/.test(entry.id)
            && /^Inkpad[ -].+/i.test(entry.name));
    const available = [
        find("org.gnome.Console"),
        find("org.centaur.Gtk4"),
        find("org.spacesos.filedrop") || find("LocalSend"),
        find("org.gnome.Nautilus"),
        inkpad
    ];
    for (const entry of available)
        if (entry && !result.some(app => app.id === entry.id))
            result.push({ id: entry.id, name: entry === inkpad ? "Inkpad" : entry.name,
                icon: entry.icon, inkpad: entry === inkpad });
    return result;
}
