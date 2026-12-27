// One private GIO catalogue for the manager and the shelf. Only references,
// explicit favourites and observed use are saved. Never infer sharing from mtime.
const {Gio, GioUnix, GLib} = imports.gi;
const root = Gio.File.new_for_path(GLib.get_home_dir());
const flags = Gio.FileQueryInfoFlags.NOFOLLOW_SYMLINKS;
const folder = Gio.FileType.DIRECTORY;
const state = Gio.File.new_for_path(GLib.get_user_state_dir()).get_child('SpacesOS');
const candidate = GLib.getenv('SPACES_KWIN') === '1';
const login = candidate && GLib.getenv('SPACES_SESSION_MODE') === 'login' &&
    GLib.getenv('XDG_CURRENT_DESKTOP') === 'SpacesKWin' && !GLib.getenv('SPACES_NESTED');
if (login) imports.searchPath.unshift(GLib.path_get_dirname(imports.system.programPath) + '/kwin');
const desktopPath = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DESKTOP);
const desktopId = desktopPath && root.get_relative_path(Gio.File.new_for_path(desktopPath));
function desktopDestination(id) {
    return candidate && desktopId && (id === desktopId || id.startsWith(desktopId + '/'));
}
function sharedOnly(q) { return candidate && q.context !== 'home'; }
const fixture = state.get_child('files-fixture');
const attrs = 'standard::name,standard::display-name,standard::type,standard::is-hidden,' +
    'standard::fast-content-type,standard::size,access::can-read,unix::device,unix::inode,' +
    'unix::uid,unix::mode,time::changed,time::changed-usec,time::created,time::created-usec,time::modified,time::modified-usec';

function readJson(file) {
    return JSON.parse(new TextDecoder().decode(file.load_contents(null)[1]));
}

// Explicitly opted-in test storage only. Removing the grant revokes the
// location, its contributions and all previews without deleting any file.
function grant() {
    if (GLib.getenv('SPACES_FILES_FIXTURE') !== '1') return null;
    try {
        const data = readJson(fixture.get_child('.access.json'));
        if (data.access === true && fixture.query_file_type(flags, null) === folder) return data;
    } catch (_) {}
    return null;
}

function resolve(relative, space = 'home', leaf = false) {
    if (space !== 'home' && (space !== 'ithos' || !grant())) throw Error('No access');
    let file = space === 'home' ? root : fixture;
    if (!relative) return file;
    if (space === 'home' && desktopDestination(relative)) throw Error('Unavailable');
    const parts = relative.split('/');
    for (const [i, part] of parts.entries()) {
        if (!part || part.startsWith('.') || part.includes('\0')) throw Error('Invalid folder');
        file = file.get_child(part);
        const type = file.query_file_type(flags, null);
        if (type !== folder && !(leaf && i === parts.length - 1 && type === Gio.FileType.REGULAR))
            throw Error('Unavailable');
    }
    return file;
}

function iconFor(directory, mime) {
    const base = GLib.getenv('SPACES_CURSOR_PATH') + '/Adwaita/scalable/';
    const name = Gio.content_type_get_generic_icon_name(mime) || 'text-x-generic';
    const file = directory ? 'places/folder' : 'mimetypes/' + name;
    const icon = base + file + '.svg';
    if (GLib.file_test(icon, GLib.FileTest.IS_REGULAR)) return GLib.filename_to_uri(icon, null);
    return GLib.filename_to_uri(base + 'mimetypes/text-x-generic.svg', null);
}


