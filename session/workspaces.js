// Observe labwc's workspace protocol so the Shelf follows compositor shortcuts too.
imports.gi.versions.Gtk = '3.0';
const {Gio, GioUnix, GLib, Gtk, Libxfce4windowing: Xfw} = imports.gi;
Gtk.init(null);
const screen = Xfw.Screen.get_default();
const manager = screen.get_workspace_manager();
const ids = new Map([['Home', 'home'], ['Ithos Studio', 'ithos'], ['Overview', 'overview']]);
const group = manager.list_workspace_groups()[0];
if (!group || !group.list_workspaces().some(ws => ids.has(ws.get_name())))
    throw new Error('Spaces workspaces unavailable');

if (ARGV[0] === 'console') {
    if (group.get_active_workspace()?.get_name() === 'Home')
        Gio.Subprocess.new(['kgx'], Gio.SubprocessFlags.NONE);
    imports.system.exit(0);
}

// wlroots does not associate foreign toplevels with a workspace. Observe
// activation and workspace events on the same display connection, retaining
// the last confirmed placement through minimisation. Never infer from titles.
const placement = new Map();
let pending = false;
function reportWindows() {
    if (pending) return;
    pending = true;
    GLib.idle_add(GLib.PRIORITY_DEFAULT_IDLE, () => {
        pending = false;
        const current = group.get_active_workspace();
        const windows = new Set(screen.get_windows());
        for (const window of placement.keys())
            if (!windows.has(window)) placement.delete(window);
        const active = screen.get_active_window();
        if (active && current) placement.set(active, current);
        const home = new Set();
        if (current?.get_name() === 'Home') {
            for (const window of windows) {
                const space = window.get_workspace() ?? placement.get(window);
                if (space === current) {
                    const id = window.get_class_ids()?.[0];
                    if (id) home.add(id);
                }
            }
        }
        print('windows ' + JSON.stringify([...home]));
        return GLib.SOURCE_REMOVE;
    });
}
function report() {
    print(ids.get(group.get_active_workspace()?.get_name()) ?? 'unknown');
    reportWindows();
}
for (const signal of ['window-opened', 'window-closed', 'active-window-changed'])
    screen.connect(signal, reportWindows);
group.connect('active-workspace-changed', report);
const loop = new GLib.MainLoop(null, false);
const input = new Gio.DataInputStream({base_stream: new GioUnix.InputStream({fd: 0})});
// A Wayland app ID is not proof of D-Bus ownership. Only invoke the
// opt-in action on our known client. Never infer a bus name from a title.
function requestQuit(id) {
    const current = group.get_active_workspace();
    if (!id || current?.get_name() !== 'Home') return false;
    const matches = screen.get_windows().filter(w => w.get_class_ids()?.[0] === id);
    if (matches.length !== 1) return false;
    const [window] = matches;
    if ((window.get_workspace() ?? placement.get(window)) !== current) return false;
    try {
        if (id === 'org.spacesos.Notes') {
            Gio.DBus.session.call_sync(id, '/org/spacesos/Notes', 'org.gtk.Actions', 'Activate',
                new GLib.Variant('(sava{sv})', ['quit', [], {}]), null,
                Gio.DBusCallFlags.NO_AUTO_START, 700, null);
        } else {
            // A single window owns the decision to save, close, cancel or
            // stay resident. Never retry a veto or close a second window.
            window.activate(screen.get_seats()[0], 0);
            if (!window.close(0)) return false;
        }
        return true;
    } catch (_) { return false; }
}
function read() {
    input.read_line_async(GLib.PRIORITY_DEFAULT, null, (_stream, result) => {
        const [id] = input.read_line_finish_utf8(result);
        if (id === null) { loop.quit(); return; }
        // Recheck the owning workspace at the click. A stale temporary
        // shortcut must never launch a replacement or change workspaces.
        if (id.startsWith('quit ')) {
            if (!requestQuit(JSON.parse(id.slice(5)))) print('quit-unavailable');
            read();
            return;
        }
        if (id.startsWith('activate ')) {
            const current = group.get_active_workspace();
            const seat = screen.get_seats()[0];
            if (seat && current?.get_name() === 'Home') {
                const candidate = screen.get_windows().find(w =>
                    (w.get_workspace() ?? placement.get(w)) === current &&
                    JSON.stringify(w.get_class_ids()?.[0]) === id.slice(9));
                try { candidate?.activate(seat, 0); } catch (_) {}
            }
            read();
            return;
        }
        const target = group.list_workspaces().find(ws => ids.get(ws.get_name()) === id);
        if (target && target !== group.get_active_workspace()) {
            try { target.activate(); } catch (error) { logError(error); report(); }
        } else {
            report();
        }
        read();
    });
}
print('ready');
read();
loop.run();
