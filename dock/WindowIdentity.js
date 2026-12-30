// Shared by the Tools menu and KWin's one-shot check. Keep this file
// independent of QML and the workspace so both execute the same rules.

// The packaged client may include its profile directory in its Wayland ID.
function isClient(id, config) {
    return id === "chatgpt" || id === "chatgpt (" + config + "/Codex)";
}

// Only these fields affect identity. Never send launch commands, titles,
// display names or artwork along with an action.
function catalogue(installed, config) {
    return {entries: installed.map(entry => ({id: entry.id, wmClass: entry.wmClass || ""})), config};
}

function identify(client, catalogue) {
    const {entries, config} = catalogue;
    const matches = new Set();
    for (const raw of [client.desktop, client.app]) {
        if (!raw) continue;
        if (isClient(raw, config)) matches.add("chatgpt");
        const key = raw.replace(/\.desktop$/i, "").toLowerCase();
        if (!key) continue;
        if (key === "org.spacesos.notes") matches.add("org.spacesos.Notes");
        for (const entry of entries) {
            if (entry.id.toLowerCase() === key || entry.wmClass.toLowerCase() === key)
                matches.add(entry.id);
        }
    }
    const ids = Array.from(matches);
    if (ids.length !== 1) return {client, app: "", conflicts: ids};
    // Receiver and Studio have separate lifetimes and activation paths.
    const excluded = ["org.spacesos.filedrop", "org.spacesos.Materials"];
    return {client, app: excluded.includes(ids[0]) ? "" : ids[0], conflicts: []};
}

function target(windows, id) {
    if (!id) return null;
    const group = windows.filter(w => w.app === id);
    if (!group.length || group.some(w => w.client.blocked)) return null;
    const first = group[0].client;
    // A conflicting match or an unidentified sibling can veto Quit,
    // but neither a PID nor a conflict can ever select a target.
    const uncertain = windows.some(w => w.conflicts.includes(id)
        || (!w.app && w.client.pid === first.pid));
    const closeable = group.length === 1 && first.closeable && !uncertain;
    return Object.assign({}, first, {appId: id, closeable});
}
