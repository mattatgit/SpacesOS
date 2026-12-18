// The browser supplies the window. Keep the familiar ChatGPT artwork when installed.
function catalogue(entries) {
    const find = id => entries.find(entry => entry.id === id);
    const result = [];
    const browser = find("firefox");
    if (browser)
        result.push({ id: browser.id, name: "ChatGPT", icon: find("chatgpt")?.icon || browser.icon });
    // Centaur deployments append a release label and have a stable, generated ID.
    const inkpad = entries.find(entry => entry.icon && /^Inkpad$/i.test(entry.name))
        || entries.find(entry => entry.icon && /^org\.centaur\.App[0-9a-f]{32}$/.test(entry.id)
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
