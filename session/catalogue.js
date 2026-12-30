// One desktop-entry snapshot per confirmed Home session. Only stable desktop
// IDs cross the launch boundary. Never interpret an Exec line as shell input.
const {Gio, GioUnix, GLib} = imports.gi;
const login = GLib.getenv('SPACES_SESSION_MODE') === 'login' && !GLib.getenv('SPACES_NESTED');
const notes = login && GLib.getenv('SPACES_KWIN') === '1' && GLib.getenv('XDG_CURRENT_DESKTOP') === 'SpacesKWin';
const noteId = 'org.spacesos.Notes';
if (notes) imports.searchPath.unshift(GLib.path_get_dirname(imports.system.programPath) + '/kwin');
const reserved = new Set(['org.spacesos.Spaces', 'org.spacesos.Test', 'org.spacesos.Materials']);
const generation = GLib.uuid_string_random();
let serial = 0;
let apps = new Map();

function eligible(app) {
    const id = app.get_id();
    if (!id?.endsWith('.desktop') || !app.should_show() || !app.get_name()) return false;
    const key = id.slice(0, -8);
    if (!key || key.startsWith('-') || key.includes('/') || reserved.has(key)) return false;
    if (key === 'chatgpt' && !login) return false;
    if (app.get_boolean('DBusActivatable')) return true;
    // get_executable() can retain literal quotes around generated Inkpad
    // paths. Parse argv for the availability check only. GTK does the launch.
    try {
        const [ok, argv] = GLib.shell_parse_argv(app.get_commandline());
        return ok && !!GLib.find_program_in_path(argv[0]);
    } catch (_) { return false; }
}

// Private artwork is optional. Look up only literal desktop IDs in this
// user's data directory. Never interpret a launcher name as a file path.
function localIcons(ids) {
    const directory = Gio.File.new_for_path(GLib.build_filenamev(
        [GLib.get_user_data_dir(), 'SpacesOS', 'icons']));
    const overrides = Object.create(null);
    if (!directory.query_exists(null)) return overrides;
    for (const id of ids) {
        const file = directory.get_child(id + '.png');
        try {
            const info = file.query_info('standard::type,standard::size',
                Gio.FileQueryInfoFlags.NOFOLLOW_SYMLINKS, null);
            if (info.get_file_type() !== Gio.FileType.REGULAR || info.get_size() > 8 * 1024 * 1024) continue;
            const {GdkPixbuf} = imports.gi;
            const [format, w, h] = GdkPixbuf.Pixbuf.get_file_info(file.get_path());
            if (format?.get_name() !== 'png' || w < 1 || h < 1 || w > 4096 || h > 4096) continue;
            // Some decoders return a partial pixbuf even for a truncated
            // PNG. Require the terminal chunk before accepting the decode.
            const [, bytes] = file.load_contents(null);
            const end = [0, 0, 0, 0, 73, 69, 78, 68, 174, 66, 96, 130];
            if (!end.every((v, i) => bytes[bytes.length - end.length + i] === v)) continue;
            const loader = GdkPixbuf.PixbufLoader.new_with_type('png');
            loader.set_size(128, 128);
            if (loader.write(bytes) && loader.close() && loader.get_pixbuf()) overrides[id] = file.get_uri();
        } catch (_) { /* A missing or unreadable override uses the normal icon. */ }
    }
    return overrides;
}

function refresh() {
    const entries = [];
    apps = new Map();
    if (notes) {
        apps.set(noteId, {builtin:true});
        entries.push({id:noteId, wmClass:noteId, name:'Notes', icon:'text-x-generic', categories:['TextEditor']});
    }
    for (const app of Gio.AppInfo.get_all()) {
        if (!eligible(app)) continue;
        const id = app.get_id().slice(0, -8);
        if (apps.has(id)) continue;
        const icon = app.get_icon();
        apps.set(id, app);
        entries.push({
            id, name: app.get_name(), wmClass: app.get_startup_wm_class() || "",
            icon: icon instanceof Gio.FileIcon ? (icon.get_file().query_exists(null) ? icon.get_file().get_path() : '')
                : icon instanceof Gio.ThemedIcon ? icon.get_names()[0] : '',
            categories: (app.get_categories() || '').split(';').filter(Boolean)
        });
    }
    const overrides = localIcons([...apps.keys(), 'org.spacesos.Materials', 'chatgpt']);
    print(JSON.stringify({entries, overrides, revision: generation + ':' + (++serial)}));
}

