import QtQuick
import Quickshell
import Quickshell.Io

QtObject {
    id: library
    required property var desktop
    property bool editorOpen: false
    property bool samplePending: false
    property bool widget: false
    property string role: "dock"
    property string appearance: "dark"
    property string preview: "Live"
    property bool compare: false
    property var defaults: null
    property var saved: null
    property var draft: null
    property var limits: ({})
    property var names: []
    onEditorOpenChanged: widget = editorOpen && role === "widget"
    property string preset: ""
    property string notice: ""
    property bool pending: false
    // A successful read proposes a replacement. Nothing in the current
    // collection changes until the user decides what to do with the draft.
    property var replacement: null
    property bool switching: false
    function showEditor(): void {
        if (!desktop.personal || !draft) return;
        editorOpen = true;
        const editor = desktop.compositor.snapshot.windows.find(w => w.app === "Materials" && w.space === "home");
        if (editor) desktop.compositor.dispatch({op:"activate", id:editor.id});
    }
    function install(collection: var): void {
        preset = collection.name;
        saved = collection.data;
        revert();
        replacement = null;
        notice = qsTr("Loaded %1.json").arg(preset);
    }
    function decide(choice: string, destination = ""): void {
        if (!replacement || pending) return;
        if (choice === "cancel") {
            replacement = null;
            notice = "";
        } else if (choice === "discard") {
            install(replacement);
        } else if (choice === "save") {
            switching = true;
            request("save", destination);
        }
    }
    readonly property bool available: Quickshell.env("SPACES_BLUR") === "1"
    readonly property bool live: available && preview !== "Opaque" && !!draft
    readonly property var displayed: compare ? saved : draft
    readonly property bool dirty: JSON.stringify(saved) !== JSON.stringify(draft)
    readonly property string key: resolve(role)
    readonly property var selected: displayed?.roles[key] ?? null
    readonly property int strength: displayed?.effect.strength ?? 6
    readonly property int saturation: displayed?.effect.saturation ?? 114
    readonly property var roles: ["dock", "arlo", "bar", "menu", "panel.files", "panel.header", "widget", "quick"]
    readonly property var labels: ["Dock", "Arlo", "Menu bar", "Menus", "Sidebar panels", "Inset headers", "Widget", "Quick Settings"]
    readonly property var optical: [50, 50, 68, appearance === "dark" ? 20 : 30, 25, 30, 25, 25]
    function resolve(name: string): string {
        if (name === "dock" || name === "arlo") return name + ".live";
        // Keep version-one presets readable. Files was the live surface before unification.
        if (name === "panel.chat") name = "panel.files";
        if (name === "widget") return "widget.small";
        return name + "." + appearance;
    }
    function paint(name: string, forceOpaque = false): var {
        if (!displayed) return null;
        const spec = displayed.roles[resolve(name)];
        const glass = name === "dock" || name === "arlo";
        const light = name === "widget" || (!glass && appearance === "light");
        const opaque = !live || forceOpaque;
        const fallback = light ? "#FAFAFA" : (name === "bar" || name === "menu" ? "#3D3D3D" : "#323232");
        const olive = glass && preview === "Olive";
        return Object.assign({}, spec, {
            tint: opaque ? fallback : olive ? "#6E7656" : spec.tint,
            opacity: opaque ? 100 : olive ? 50 : spec.opacity,
            ink: light ? "#171717" : "#FFFFFF",
            inside: name === "widget"
        });
    }
    function choose(name: string): void {
        if (preview === "Olive" && name !== "dock" && name !== "arlo") preview = "Live";
        role = name === "panel.chat" ? "panel.files" : name;
        widget = role === "widget";
        desktop.sidebarOpen = role.startsWith("panel.");
        if (name === "arlo") {
            if (!desktop.arloOpen || !desktop.arlo.latest) sample();
        } else if (name === "dock" || desktop.sidebarOpen) {
            samplePending = false;
            desktop.arlo.opened = false;
        }
    }
    function sample(): void {
        if (desktop.kwinLogin || !desktop.personal || !desktop.arlo.connected) return;
        role = "arlo";
        widget = desktop.sidebarOpen = false;
        desktop.spacesOpen = desktop.toolsOpen = false;
        samplePending = true;
        desktop.arlo.opened = true;
        desktop.arlo.selectConversation(0, true);
    }
    readonly property Connections conversation: Connections {
        target: library.desktop.arlo
        function onThreadIdChanged(): void {
            const a = library.desktop.arlo;
            if (!library.samplePending || !a.threadId || !a.cloud || !a.personal) return;
            library.samplePending = false;
            a.edit("What can you see from the bridge?");
            a.ask();
        }
    }
    function edit(field: string, value: var): void {
        if (compare || !draft || pending || replacement) return;
        const range = limits[field];
        if (range && (!Number.isFinite(value) || value < range[0] || value > range[1])) return;
        if (typeof value === "string" && !/^#[a-f0-9]{6}$/i.test(value)) return;
        const copy = JSON.parse(JSON.stringify(draft));
        const group = field in copy.effect ? copy.effect : copy.roles[key];
        if (!(field in group) || typeof value !== typeof group[field]) return;
        group[field] = value;
        draft = copy;
        notice = "";
    }
    function lighter(): void {
        if (!draft || pending) return;
        const copy = JSON.parse(JSON.stringify(draft));
        // Only change the three fills. Keep custom edges, shadow and radii.
        Object.assign(copy.roles["dock.live"], {tint:"#000000", opacity:14});
        Object.assign(copy.roles["bar.dark"], {tint:"#08080C", opacity:59});
        Object.assign(copy.roles["bar.light"], {tint:"#FAFAFA", opacity:60});
        preview = "Live";
        compare = false;
        draft = copy;
        notice = qsTr("Lighter dock and bar. Compare or revert before saving.");
    }
    function resetRole(): void {
        compare = false;
        const copy = JSON.parse(JSON.stringify(draft));
        copy.roles[key] = defaults.roles[key];
        draft = copy;
        notice = "";
    }
    function revert(): void {
        draft = saved;
        compare = false;
        preview = "Live";
        notice = "";
    }
    function request(op: string, name = ""): void {
        if (pending) return;
        if (!store.running) {
            switching = false;
            notice = qsTr("Preset storage is unavailable.");
            return;
        }
        notice = "";
        pending = true;
        store.write(JSON.stringify({op, name, data:draft}) + "\n");
    }
    function accept(reply: var): void {
        pending = false;
        const afterSave = switching;
        switching = false;
        if (reply.error) { notice = reply.error; return; }
        names = reply.names;
        if (reply.op === "init") {
            limits = reply.limits;
            defaults = reply.defaults;
            if (!draft) draft = saved = defaults;
            return;
        }
        if (reply.op === "load") {
            if (dirty) replacement = reply;
            else install(reply);
            return;
        }
        if (reply.op === "save") {
            if (afterSave && replacement) {
                install(replacement.name === reply.name ? reply : replacement);
                return;
            }
            saved = reply.data;
            preset = reply.name;
        }
        notice = ({load:"Loaded ", save:"Saved ", export:"Exported to exports/"})[reply.op] + reply.name + ".json";
    }
    readonly property Process store: Process {
        command: ["python3","-B",Quickshell.shellPath("../session/kwin/presets.py")]
        running: library.desktop.kwin
        stdinEnabled: true
        onStarted: library.request("init")
        stdout: SplitParser { onRead: line => library.accept(JSON.parse(line)) }
        onExited: { library.notice = qsTr("Preset storage is unavailable."); library.pending = library.switching = false; }
    }
    onStrengthChanged: if (draft) apply.restart()
    onSaturationChanged: if (draft) apply.restart()
    readonly property Timer apply: Timer {
        interval: 70
        onTriggered: if (library.available) library.desktop.compositor.dispatch({
            op:"effect", strength:library.strength, saturation:library.saturation
        })
    }
}
