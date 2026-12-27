// Home-only document controller. One process, one buffer, one menu owner.
const {Gio, GLib, Gtk, Gdk} = imports.gi;
const files = imports.noteFiles;
const here = GLib.path_get_dirname(imports.system.programPath);

function home() {
    if (GLib.getenv('SPACES_SESSION_MODE') !== 'login' || GLib.getenv('SPACES_KWIN') !== '1'
            || GLib.getenv('XDG_CURRENT_DESKTOP') !== 'SpacesKWin' || GLib.getenv('SPACES_NESTED')) return false;
    try {
        return Gio.Subprocess.new(['python3', '-B', here + '/guard.py', '--home-check'],
            Gio.SubprocessFlags.STDOUT_SILENCE | Gio.SubprocessFlags.STDERR_SILENCE).wait_check(null);
    } catch (_) { return false; }
}

function claim(bus, name) {
    const [result] = bus.call_sync('org.freedesktop.DBus', '/org/freedesktop/DBus',
        'org.freedesktop.DBus', 'RequestName', new GLib.Variant('(su)', [name, 4 /* DO_NOT_QUEUE */]),
        null, Gio.DBusCallFlags.NONE, 1500, null).deep_unpack();
    return result === 1;
}

function release(bus, id) {
    bus.call_sync('org.freedesktop.DBus', '/org/freedesktop/DBus', 'org.freedesktop.DBus',
        'ReleaseName', new GLib.Variant('(s)', [documentName(id)]), null, Gio.DBusCallFlags.NONE, 1500, null);
}

function documentName(id) {
    if (!GLib.uuid_string_is_valid(id)) throw Error('Invalid note');
    return 'org.spacesos.Notes.Document.n' + id.replaceAll('-', '');
}

