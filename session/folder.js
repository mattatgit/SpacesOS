// A read-only folder snapshot. Work in a separate process so a slow folder
// never blocks the desktop. No document reads, previews or remote URI lookup.
const {Gio, GLib} = imports.gi;
const root = Gio.File.new_for_path(GLib.get_home_dir());
const flags = Gio.FileQueryInfoFlags.NOFOLLOW_SYMLINKS;
const folder = Gio.FileType.DIRECTORY;

function resolve(relative) {
    let file = root;
    if (!relative) return file;
    for (const part of relative.split('/')) {
        if (!part || part.startsWith('.')) throw new Error('Invalid folder');
        file = file.get_child(part);
        if (file.query_file_type(flags, null) !== folder) throw new Error('Unavailable');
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

function snapshot(relative) {
    const dir = resolve(relative);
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
    const iterator = dir.enumerate_children('standard::name,standard::display-name,standard::type,'
        + 'standard::is-hidden,standard::fast-content-type,standard::size', flags, null);
    const entries = [];
    for (let info; (info = iterator.next_file(null)); ) {
        if (info.get_is_hidden() || info.get_name().startsWith('.')) continue;
        const directory = info.get_file_type() === folder;
        const id = root.get_relative_path(iterator.get_child(info));
        const mime = info.get_attribute_string('standard::fast-content-type') || 'application/octet-stream';
        entries.push({id, name: info.get_display_name(), directory,
            icon: iconFor(directory, mime),
            detail: directory ? 'Folder' : GLib.format_size(info.get_size())});
    }
    iterator.close(null);
    entries.sort((a, b) => Number(b.directory) - Number(a.directory) || a.name.localeCompare(b.name));
    return {entries, places, relative};
}

try { print(JSON.stringify(snapshot(ARGV[0] || ''))); }
catch (_) { imports.system.exit(1); }