function describe(file, info, space) {
    const directory = info.get_file_type() === folder;
    if ((!directory && info.get_file_type() !== Gio.FileType.REGULAR) ||
        info.get_is_hidden() || info.get_name().startsWith('.') ||
        !info.get_attribute_boolean('access::can-read')) return null;
    const id = (space === 'home' ? root : fixture).get_relative_path(file);
    if (space === 'home' && desktopDestination(id)) return null;
    const mime = info.get_attribute_string('standard::fast-content-type') || 'application/octet-stream';
    const identity = info.get_attribute_uint32('unix::device') + ':' + info.get_attribute_uint64('unix::inode');
    const key = [space, identity, info.get_attribute_uint64('time::created'),
        info.get_attribute_uint32('time::created-usec')].join(':');
    const modified = info.get_attribute_uint64('time::modified') + info.get_attribute_uint32('time::modified-usec') / 1e6;
    // A poster key is a versioned reference, never an image preview or a path.
    const video = !directory && space === 'home' && info.get_size() > 0 &&
        /\.mp4$/i.test(id) && mime === 'video/mp4';
    const poster = video ? [key, info.get_size(), info.get_attribute_uint64('time::modified'),
        info.get_attribute_uint32('time::modified-usec'), info.get_attribute_uint64('time::changed'),
        info.get_attribute_uint32('time::changed-usec')].join(':') : '';
    const image = /^image\/(png|jpeg|webp|gif|bmp)$/.test(mime) && info.get_size() <= 64000000;
    const note = login && space === 'home' && !directory && id.startsWith('Notes/')
        ? imports.noteFiles.describe(id, file) : null;
    return {id, key, identity, space, video, poster, directory, name: info.get_display_name(), mime,
        owner: info.get_attribute_uint32('unix::uid'), readable: true, modified,
        icon: iconFor(directory, mime), image: image ? file.get_uri() : '',
        detail: directory ? 'Folder' : GLib.format_size(info.get_size()), ...note};
}

function checked(ref) {
    const file = resolve(ref.id, ref.space, true);
    const row = describe(file, file.query_info(attrs, flags, null), ref.space);
    if (!row || row.key !== ref.key) throw Error('Changed file');
    return row;
}

function distinguishNotes(rows) {
    return login ? imports.noteFiles.distinguish(rows) : rows;
}

function entries(relative, space) {
    if (login && space === 'home' && relative === 'Notes' && !root.get_child('Notes').query_exists(null))
        return [];
    const dir = resolve(relative, space);
    const iterator = dir.enumerate_children(attrs, flags, null);
    const rows = [];
    try {
        for (let info; (info = iterator.next_file(null)); ) {
            const row = describe(iterator.get_child(info), info, space);
            if (row) rows.push(row);
        }
    } finally { iterator.close(null); }
    return distinguishNotes(rows).sort((a,b) => Number(b.directory) - Number(a.directory)
        || a.name.localeCompare(b.name) || (a.note && b.note
            ? a.modified - b.modified || a.note.localeCompare(b.note) : 0));
}

function places() {
    const places = [{name: 'Home', id: ''}];
    for (const name of ['DOCUMENTS', 'DOWNLOAD', 'PICTURES', 'MUSIC', 'VIDEOS', 'DESKTOP']) {
        const path = GLib.get_user_special_dir(GLib.UserDirectory['DIRECTORY_' + name]);
        if (!path || (candidate && name === 'DESKTOP')) continue;
        const child = Gio.File.new_for_path(path);
        const id = root.get_relative_path(child);
        if (!id || places.some(p => p.id === id)) continue;
        try { resolve(id); } catch (_) { continue; }
        places.push({name: candidate && name === 'DOWNLOAD' ? 'Downloads' : child.get_basename(), id});
    }
    if (login && downloads && !places.some(p => p.id === downloads.id))
        places.push({name:'Downloads', id:downloads.id});
    if (login && !places.some(p => p.id === 'Notes')) places.push({name:'Notes', id:'Notes'});
    return places;
}

const reference = ({id, key, space}) => ({id, key, space});
function library(q) {
    const record = state.get_child(sharedOnly(q) ? "shared-files.json" : "files.json");
    const data = record.query_exists(null) ? readJson(record) : {favourites: [], recent: []};
    return { ...data, record };
}

function save(data) {
    GLib.mkdir_with_parents(state.get_path(), 0o700);
    const {record, ...collections} = data;
    record.replace_contents(JSON.stringify(collections), null, false,
        Gio.FileCreateFlags.PRIVATE | Gio.FileCreateFlags.REPLACE_DESTINATION, null);
}

function validRefs(refs) {
    const rows = [];
    for (const ref of refs) {
        try { rows.push({...checked(ref), used: ref.used}); } catch (_) {}
    }
    return distinguishNotes(rows);
}

