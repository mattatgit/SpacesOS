// Only placement identifiers are saved. Neither summaries nor search terms
// belong in the layout file.
const initial = [["user","wifi","bt","power"],["look","saver","display","sound"]]
const groups = [[["user","look","access"],["dock","clock","saver","display"]],
                [["pad","power","lock"],["wifi","bt","sound","about"]]]
const catalogue = {
    user: ["Profile", "account name picture portrait login personal", ["lock","about"]],
    look: ["Appearance", "theme light dark auto colour wallpaper", ["access","display","saver"]],
    access: ["Accessibility", "reduce motion animation contrast", ["look","pad","saver"]],
    dock: ["Docks", "tools apps icons size pins height", ["clock","look"]],
    clock: ["Clock", "time date hour format 12 24 am pm", ["dock"]],
    saver: ["Screensaver", "moyo range ii pulse drift screen saver artwork preview idle start timeout hot corners display sleep screen off after lock", ["lock","access","look"]],
    display: ["Displays", "brightness monitor scale resolution screen", ["look","power","access"]],
    pad: ["Trackpad", "tap touchpad click finger mouse", ["bt","access"]],
    power: ["Battery", "power charging percentage energy", ["display","bt"]],
    lock: ["Lock screen", "password security display sleep off after idle wake unlock timer", ["saver"]],
    wifi: ["Wifi", "network internet wireless wi-fi", ["bt"]],
    bt: ["Bluetooth", "headphones pairing devices headset earbuds speaker", ["sound","pad"]],
    sound: ["Sound", "volume mute audio output speaker music headset headphones earbuds", ["bt"]],
    about: ["About Spaces", "version system software operating os", ["user","display"]]
}
const ids = Object.keys(catalogue)
function timerWarning(saved, active) {
    if (!active) return qsTr("Saved, but active timers are unconfirmed.")
    // Always surface a pending password deadline first.
    if (saved[1] !== active[1]) return qsTr("Change pending. Lock is still set to %1 min.").arg(active[1])
    const start = saved[0] !== active[0], sleep = saved[2] !== active[2]
    if (start && sleep) return qsTr("Screensaver and display sleep changes pending.")
    if (start) return qsTr("Change pending. Screensaver still starts after %1 min.").arg(active[0])
    if (sleep) return qsTr("Change pending. Display still sleeps %1 min after lock.").arg(active[2])
    return ""
}
function restore(value) {
    try {
        const a = JSON.parse(value)
        if (Array.isArray(a) && a.length === 2 && a.every(Array.isArray)) {
            const all = a[0].concat(a[1])
            if (all.every((k,i) => ids.includes(k) && all.indexOf(k) === i)) return a
        }
    } catch (_) {}
    return initial
}
function place(layout, key, add) {
    if (!ids.includes(key)) return layout
    if (!add) return layout.map(col => col.filter(k => k !== key))
    if (layout.some(col => col.includes(key))) return layout
    const side = layout[0].length <= layout[1].length ? 0 : 1
    return layout.map((col,i) => i === side ? col.concat(key) : col)
}
function clean(s) { return s.normalize("NFKD").toLowerCase().replace(/[^a-z0-9]/g,"") }
function search(query, extra) {
    const term = clean(query), words = query.split(/\s+/).map(clean).filter(Boolean)
    const ranked = []
    for (const id of ids) {
        const title = clean(catalogue[id][0])
        const terms = [title].concat(catalogue[id][1].split(" "),extra[id] || []).map(clean)
        if (term && (words.every(w => terms.some(t => t.includes(w))) || terms.some(t => t.includes(term))))
            ranked.push([id, title === term ? 0 : title.startsWith(term) ? 1 : title.includes(term) ? 2 : terms.includes(term) ? 3 : 4])
    }
    const matches = ranked.sort((a,b) => a[1]-b[1]).map(row => row[0])
    let related = []
    if (term.length >= 2 && matches.length && matches.length <= 2) {
        for (const id of matches) related = related.concat(catalogue[id][2])
        if (matches.includes("sound") || /^(headphone|headset|earbud|speaker|audio)/.test(term)) related = ["sound","bt"]
        related = related.filter((k,i) => !matches.includes(k) && related.indexOf(k) === i)
    }
    return {matches, related}
}
function minutes(value) {
    if (value % 60 === 0) return value === 60 ? "1 hour" : value / 60 + " hours"
    return value === 1 ? "1 minute" : value + " minutes"
}
