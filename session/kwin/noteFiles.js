// Shared by the Home editor and the Files worker. Neither titles nor paths
// from the UI are used as file names. Other text documents keep their handler.
const {Gio, GLib} = imports.gi;
const root = Gio.File.new_for_path(GLib.get_home_dir()).get_child('Notes');
const flags = Gio.FileQueryInfoFlags.NOFOLLOW_SYMLINKS;
const uid = new Gio.Credentials().get_unix_user();
const attrs = 'standard::type,unix::uid,unix::mode,unix::nlink,unix::device,unix::inode,' +
    'time::changed,time::changed-usec,etag::value';
const encoder = new TextEncoder();

var Changed = class Changed extends Error {};

function launch(id = '') {
    if (id && !GLib.uuid_string_is_valid(id)) throw Error('Invalid note');
    const script = GLib.build_filenamev([GLib.path_get_dirname(GLib.getenv('SPACES_SESSION_QML')),
        '..', 'session', 'kwin', 'notes.js']);
    Gio.Subprocess.new(['gjs', script, '--home', id],
        Gio.SubprocessFlags.STDOUT_SILENCE | Gio.SubprocessFlags.STDERR_SILENCE);
}

function title(text) {
    const line = text.trimStart().split('\n', 1)[0].trimEnd() || 'Untitled Note';
    const chars = Array.from(line.slice(0, 144));
    return chars.length > 70 ? chars.slice(0, 69).join('') + '…' : line;
}

function directory(create) {
    if (create && !root.query_exists(null)) {
        try { root.make_directory(null); root.set_attribute_uint32('unix::mode', 0o700, flags, null); }
        catch (e) { if (!e.matches(Gio.IOErrorEnum, Gio.IOErrorEnum.EXISTS)) throw e; }
    }
    const info = root.query_info(attrs, flags, null);
    if (info.get_file_type() !== Gio.FileType.DIRECTORY || info.get_attribute_uint32('unix::uid') !== uid ||
        (info.get_attribute_uint32('unix::mode') & 0o022)) throw Error('Unsafe Notes folder');
}

function version(file) {
    const info = file.query_info(attrs, flags, null);
    if (info.get_file_type() !== Gio.FileType.REGULAR || info.get_attribute_uint32('unix::uid') !== uid ||
        info.get_attribute_uint32('unix::nlink') !== 1 || (info.get_attribute_uint32('unix::mode') & 0o111))
        throw Error('Unsafe note');
    return ['unix::device','unix::inode','time::changed','time::changed-usec','etag::value']
        .map(k => info.get_attribute_as_string(k)).join(':');
}

function describe(id, file) {
    const uuid = /^Notes\/Note-([a-f0-9-]+)\.txt$/.exec(id)?.[1];
    if (!uuid || !GLib.uuid_string_is_valid(uuid)) return null;
    try {
        directory(false);
        version(file);
        // Bound the work in directory listings even for a large external edit.
        const stream = file.read(null);
        let prefix;
        try { prefix = new TextDecoder().decode(stream.read_bytes(8192, null).get_data()); }
        finally { stream.close(null); }
        const lines = prefix.split('\n').map(line => line.trim()).filter(Boolean);
        return {note:uuid, key:'home:note:' + uuid, name:title(prefix),
            detail:lines[1]?.slice(0, 80) || 'Note', mime:'text/plain'};
    } catch (_) { return null; }
}

// A compact tile may show only the start of the excerpt. Number ambiguous
// versions oldest first, independent of the listing order or recent use.
// The reference breaks timestamp ties internally and never becomes a label.
function distinguish(rows) {
    const groups = new Map();
    for (const row of rows) {
        if (!row.note) continue;
        const key = JSON.stringify([row.name, row.detail.slice(0, 8)]);
        if (!groups.has(key)) groups.set(key, []);
        groups.get(key).push(row);
    }
    for (const group of groups.values()) {
        if (group.length < 2) continue;
        group.sort((a, b) => a.modified - b.modified || a.note.localeCompare(b.note));
        group.forEach((row, index) => row.noteNumber = index + 1);
    }
    return rows;
}

function target(id) {
    if (!GLib.uuid_string_is_valid(id)) throw Error('Invalid note');
    return root.get_child('Note-' + id + '.txt');
}

function load(id) {
    directory(false);
    const file = target(id);
    const stamp = version(file);
    const [, bytes, etag] = file.load_contents(null);
    const text = new TextDecoder('utf-8', {fatal:true}).decode(bytes);
    if (!etag || text.includes('\0') || stamp !== version(file)) throw Error('Unreadable note');
    return {id, text, stamp, etag};
}

function save(id, prior, text) {
    directory(!prior);
    const file = target(id);
    const bytes = encoder.encode(text);
    let etag;
    if (!prior) {
        // Publish a complete private file. A collision must fail, never replace.
        const temp = root.get_child('.writing-' + GLib.uuid_string_random());
        temp.create(Gio.FileCreateFlags.PRIVATE, null).close(null);
        try {
            [, etag] = temp.replace_contents(bytes, null, false, Gio.FileCreateFlags.PRIVATE, null);
            temp.move(file, Gio.FileCopyFlags.NO_FALLBACK_FOR_MOVE, null, null);
        } catch (e) {
            try { temp.delete(null); } catch (_) {}
            throw e;
        }
    } else {
        // Detect replacement, link substitution and even edits with restored
        // modification times. GIO checks the expected etag again on replace.
        const current = load(id);
        if (prior.id !== id || prior.stamp !== current.stamp || prior.text !== current.text)
            throw new Changed();
        try {
            [, etag] = file.replace_contents(bytes, prior.etag, false,
                Gio.FileCreateFlags.PRIVATE | Gio.FileCreateFlags.REPLACE_DESTINATION, null);
        } catch (error) {
            if (error.matches?.(Gio.IOErrorEnum, Gio.IOErrorEnum.WRONG_ETAG)) throw new Changed();
            throw error;
        }
    }
    const saved = load(id);
    if (saved.etag !== etag || saved.text !== text) throw new Changed();
    // Files is the single writer of Recents. Never put text or titles on
    // the receipt channel, or treat a delayed UI refresh as a failed save.
    try {
        const dir = receipts();
        dir.get_child(id).replace_contents('1', null, false,
            Gio.FileCreateFlags.PRIVATE | Gio.FileCreateFlags.REPLACE_DESTINATION, null);
    } catch (_) {}
    return saved;
}

function receipts() {
    const dir = Gio.File.new_for_path(GLib.getenv('SPACES_LOGIN_RUNTIME')).get_child('note-events');
    GLib.mkdir_with_parents(dir.get_path(), 0o700);
    return dir;
}