function shared(access) {
    const rows = [];
    for (const item of access?.contributions || []) {
        if (!item.by || item.by === 'me' || !(item.when > 0)) continue;
        try {
            const file = resolve(item.id, 'ithos', true);
            const row = describe(file, file.query_info(attrs, flags, null), 'ithos');
            if (row && !row.directory) rows.push({...row, by: item.by, contributed: item.when});
        } catch (_) {}
    }
    return rows.sort((a,b) => b.contributed - a.contributed);
}

let screen;
function inHome() {
    if (candidate) {
        if (!login) return false;
        // Same locked Home, desktop identity and compositor PID checks as
        // the application launcher. Only the login supplies this shell path.
        const shell = GLib.getenv('SPACES_SESSION_QML');
        if (!shell) return false;
        const check = GLib.build_filenamev([GLib.path_get_dirname(shell), '..', 'session', 'kwin', 'guard.py']);
        return Gio.Subprocess.new(['python3', '-B', check, '--home-check'],
            Gio.SubprocessFlags.STDOUT_SILENCE | Gio.SubprocessFlags.STDERR_SILENCE).wait_check(null);
    }
    if (!screen) {
        imports.gi.versions.Gtk = '3.0';
        const {Gtk, Libxfce4windowing: Xfw} = imports.gi;
        if (!Gtk.init_check(null)[0]) return false;
        screen = Xfw.Screen.get_default();
    }
    return screen.get_workspace_manager().list_workspace_groups()[0]?.get_active_workspace()?.get_name() === 'Home';
}

function launch(row) {
    if (!inHome()) throw Error('Inactive Home');
    if (row.directory || row.space !== 'home' ||
        /desktop|executable|shellscript|sharedlib/.test(row.mime)) throw Error('No handler');
    if (login && row.note) { imports.noteFiles.launch(row.note); return; }
    const app = Gio.AppInfo.get_default_for_type(row.mime, false);
    if (!app?.should_show() || !app.get_id()?.endsWith('.desktop') ||
        !app.get_id().match(/^[\w.\-]+$/) || app.get_id().startsWith('-')) throw Error('No handler');
    const file = resolve(row.id, row.space, true);
    if (candidate && (file.query_info('unix::mode', flags, null).get_attribute_uint32('unix::mode') & 0o111))
        throw Error('Executable');
    const process = Gio.Subprocess.new(['gtk-launch', app.get_id(), file.get_uri()],
        Gio.SubprocessFlags.STDOUT_SILENCE | Gio.SubprocessFlags.STDERR_SILENCE);
    process.wait_check(null);
}

function use(data,row) {
    if (row.directory || (downloads && row.space === 'home' && row.id.startsWith(downloads.id + '/')
        && /\.(part|crdownload|tmp|download)$/i.test(row.id))) return;
    data.recent = [{...reference(row), used: Date.now()}, ...data.recent.filter(r => r.key !== row.key)].slice(0,100);
    save(data);
}

// Only direct, final output files in this user's XDG Downloads qualify.
// Do not scan old downloads, watch the whole home or infer activity from mtime.
let downloads = null;
function watchDownloads() {
    const path = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DOWNLOAD)
        || GLib.build_filenamev([root.get_path(), 'Downloads']);
    const dir = Gio.File.new_for_path(path);
    const id = root.get_relative_path(dir);
    if (!id || desktopDestination(id) || id.split('/').some(part => part.startsWith('.'))) return;
    if (!dir.query_exists(null)) {
        resolve(id.split('/').slice(0, -1).join('/'));
        if (dir.get_basename().startsWith('.')) return;
        dir.make_directory(null);
    }
    resolve(id);
    const monitor = dir.monitor_directory(Gio.FileMonitorFlags.WATCH_MOVES, null);
    downloads = {dir, id, monitor};
    monitor.connect('changed', (_, source, dest, event) => {
        // Firefox and Chromium complete by renaming a partial. The empty
        // placeholders and CHANGES_DONE_HINT events also occur on cancellation.
        if (event !== Gio.FileMonitorEvent.RENAMED || !dest ||
            !/\.(part|crdownload)$/i.test(source.get_basename())) return;
        try { completed(dest); } catch (_) { /* vanished or no longer authorised */ }
    });
}

