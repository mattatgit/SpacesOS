// Home writing is opt-in. The controls studies continue to use a disposable buffer.
const writing = ARGV[0] === '--home';
imports.gi.versions.Gtk = '3.0';
const {Gio, GLib, Gtk, Gdk} = imports.gi;
const System = imports.system;
GLib.set_prgname("org.spacesos.Notes");
GLib.set_application_name("Notes");
Gtk.init(null);
// Keep the reference typeface local to this process, including on a fresh Home.
imports.gi.PangoCairo.FontMap.get_default().add_font_file(GLib.build_filenamev([
    GLib.path_get_dirname(System.programPath), "..", "..", "dock", "assets", "fonts", "InterTight-Variable.ttf"
]));
const bus = Gio.DBus.session;
const path = "/org/spacesos/Notes";
const window = new Gtk.Window({title:"Notes", default_width:480, default_height:320});
const editor = new Gtk.TextView({left_margin:18, top_margin:18, wrap_mode:Gtk.WrapMode.WORD_CHAR});
const page = new Gtk.Overlay();
const scroll = new Gtk.ScrolledWindow({hscrollbar_policy:Gtk.PolicyType.NEVER});
scroll.add(editor);
page.add(scroll);
window.add(page);
const actions = new Gio.SimpleActionGroup();
const edit = new Gio.Menu();
const menu = new Gio.Menu();
if (!writing) edit.append("Insert Timestamp", "app.timestamp");
menu.append_submenu("Edit",edit);
if (!writing) {
    const action = new Gio.SimpleAction({name:"timestamp"});
    action.connect("activate", () => {
        editor.buffer.insert_at_cursor(GLib.DateTime.new_now_local().format('%H:%M:%S') + '\n', -1);
        if (GLib.getenv("SPACES_CHECK"))
            GLib.file_set_contents(GLib.get_user_runtime_dir()+"/timestamps-"+pid, String(editor.buffer.get_line_count()-1));
    });
    actions.add_action(action);
    if (GLib.getenv("SPACES_CHECK")) {
        // Exercise multiple toplevels sharing this exact process and bus owner.
        const extra = new Gio.SimpleAction({name:"test-document"});
        extra.connect("activate", () => {
            const document = new Gtk.Window({title:"Notes", default_width:380, default_height:260});
            document.add(new Gtk.TextView());
            document.show_all();
        });
        actions.add_action(extra);
    }
}
bus.export_action_group(path, actions);
bus.export_menu_model(path+"/menus/menubar",menu);
const pid = new Gio.Credentials().get_unix_pid();
if (!writing) Gio.bus_own_name_on_connection(bus, "org.spacesos.Notes.p"+pid, Gio.BusNameOwnerFlags.NONE,null,null);

