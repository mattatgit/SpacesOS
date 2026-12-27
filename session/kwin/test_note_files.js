// Launched only with a disposable HOME by check_writing.
const {Gio, GLib} = imports.gi;
const home = GLib.get_home_dir();
if (!GLib.path_get_basename(home).startsWith('notes-check-') || GLib.getenv('SPACES_LOGIN_RUNTIME') !== home)
    throw Error('Use a private test Home');
imports.searchPath.unshift(GLib.path_get_dirname(imports.system.programPath));
const files = imports.noteFiles;

function assert(value) { if (!value) throw Error('Unexpected note state'); }
function refuse(attempt) {
    try { attempt(); } catch (_) { return; }
    throw Error('Unsafe operation succeeded');
}

const versions = ['b', 'a', 'c'].map(note => ({
    note, name:'Workshop', detail:'The same opening line', modified:50
}));
files.distinguish(versions);
assert(versions.map(v => v.noteNumber).join() === '2,1,3');
files.distinguish(versions.reverse());
assert(versions.map(v => v.noteNumber).join() === '3,1,2');

const id = GLib.uuid_string_random();
const file = files.target(id);
const relative = 'Notes/' + file.get_basename();
const original = '\n  \n  Café ☀  \nA second line\n';
assert(files.title(original) === 'Café ☀');
assert(files.title(' \n \t\n') === 'Untitled Note');
refuse(() => files.load('../other'));
const first = files.save(id, null, original);
const key = files.describe(relative, file).key;
assert(files.load(id).text === original);
assert((file.query_info('unix::mode', 0, null).get_attribute_uint32('unix::mode') & 0o777) === 0o600);
refuse(() => files.save(id, null, 'collision'));
assert(files.load(id).text === original);
const next = files.save(id, first, 'A new heading');
assert(files.describe(relative, file).key === key);
refuse(() => files.save(id, first, 'old window'));
assert(files.load(id).text === next.text);
GLib.file_set_contents(file.get_path(), 'external');
refuse(() => files.save(id, next, 'overwrite'));
assert(files.load(id).text === 'external');
file.delete(null);
refuse(() => files.save(id, next, 'deleted'));
const other = home + '/other.txt';
GLib.file_set_contents(other, 'unrelated');
file.make_symbolic_link(other, null);
refuse(() => files.load(id));
refuse(() => files.save(id, next, 'link'));
refuse(() => files.save(id, null, 'link'));
assert(!files.describe(relative, file));
assert(new TextDecoder().decode(GLib.file_get_contents(other)[1]) === 'unrelated');
file.delete(null);
GLib.file_set_contents(file.get_path(), new Uint8Array([0xff, 0x00]));
refuse(() => files.load(id));
const dir = file.get_parent();
dir.move(Gio.File.new_for_path(home + '/before'), 0, null, null);
dir.make_symbolic_link(home + '/before', null);
refuse(() => files.save(GLib.uuid_string_random(), null, 'redirect'));
print('PASS Notes identity, Unicode, private mode, collision, changed/deleted file, links and invalid text');