function completed(file) {
    if (!downloads || !file.get_parent()?.equal(downloads.dir) ||
        /\.(part|crdownload|tmp|download)$/i.test(file.get_basename())) return;
    const target = resolve(root.get_relative_path(file), 'home', true);
    const info = target.query_info(attrs, flags, null);
    const row = describe(target, info, 'home');
    if (!row || row.directory || info.get_size() === 0) return;
    const data = library({context:'home'});
    if (data.recent.some(r => r.key === row.key)) return;
    use(data, row);
    print(JSON.stringify({downloadsChanged:true}));
}

// Only successful Home saves contribute, including saves made while the
// manager is closed. Resolve the live file again before recording any use.
let noteMonitor;
function watchNotes() {
    const dir = imports.noteFiles.receipts();
    function receive(marker) {
        const uuid = marker.get_basename();
        if (!GLib.uuid_string_is_valid(uuid)) return;
        try {
            const target = resolve('Notes/Note-' + uuid + '.txt', 'home', true);
            const row = describe(target, target.query_info(attrs, flags, null), 'home');
            if (row?.note !== uuid) return;
            use(library({context:'home'}), row);
            print(JSON.stringify({notesChanged:true}));
        } finally { marker.delete(null); }
    }
    noteMonitor = dir.monitor_directory(Gio.FileMonitorFlags.WATCH_MOVES, null);
    noteMonitor.connect('changed', (_, file, dest, event) => {
        if (event !== Gio.FileMonitorEvent.RENAMED && event !== Gio.FileMonitorEvent.CHANGES_DONE_HINT) return;
        try { receive(dest || file); } catch (_) {}
    });
    const reader = dir.enumerate_children('standard::name', flags, null);
    try {
        for (let info; (info = reader.next_file(null));)
            try { receive(reader.get_child(info)); } catch (_) {}
    } finally { reader.close(null); }
}

// Only the login supervisor publishes these receipts. No scan of old PNGs,
// Pictures watch, clipboard action or request to the compositor is involved.
let captureMonitor = null;
function watchCaptures() {
    const runtime = GLib.getenv('SPACES_LOGIN_RUNTIME');
    if (!runtime) return;
    const dir = Gio.File.new_for_path(runtime).get_child('capture-events');
    const pictures = Gio.File.new_for_path(GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_PICTURES)
        || GLib.build_filenamev([root.get_path(), 'Pictures'])).get_child('Screenshots');
    function drain() {
        const events = [];
        const reader = dir.enumerate_children('standard::name,standard::type', flags, null);
        try {
            for (let entry; (entry = reader.next_file(null));)
                if (/^\d+$/.test(entry.get_name()) && entry.get_file_type() === Gio.FileType.REGULAR)
                    events.push(entry.get_name());
        } finally { reader.close(null); }
        for (const id of events.sort((a,b) => Number(a)-Number(b))) {
            const marker = dir.get_child(id);
            let saved = false;
            try {
                const name = new TextDecoder().decode(marker.load_contents(null)[1]);
                marker.delete(null);
                if (!inHome()) continue;
                if (name === 'error') { print(JSON.stringify({capture:'failed'})); continue; }
                if (!/^Screenshot \d{4}-\d\d-\d\d \d\d\.\d\d\.\d\d\.\d{3} [0-9a-f]{10}\.png$/.test(name)) continue;
                const relative = root.get_relative_path(pictures.get_child(name));
                if (!relative) continue;
                const target = resolve(relative, 'home', true);
                const info = target.query_info(attrs, flags, null);
                const row = describe(target, info, 'home');
                if (!row?.image || !info.get_size() || row.directory) throw Error('Missing image');
                saved = true;
                const data = library({context:'home'});
                if (!data.recent.some(ref => ref.key === row.key)) use(data,row);
                print(JSON.stringify({capture:'saved', downloadsChanged:true}));
            } catch (_) { print(JSON.stringify({capture:saved ? 'unlisted' : 'unavailable'})); }
        }
    }
    captureMonitor = dir.monitor_directory(Gio.FileMonitorFlags.WATCH_MOVES, null);
    captureMonitor.connect('changed', (_, source, dest, event) => {
        if (event === Gio.FileMonitorEvent.RENAMED && dest) drain();
    });
    drain();
}