function attach({window, header, reveal, editor, actions, menu, edit, bus, pid, path, unfold}) {
    if (!home()) return false;
    let id = ARGV[1] || GLib.uuid_string_random();
    if (!claim(bus, documentName(id))) {
        bus.call_sync(documentName(id), path, 'org.gtk.Actions', 'Activate',
            new GLib.Variant('(sava{sv})', ['present', [], {}]), null, Gio.DBusCallFlags.NO_AUTO_START, 1500, null);
        return false;
    }
    const buffer = editor.buffer;
    let saved = null;
    if (ARGV[1]) {
        try { saved = files.load(id); }
        catch (_) {
            const dialog = new Gtk.MessageDialog({text:'Couldn’t open this note',
                secondary_text:'Check that the original is still available as plain text in Notes.',
                buttons:Gtk.ButtonsType.CLOSE});
            dialog.run();
            dialog.destroy();
            return false;
        }
        buffer.text = saved.text;
        buffer.place_cursor(buffer.get_start_iter());
    }
    editor.right_margin = 18;
    let timer = 0, warning = null, dirty = false, deferred = false;
    // A separate destination belongs to the draft, not to one save attempt.
    // Keep the original claimed until the new file is safely published.
    let copyTarget = null;
    function updateTitle() {
        const title = files.title(buffer.text);
        header.title = reveal.title = window.title = deferred && dirty
            ? (copyTarget ? 'Unsaved copy · ' : 'Unsaved · ') + title : title;
    }
    function cancel() {
        if (timer) GLib.Source.remove(timer);
        timer = 0;
    }
    function failed(closing, changed) {
        unfold();
        if (warning) { warning.present(); return; }
        warning = new Gtk.MessageDialog({transient_for:window, modal:true, destroy_with_parent:true,
            text:copyTarget ? 'Your copy hasn’t been saved' : changed ? 'This note changed elsewhere' : 'Your changes haven’t been saved',
            secondary_text:copyTarget ? 'Retry saves a separate copy. The original stays untouched.'
                : changed ? 'Save a copy to keep your edits and leave the other version untouched.'
                : 'Check that the Notes folder is available, then retry. Your edits are still here.'});
        // A GTK-owned transient, with the same surface as the writing window.
        // A second compositor title bar would duplicate the dismissal controls.
        warning.set_titlebar(new Gtk.Box({no_show_all:true}));
        warning.get_message_area().margin_top = 14;
        const surface = warning.get_style_context();
        surface.add_class('spaces-notes');
        surface.add_class('save-warning');
        if (window.get_style_context().has_class('dark')) surface.add_class('dark');
        warning.add_button('Keep Editing', Gtk.ResponseType.CANCEL);
        if (!copyTarget) warning.add_button('Save a Copy', Gtk.ResponseType.APPLY);
        if (copyTarget || !changed)
            warning.add_button(copyTarget ? 'Retry Copy' : 'Retry', Gtk.ResponseType.ACCEPT);
        warning.set_default_response(changed && !copyTarget ? Gtk.ResponseType.APPLY : Gtk.ResponseType.ACCEPT);
        warning.connect('response', (_, response) => {
            warning.destroy();
            warning = null;
            editor.grab_focus();
            if (![Gtk.ResponseType.ACCEPT, Gtk.ResponseType.APPLY].includes(response)) {
                deferred = true;
                updateTitle();
                return;
            }
            if (response === Gtk.ResponseType.APPLY) copyTarget = GLib.uuid_string_random();
            if (flush(closing) && closing) window.close();
        });
        warning.show_all();
    }
    function flush(closing = false, automatic = false) {
        cancel();
        if (warning) return false;
        if (!dirty) return true;
        const next = copyTarget ?? id;
        let claimed = false;
        try {
            if (copyTarget) {
                claimed = claim(bus, documentName(next));
                if (!claimed) throw Error('Unavailable');
            }
            saved = files.save(next, copyTarget ? null : saved, buffer.text);
        } catch (error) {
            if (claimed) release(bus, next);
            if (!automatic || !deferred) failed(closing, error instanceof files.Changed);
            return false;
        }
        if (copyTarget) {
            release(bus, id);
            id = next;
            copyTarget = null;
        }
        dirty = deferred = false;
        updateTitle();
        return true;
    }
    window.connect('delete-event', () => !flush(true));
    updateTitle();
    const undo = [], redo = [];
    let restoring = false, last = 0;
    const snapshot = () => ({text:buffer.text, cursor:buffer.cursor_position});
    function restore(from, to) {
        if (!from.length) return;
        to.push(snapshot());
        const state = from.pop();
        restoring = true;
        buffer.text = state.text;
        buffer.place_cursor(buffer.get_iter_at_offset(state.cursor));
        editor.scroll_mark_onscreen(buffer.get_insert());
        restoring = false;
        last = 0;
        sync();
    }
    buffer.connect('begin-user-action', () => {
        const now = GLib.get_monotonic_time();
        if (!undo.length || now - last > 500000 || buffer.has_selection || redo.length) {
            undo.push(snapshot());
            if (undo.length > 60) undo.shift();
        }
        last = now;
    });
    buffer.connect('changed', () => {
        if (!restoring) redo.length = 0;
        cancel();
        dirty = !!copyTarget || buffer.text !== (saved?.text ?? '');
        if (!dirty) deferred = false;
        updateTitle();
        sync();
        if (dirty) timer = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 500, () => {
            timer = 0;
            flush(false, true);
            return GLib.SOURCE_REMOVE;
        });
    });

    function add(name, run, model, label) {
        const action = new Gio.SimpleAction({name});
        action.connect('activate', () => {
            if (warning || (name !== 'present' && !window.is_active)) return;
            if (model && !home()) return;
            if (model === edit) unfold();
            run();
        });
        actions.add_action(action);
        if (model) model.append(label, 'app.' + name);
        return action;
    }
    const file = new Gio.Menu();
    menu.prepend_submenu('File', file);
    add('present', () => { unfold(); window.present(); editor.grab_focus(); });
    add('new', () => files.launch(), file, 'New Note');
    add('save', () => flush(), file, 'Save Now');
    add('close', () => window.close(), file, 'Close Note');
    const clipboard = editor.get_clipboard('CLIPBOARD');
    const back = add('undo', () => restore(undo, redo), edit, 'Undo');
    const forward = add('redo', () => restore(redo, undo), edit, 'Redo');
    const cut = add('cut', () => buffer.cut_clipboard(clipboard, true), edit, 'Cut');
    const copy = add('copy', () => buffer.copy_clipboard(clipboard), edit, 'Copy');
    add('paste', () => buffer.paste_clipboard(clipboard, null, true), edit, 'Paste');
    add('select', () => buffer.select_range(buffer.get_end_iter(), buffer.get_start_iter()), edit, 'Select All');
    function sync() {
        back.enabled = !!undo.length;
        forward.enabled = !!redo.length;
        cut.enabled = copy.enabled = buffer.has_selection;
    }
    buffer.connect('notify::has-selection', sync);
    sync();
    window.connect('key-press-event', (_, event) => {
        const state = event.get_state()[1] & Gtk.accelerator_get_default_mod_mask();
        const key = Gdk.keyval_to_lower(event.get_keyval()[1]);
        const ctrl = Gdk.ModifierType.CONTROL_MASK;
        if (key === Gdk.KEY_z && state === (ctrl | Gdk.ModifierType.SHIFT_MASK)) restore(redo, undo);
        else if (state !== ctrl) return false;
        else if (key === Gdk.KEY_n) actions.activate_action('new', null);
        else if (key === Gdk.KEY_w) window.close();
        else if (key === Gdk.KEY_s) flush();
        else if (key === Gdk.KEY_z) restore(undo, redo);
        else if (key === Gdk.KEY_y) restore(redo, undo);
        else return false;
        return true;
    });
    return claim(bus, 'org.spacesos.Notes.Home.p' + pid);
}