const directory = GLib.build_filenamev([GLib.path_get_dirname(System.programPath), "..", "window-controls"]);
imports.searchPath.unshift(directory);
const settings = Gtk.Settings.get_default();
settings.gtk_titlebar_double_click = "none";
function titlebar() {
    return new Gtk.HeaderBar({title:"Notes", has_subtitle:false, show_close_button:false, height_request:40});
}
const header = titlebar();
window.set_titlebar(header);
const style = window.get_style_context();
style.add_class("spaces-notes");
const css = new Gtk.CssProvider();
css.load_from_data(`
    .spaces-notes { font-family: "Inter Tight"; font-size: 14px; }
    .spaces-notes, .spaces-notes headerbar, .spaces-notes textview, .spaces-notes text {
        background: #f8f8f8; color: #171717;
    }
    .spaces-notes.dark, .spaces-notes.dark headerbar, .spaces-notes.dark textview, .spaces-notes.dark text {
        background: #505050; color: white; caret-color: white;
    }
    .spaces-notes.save-warning .titlebar { min-height: 0; border: 0; margin: 0; padding: 0; }
    .spaces-notes.save-warning label { color: inherit; }
    .spaces-notes.save-warning button {
        background: transparent; box-shadow: none; text-shadow: none;
        border: none; border-radius: 10px; min-height: 36px; margin: 4px;
        color: inherit; font-weight: 500;
    }
    .spaces-notes.save-warning button:hover { background: rgba(128,128,128,0.16); }
    .spaces-notes.save-warning button.default { background: #452af4; color: white; }
    .spaces-notes.save-warning button.default:hover { background: #371ed4; }
    .spaces-notes headerbar {
        min-height: 40px; padding: 0 8px; margin: 0; border: none; box-shadow: none;
        border-radius: 16px 16px 0 0;
    }
    .spaces-notes headerbar .title {
        font-family: "Inter Tight"; font-size: 13px; font-weight: 600;
        text-shadow: none; color: inherit;
    }
    .spaces-notes headerbar:backdrop .title { opacity: 0.60; }
    .spaces-notes, .spaces-notes decoration, .spaces-notes.folded headerbar { border-radius: 16px; }
    /* Extend the rounded header through GTK's minimum content allocation
       to meet the shadow without a hairline of wallpaper in between. */
    .spaces-notes.folded { background: transparent; }
    .spaces-notes.folded headerbar { box-shadow: 0 1px 0 #f8f8f8; }
    .spaces-notes.dark.folded headerbar { box-shadow: 0 1px 0 #505050; }
    /* A GTK resize gutter extends outside the xdg frame. The #87 plugin
       leaves this client-owned shadow alone, so match its two layers here. */
    .spaces-notes decoration {
        border: none; margin: 8px;
        box-shadow: 0 4px 26px rgba(0,0,0,0.20), 0 2px 8px rgba(0,0,0,0.14);
    }
    .spaces-notes decoration:backdrop {
        box-shadow: 0 4px 26px rgba(0,0,0,0.152), 0 2px 8px rgba(0,0,0,0.106);
    }
    .spaces-notes.fullscreen, .spaces-notes.fullscreen decoration,
    .spaces-notes.maximized, .spaces-notes.maximized decoration,
    .spaces-notes.fullscreen headerbar, .spaces-notes.maximized headerbar { border-radius: 0; box-shadow: none; margin: 0; }
`);
Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION);

let previous = null;
let full = false;
function fullscreen() { return !!(window.get_window().get_state() & Gdk.WindowState.FULLSCREEN); }
function toggleScreen() {
    if (fullscreen()) window.unfullscreen();
    else if (!previous && window.resizable) window.fullscreen();
}
function toggleFold() {
    if (full || window.is_maximized) return;
    if (previous) {
        page.show();
        window.resize(...previous);
        previous = null;
        editor.grab_focus();
    } else {
        previous = window.get_size();
        page.hide();
        window.resize(previous[0], 1);
    }
    refresh();
}
const controls = imports.controls.create(window, directory, {
    fold:toggleFold, fullscreen:toggleScreen, close:() => window.close()
});
header.pack_start(controls.group);
// GTK unmaps its custom title bar in true fullscreen. Reuse the same buttons
// in the document's overlay, with no work area or always-on input strip.
const reveal = titlebar();
reveal.valign = Gtk.Align.START;
reveal.no_show_all = true;
page.add_overlay(reveal);
// Honour the existing frame override for comparisons. Read native preferences
// when present without writing either the theme or the desktop colour scheme.
const scheme = GLib.getenv("SPACES_FRAME_STYLE");
const schema = Gio.SettingsSchemaSource.get_default()?.lookup("org.gnome.desktop.interface", true);
const desktop = schema?.has_key("color-scheme") ? new Gio.Settings({settings_schema:schema}) : null;
function refresh() {
    const dark = ["dark", "light"].includes(scheme) ? scheme === "dark"
        : settings.gtk_application_prefer_dark_theme || /-dark$/i.test(settings.gtk_theme_name)
            || desktop?.get_string("color-scheme") === "prefer-dark";
    for (const [name, enabled] of [["dark",dark],["folded",!!previous],["fullscreen",full]])
        if (enabled) style.add_class(name); else style.remove_class(name);
    scroll.margin_bottom = full || window.is_maximized ? 0 : 16;
    controls.update({dark, folded:!!previous, fullscreen:full, canFold:!window.is_maximized});
}
window.connect("window-state-event", () => {
    const now = fullscreen();
    if (now !== full) {
        full = now;
        const group = controls.group;
        group.get_parent().remove(group);
        (full ? reveal : header).pack_start(group);
        reveal.hide();
        editor.grab_focus();
    }
    refresh();
    return false;
});
// Capture before the editor handles motion for text selection. This never
// consumes the event or puts a permanent hit target over the document.
const edge = Gtk.EventControllerMotion.new(window);
edge.set_propagation_phase(Gtk.PropagationPhase.CAPTURE);
edge.connect("motion", (_, x, y) => {
    if (!full) return;
    if (y <= 3 && !reveal.visible) reveal.show();
    else if (y > 42 && !controls.expand.has_focus && !controls.close.has_focus) reveal.hide();
});
for (const key of ["deletable","resizable","is-maximized"])
    window.connect("notify::"+key,refresh);