function destination(name) {
    if (!downloads || !name || /[\\/\x00-\x1f\x7f]/.test(name) || name.startsWith('.'))
        throw Error('Invalid name');
    const dir = resolve(downloads.id);
    const dot = name.lastIndexOf('.');
    const stem = dot > 0 ? name.slice(0, dot) : name;
    const suffix = dot > 0 ? name.slice(dot) : '';
    // The messaging service still publishes with persist_noclobber. A race
    // after this suggestion fails safely and is reported inline.
    for (let n = 0; n < 1000; n++) {
        const file = dir.get_child(n ? stem + ' (' + n + ')' + suffix : name);
        if (file.query_file_type(flags, null) === Gio.FileType.UNKNOWN) return file.get_uri();
    }
    throw Error('No free name');
}

function action(q, data) {
    if (q.op === 'external') {
        if (candidate) throw Error('External applications are unavailable in the candidate');
        if (q.context !== 'home' || q.location !== 'home' || !inHome()) throw Error('Not Home');
        const path = resolve(q.relative, q.location);
        Gio.Subprocess.new(['nautilus', '--new-window', path.get_uri()],
            Gio.SubprocessFlags.STDOUT_SILENCE | Gio.SubprocessFlags.STDERR_SILENCE);
        return {opened:true};
    }
    if (!q.ref) return {};
    const row = checked(q.ref);
    const file = resolve(row.id, row.space, true);
    switch (q.op) {
    case 'star':
    case 'earlier':
    case 'later': {
        const list = data.favourites;
        const index = list.findIndex(r => r.key === row.key);
        if (q.op === 'star') {
            if (index < 0) list.push(reference(row));
            else list.splice(index, 1);
        } else if (index >= 0) {
            const next = Math.max(0, index + (q.op === 'earlier' ? -1 : 1));
            list.splice(next, 0, list.splice(index, 1)[0]);
        }
        save(data);
        break;
    }
    case 'open':
    case 'offer':
        if (q.context !== 'home' || row.space !== 'home' || row.directory)
            throw Error('No shared transfer');
        if (q.op === 'offer') return {offer: {...row, uri: file.get_uri()}};
        launch(row);
        use(data,row);
        return {opened: true};
    case 'used': use(data,row); break;
    case 'preview': {
        let text = '';
        if (row.mime.startsWith('text/')) {
            const stream = file.read(null);
            try { text = new TextDecoder().decode(stream.read_bytes(16384, null).get_data()); }
            finally { stream.close(null); }
        }
        if (row.mime.startsWith('image/')) {
            if (!row.image) return {preview:{...row, problem:'Unsupported image format or file over 64 MB.'}};
            // Read only the header here. Qt decodes asynchronously at a bounded size.
            let width, height;
            try { [,width,height] = imports.gi.GdkPixbuf.Pixbuf.get_file_info(file.get_path()); } catch (_) {}
            if (!(width > 0 && height > 0) || width * height > 100000000)
                return {preview:{...row, image:'', problem:'Damaged image or dimensions too large.'}};
            Object.assign(row, {width,height});
        }
        if (text || row.image || row.video) use(data,row);
        return {preview: {...row, text}};
    }
    }
    return {};
}

function snapshot(q) {
    const restricted = sharedOnly(q);
    if (restricted && (q.context !== 'ithos' || q.location !== 'ithos'
        || [q.ref, q.preview, ...(q.validate || [])].some(ref => ref && ref.space !== 'ithos')))
        throw Error('Inactive Space');
    const data = library(q);
    const access = grant();
    let extra = {}, rows = [], unavailable = false;
    try { extra = action(q,data); } catch (_) {
        extra.error = q.op === 'open' ? 'No available local application for this file.' : 'File changed or access ended.';
    }
    if (q.browse) {
        try { rows = entries(q.relative, q.location); } catch (_) { unavailable = true; }
    }
    if (q.preview && !extra.preview && !extra.error) {
        try {
            const current = checked(q.preview);
            if (current.modified !== q.preview.modified || (q.preview.poster && current.poster !== q.preview.poster)) extra.clearPreview = true;
        } catch (_) { extra.clearPreview = true; }
    }
    if (q.validate) extra.validated = validRefs(q.validate);
    return {...extra, entries: rows, unavailable, places: restricted ? [] : places(), fixture: !!access,
        recent: validRefs(data.recent), favourites: validRefs(data.favourites), shared: shared(access)};
}

