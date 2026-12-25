// One private GIO catalogue for the manager and the shelf. Only references,
// explicit favourites and observed use are saved. Never infer sharing from mtime.
const {Gio, GioUnix, GLib} = imports.gi;
const root = Gio.File.new_for_path(GLib.get_home_dir());
const flags = Gio.FileQueryInfoFlags.NOFOLLOW_SYMLINKS;
const folder = Gio.FileType.DIRECTORY;
const state = Gio.File.new_for_path(GLib.get_user_state_dir()).get_child('SpacesOS');
const candidate = GLib.getenv('SPACES_KWIN') === '1';
function sharedOnly(q) { return candidate && q.context !== 'home'; }
const fixture = state.get_child('files-fixture');
const attrs = 'standard::name,standard::display-name,standard::type,standard::is-hidden,' +
    'standard::fast-content-type,standard::size,access::can-read,unix::device,unix::inode,' +
    'unix::uid,time::created,time::created-usec,time::modified,time::modified-usec';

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
    const mime = info.get_attribute_string('standard::fast-content-type') || 'application/octet-stream';
    const identity = info.get_attribute_uint32('unix::device') + ':' + info.get_attribute_uint64('unix::inode');
    const key = [space, identity, info.get_attribute_uint64('time::created'),
        info.get_attribute_uint32('time::created-usec')].join(':');
    const modified = info.get_attribute_uint64('time::modified') + info.get_attribute_uint32('time::modified-usec') / 1e6;
    const image = /^image\/(png|jpeg|webp|gif|bmp)$/.test(mime) && info.get_size() <= 64000000;
    return {id, key, identity, space, directory, name: info.get_display_name(), mime,
        owner: info.get_attribute_uint32('unix::uid'), readable: true, modified,
        icon: iconFor(directory, mime), image: image ? file.get_uri() : '',
        detail: directory ? 'Folder' : GLib.format_size(info.get_size())};
}

function checked(ref) {
    const file = resolve(ref.id, ref.space, true);
    const row = describe(file, file.query_info(attrs, flags, null), ref.space);
    if (!row || row.key !== ref.key) throw Error('Changed file');
    return row;
}

function entries(relative, space) {
    const dir = resolve(relative, space);
    const iterator = dir.enumerate_children(attrs, flags, null);
    const rows = [];
    try {
        for (let info; (info = iterator.next_file(null)); ) {
            const row = describe(iterator.get_child(info), info, space);
            if (row) rows.push(row);
        }
    } finally { iterator.close(null); }
    return rows.sort((a,b) => Number(b.directory) - Number(a.directory) || a.name.localeCompare(b.name));
}

function places() {
    const places = [{name: 'Home', id: ''}];
    for (const name of ['DOCUMENTS', 'DOWNLOAD', 'PICTURES', 'MUSIC', 'VIDEOS', 'DESKTOP']) {
        const path = GLib.get_user_special_dir(GLib.UserDirectory['DIRECTORY_' + name]);
        if (!path) continue;
        const child = Gio.File.new_for_path(path);
        const id = root.get_relative_path(child);
        if (!id || places.some(p => p.id === id)) continue;
        try { resolve(id); } catch (_) { continue; }
        places.push({name: child.get_basename(), id});
    }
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
    return rows;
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
    if (!screen) {
        imports.gi.versions.Gtk = '3.0';
        const {Gtk, Libxfce4windowing: Xfw} = imports.gi;
        if (!Gtk.init_check(null)[0]) return false;
        screen = Xfw.Screen.get_default();
    }
    return screen.get_workspace_manager().list_workspace_groups()[0]?.get_active_workspace()?.get_name() === 'Home';
}

function launch(row) {
    if (candidate) throw Error('External applications are unavailable in the candidate');
    if (!inHome()) throw Error('Inactive Home');
    if (row.directory || row.space !== 'home' ||
        /desktop|executable|shellscript|sharedlib/.test(row.mime)) throw Error('No handler');
    const app = Gio.AppInfo.get_default_for_type(row.mime, false);
    if (!app?.should_show() || !app.get_id()?.endsWith('.desktop') ||
        !app.get_id().match(/^[\w.\-]+$/) || app.get_id().startsWith('-')) throw Error('No handler');
    const file = resolve(row.id, row.space, true);
    const process = Gio.Subprocess.new(['gtk-launch', app.get_id(), file.get_uri()],
        Gio.SubprocessFlags.STDOUT_SILENCE | Gio.SubprocessFlags.STDERR_SILENCE);
    process.wait_check(null);
}

function use(data,row) {
    if (row.directory) return;
    data.recent = [{...reference(row), used: Date.now()}, ...data.recent.filter(r => r.key !== row.key)].slice(0,100);
    save(data);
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
        if (text || row.image) use(data,row);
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
            if (current.modified !== q.preview.modified) extra.clearPreview = true;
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
    const input = new Gio.DataInputStream({base_stream:new GioUnix.InputStream({fd:0})});
    function read() {
        input.read_line_async(GLib.PRIORITY_DEFAULT, null, (_, result) => {
            const [line] = input.read_line_finish_utf8(result);
            if (line === null) { loop.quit(); return; }
            let q;
            try {
                q = JSON.parse(line);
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