settings.connect("notify::gtk-application-prefer-dark-theme", refresh);
settings.connect("notify::gtk-theme-name", refresh);
desktop?.connect("changed::color-scheme", refresh);
refresh();
window.connect("key-press-event", (_, event) => {
    const key = event.get_keyval()[1];
    if (key === Gdk.KEY_Tab && (event.get_state()[1] & Gdk.ModifierType.CONTROL_MASK)) {
        if (previous) {
            controls.focusFirst();
        } else if (editor.has_focus) {
            if (full) reveal.show();
            controls.focusFirst();
        } else {
            editor.grab_focus();
            if (full) reveal.hide();
        }
        return true;
    }
    if (!writing && window.is_active && !previous && key === Gdk.KEY_F6) {
        const dialog = new Gtk.MessageDialog({transient_for:window, modal:true, destroy_with_parent:true,
            text:"Document details", secondary_text:"This is a disposable Notes document.", buttons:Gtk.ButtonsType.CLOSE});
        dialog.connect("response", () => dialog.destroy());
        dialog.show_all();
        return true;
    }
    return false;
});
// A transient dialog and the editing widget retain first refusal of Escape.
window.connect_after("key-press-event", (_, event) => {
    if (!window.is_active || previous) return false;
    const key = event.get_keyval()[1];
    if (key === Gdk.KEY_F11 || (key === Gdk.KEY_Escape && fullscreen())) {
        toggleScreen();
        return true;
    }
    return false;
});
if (GLib.getenv("SPACES_CHECK")) {
    // A counter, never the contents, proves the editor receives keys after a layer closes.
    editor.buffer.connect("changed", () =>
        GLib.file_set_contents(GLib.get_user_runtime_dir()+"/characters-"+pid, String(editor.buffer.get_char_count())));
}
if (writing) {
    imports.searchPath.unshift(GLib.path_get_dirname(System.programPath));
    if (!imports.writing.attach({window, header, reveal, editor, actions, menu, edit, bus, pid, path,
            unfold:() => { if (previous) toggleFold(); }})) System.exit(0);
}
window.connect("destroy", () => Gtk.main_quit());
GLib.timeout_add(GLib.PRIORITY_DEFAULT, Number(GLib.getenv("SPACES_NOTE_DELAY")||1), () => {
    window.show_all();
    editor.grab_focus();
    if (GLib.getenv("SPACES_CHECK")) {
        const layout = editor.create_pango_layout("Notes");
        const run = layout.get_iter().get_run_readonly();
        const family = run.item.analysis.font.describe().get_family();
        GLib.file_set_contents(GLib.get_user_runtime_dir()+"/font-"+pid, family);
    }
    return GLib.SOURCE_REMOVE;
});
Gtk.main();