// Yield between directories so navigation or revocation can supersede a search.
let searchSource = 0;
function search(q) {
    const pending = [];
    for (const space of sharedOnly(q) ? ['ithos'] : ['home','ithos']) {
        if ((!q.here || q.context === space) && (space === 'home' || grant())) pending.push([space,'']);
    }
    const rows = [], needle = q.query.toLocaleLowerCase();
    searchSource = GLib.idle_add(GLib.PRIORITY_DEFAULT_IDLE, () => {
        if (pending.length && rows.length < 500) {
            const [space, path] = pending.shift();
            try {
                for (const row of entries(path, space)) {
                    if (row.directory) pending.push([space, row.id]);
                    if (row.name.toLocaleLowerCase().includes(needle)) rows.push(row);
                    if (rows.length >= 500) break;
                }
            } catch (_) {}
            return GLib.SOURCE_CONTINUE;
        }
        print(JSON.stringify({serial:q.serial, results:validRefs(rows), limited:rows.length >= 500}));
        searchSource = 0;
        return GLib.SOURCE_REMOVE;
    });
}

function serve() {
    const loop = new GLib.MainLoop(null, false);
    if (login) {
        const locker = 'org.freedesktop.ScreenSaver';
        Gio.DBus.session.signal_subscribe(locker, locker, 'ActiveChanged', '/ScreenSaver', null,
            Gio.DBusSignalFlags.NONE, (_bus, _name, _path, _interface, _signal, args) => {
                if (args.deep_unpack()[0]) print(JSON.stringify({locked:true}));
            });
        try { watchDownloads(); } catch (_) { /* Other locations remain usable. */ }
        try { watchNotes(); } catch (_) { /* Files can still open existing notes. */ }
        try { watchCaptures(); } catch (_) { /* No channel in older test harnesses. */ }
    }
    const input = new Gio.DataInputStream({base_stream:new GioUnix.InputStream({fd:0})});
    function read() {
        input.read_line_async(GLib.PRIORITY_DEFAULT, null, (_, result) => {
            const [line] = input.read_line_finish_utf8(result);
            if (line === null) { loop.quit(); return; }
            let q;
            try {
                q = JSON.parse(line);
                // A kept viewer outlives the browser. Its replies must neither
                // supersede a search nor reuse the browser's preview slot.
                if (q.viewer) {
                    try {
                        if (!login || q.context !== 'home' || q.ref.space !== 'home')
                            throw Error('Inactive viewer');
                        const row = checked(q.ref);
                        if (!(row.image || row.video)) throw Error('Unsupported preview');
                        if (q.op === 'watch') {
                            if (row.modified !== q.ref.modified || row.poster !== q.ref.poster)
                                throw Error('Replaced file');
                        } else {
                            if (!['preview','star'].includes(q.op) || !inHome()) throw Error('Inactive Home');
                            const data = library(q);
                            const result = action(q, data);
                            print(JSON.stringify({...result, viewer:q.viewer, favourites:validRefs(data.favourites)}));
                        }
                    } catch (_) { print(JSON.stringify({viewer:q.viewer, failed:true})); }
                    read(); return;
                }
                if (q.op === 'destination') {
                    let url = '';
                    try { if (login && q.context === 'home') url = destination(q.name); } catch (_) {}
                    print(JSON.stringify({destination:q.token, url}));
                    read(); return;
                }
                if (q.op === 'saved') {
                    try { if (login && q.context === 'home') completed(Gio.File.new_for_uri(q.url)); } catch (_) {}
                    read(); return;
                }
                if (searchSource) { GLib.Source.remove(searchSource); searchSource = 0; }
                if (q.op === 'pause') { read(); return; }
                const data = snapshot(q);
                print(JSON.stringify({...data, serial:q.serial}));
                if (q.search && !q.validate && !data.offer && !data.opened) search(q);
            } catch (_) { print(JSON.stringify({serial:q?.serial, failed:true})); }
            read();
        });
    }
    read();
    loop.run();
}

if (ARGV[0] === '--serve') serve();
else {
    try {
        const relative = ARGV[0] || '';
        print(JSON.stringify({entries:entries(relative,'home'), places:places(), relative}));
    } catch (_) { imports.system.exit(1); }
}
