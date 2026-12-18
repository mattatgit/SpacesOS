// The browser supplies the window. Keep the familiar ChatGPT artwork when installed.
function catalogue(entries) {
    const find = id => entries.find(entry => entry.id === id);
    const result = [];
    const browser = find("firefox");
    if (browser)
        result.push({ id: browser.id, name: "ChatGPT", icon: find("chatgpt")?.icon || browser.icon });
    const available = [
        find("org.gnome.Console"),
        find("org.centaur.Gtk4"),
        find("org.spacesos.filedrop") || find("LocalSend"),
        find("org.gnome.Nautilus"),
        entries.find(entry => entry.name.toLowerCase() === "inkpad")
    ];
    for (const entry of available)
        if (entry && !result.some(app => app.id === entry.id))
            result.push({ id: entry.id, name: entry.name, icon: entry.icon });
    return result;
}
