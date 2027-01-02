.pragma library

const recipients = ["Build", "Architect", "Core", "Design", "Install"];
const orders = ["Suggested", "Least recent", "Most recent", "Issue number"];
const fields = ["area","to","status","order"];
const names = ["Area","Handoff","Status","Sort by"];
const repository = "https://github.com/mattatgit/SpacesOS/issues";
function url(number) { return repository + "/" + number; }
function request(number, recipient) {
    const id = "#" + number;
    const messages = {
        Build: "Please pick up issue " + id + ".",
        Architect: "Please review issue " + id + " and advise on the next step.",
        Core: "Please assess issue " + id + " from Core’s perspective.",
        Design: "Please review the design for issue " + id + ".",
        Install: "Please review the installation and testing requirements for issue " + id + "."
    };
    return (messages[recipient] ? messages[recipient] + "\n" : "") + url(number);
}

// Routing suggestions are deliberately separate from GitHub status and labels.
function describe(row) {
    const tags = row.labels.join(" ");
    const plain = row.title.replace(/^Build handoff\s*·\s*/i,"");
    const parts = plain.split(/\s+·\s+/);
    const title = parts.length > 1 && parts[0].length < 22 ? parts.slice(1).join(" · ") : plain;
    const words = tags + " " + plain;
    const topic = [
        [/\bwormhole\b/i,"Tools","wormhole"], [/\bnotes\b/i,"Tools","notes"],
        [/\barlo\b/i,"Arlo","motion/arlo-04-rest"], [/\b(files?|downloads|recents)\b/i,"Files","files"],
        [/\b(settings|battery|brightness|screensaver|lock screen|sleep|login|displays?)\b/i,"Settings","settings"],
        [/\b(apps?|applications?)\b/i,"Apps","manager/apps"], [/\btools?\b/i,"Tools","tools"],
        [/\b(ithos|multiplayer|open studio|spaces)\b/i,"Spaces","spaces"],
        [/\b(people|design|chat)\b/i,"Design","people"]
    ].find(t => t[0].test(words));
    const target = recipients.find(t => new RegExp("^" + t + "(?: handoff)?\\s*·","i").test(row.title)
        || row.labels.some(label => label.toLowerCase() === t.toLowerCase()));
    const to = target || (/^Architecture\b/i.test(plain) ? "Architect" : /\b(networking|multiplayer)\b/i.test(words) ? "Core"
        : /\b(install|deployment)\b/i.test(words) ? "Install" : /\b(design|artwork)\b/i.test(words) ? "Design" : "Unassigned");
    const status = row.labels.find(label => /^(blocked|in progress|in review|ready|help wanted|bug)$/i.test(label))
        || (row.comments === 0 ? "No comments" : "Open");
    return Object.assign({}, row, {name:title || row.title, area:topic?.[1] ?? "Desktop",
        art: "assets/" + (topic?.[2] ?? "manager/apps") + ".png", to, status});
}
function filter(rows, options, ignore) {
    const terms = options.query.toLowerCase().split(/\s+/).filter(Boolean);
    const result = rows.filter(row => {
        if (options.scope === "Saved" && !options.saved.includes(row.number)) return false;
        if (options.scope === "Backlog" && row.comments !== 0) return false;
        if (["area","to","status"].some(k => k !== ignore && options[k] && row[k] !== options[k])) return false;
        const haystack = [row.title,row.area,row.status,row.to,...row.labels].join(" ").toLowerCase();
        return terms.every(t => /^#?\d+$/.test(t) ? String(row.number) === t.replace("#","") : haystack.includes(t));
    });
    if (options.order === "Issue number") result.sort((a,b) => a.number-b.number);
    else if (options.order === "Least recent") result.sort((a,b) => a.updated.localeCompare(b.updated));
    else if (options.order === "Most recent") result.sort((a,b) => b.updated.localeCompare(a.updated));
    else result.sort((a,b) => Number(a.comments>0) - Number(b.comments>0) || b.number-a.number);
    return result;
}

// Retain the first surviving issue from the visible page, even if newer
// issues arrived or a first comment moved the old anchor out of Backlog.
function retainedPage(results, numbers, size, fallback) {
    for (const n of numbers) {
        const index = results.findIndex(r => r.number === n);
        if (index !== -1) return Math.floor(index / size);
    }
    return Math.max(0, Math.min(fallback, Math.ceil(results.length/size)-1));
}