// Check the compositor as well as the shell at dispatch time. A request
// queued before a workspace switch must never launch on the new workspace.
let screen;
function inHome() {
    if (GLib.getenv("SPACES_KWIN")) {
        if (!login || GLib.getenv("XDG_CURRENT_DESKTOP") !== "SpacesKWin") return false;
        const query = (name, path, iface, method, sig, args) => Gio.DBus.session.call_sync(
            name, path, iface, method, new GLib.Variant(sig, args), null,
            Gio.DBusCallFlags.NO_AUTO_START, 1000, null).deep_unpack()[0];
        const pid = query("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus",
            "GetConnectionUnixProcessID", "(s)", ["org.kde.KWin"]);
        if (String(pid) !== GLib.getenv("SPACES_KWIN_PID")) return false;
        const data = query("org.kde.KWin", "/VirtualDesktopManager", "org.freedesktop.DBus.Properties",
            "GetAll", "(s)", ["org.kde.KWin.VirtualDesktopManager"]);
        return data.count.unpack() === 1 && data.current.unpack() === GLib.getenv("SPACES_KWIN_HOME")
            && !query("org.freedesktop.ScreenSaver", "/ScreenSaver", "org.freedesktop.ScreenSaver", "GetActive", "()", []);
    }
    if (!screen) {
        imports.gi.versions.Gtk = '3.0';
        const {Gtk, Libxfce4windowing: Xfw} = imports.gi;
        Gtk.init(null);
        screen = Xfw.Screen.get_default();
    }
    return screen.get_workspace_manager().list_workspace_groups()[0]?.get_active_workspace()?.get_name() === 'Home';
}

function launch(request) {
    const app = apps.get(request.id);
    if (!app || request.revision !== generation + ':' + serial || request.id === 'chatgpt')
        throw new Error('Stale request');
    if (notes && request.id === noteId) {
        if (!inHome()) throw Error('Home unavailable');
        imports.noteFiles.launch();
        return;
    }
    const current = GioUnix.DesktopAppInfo.new(app.get_id());
    if (!current || !eligible(current) || current.get_filename() !== app.get_filename()
        || current.get_commandline() !== app.get_commandline())
        throw new Error('Changed launcher');
    // Keep application output off the JSON channel. GTK resolves the entry
    // using the same XDG environment, including D-Bus activated applications.
    if (!inHome()) throw new Error('Home unavailable');
    const process = Gio.Subprocess.new(['gtk-launch', current.get_id()],
        Gio.SubprocessFlags.STDOUT_SILENCE | Gio.SubprocessFlags.STDERR_SILENCE);
    process.wait_check_async(null, (child, result) => {
        try { child.wait_check_finish(result); }
        catch (_) { print(JSON.stringify({failed: true, ticket:request.ticket})); }
    });
}

const monitor = Gio.AppInfoMonitor.get();
monitor.connect('changed', refresh);
const loop = new GLib.MainLoop(null, false);
const input = new Gio.DataInputStream({base_stream: new GioUnix.InputStream({fd: 0})});
function read() {
    input.read_line_async(GLib.PRIORITY_DEFAULT, null, (_, result) => {
        const [line] = input.read_line_finish_utf8(result);
        if (line === null) { loop.quit(); return; }
        let request;
        try { request = JSON.parse(line); launch(request); }
        catch (_) { print(JSON.stringify({failed: true, ticket:request?.ticket})); refresh(); }
        read();
    });
}
refresh();
read();
loop.run();
