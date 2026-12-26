// A single disposable Notes document per process and unique bus connection.
imports.gi.versions.Gtk = '3.0';
const {Gio, GLib, Gtk, Gdk} = imports.gi;
const System = imports.system;
GLib.set_prgname("org.spacesos.Notes");
GLib.set_application_name("Notes");
Gtk.init(null);
const bus = Gio.DBus.session;
const path = "/org/spacesos/Notes";
const window = new Gtk.Window({title:"Notes", default_width:480, default_height:320});
const editor = new Gtk.TextView({left_margin:18, top_margin:18, wrap_mode:Gtk.WrapMode.WORD_CHAR});
window.add(editor);
const actions = new Gio.SimpleActionGroup();
const edit = new Gio.Menu();
const menu = new Gio.Menu();
edit.append("Insert Timestamp", "app.timestamp");
menu.append_submenu("Edit",edit);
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
bus.export_action_group(path, actions);
bus.export_menu_model(path+"/menus/menubar",menu);
const pid = new Gio.Credentials().get_unix_pid();
Gio.bus_own_name_on_connection(bus, "org.spacesos.Notes.p"+pid, Gio.BusNameOwnerFlags.NONE,null,null);

const header = new Gtk.HeaderBar({title:"Notes", show_close_button:false, height_request:40});
window.set_titlebar(header);
const css = new Gtk.CssProvider();
css.load_from_data(`* { font-family: "Inter Tight"; font-size:14px; }
headerbar .title { font-weight:600; }
headerbar.folded { border-bottom-width:0; box-shadow:none; border-radius:10px; }
headerbar { min-height: 40px; padding: 0 8px; background: #fafafa; color:#171717; } headerbar button { border: none; padding:0; margin:0; min-width:20px; min-height:24px; background:none; box-shadow:none; } headerbar button:hover { background:#d5d5d5; }`);
Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION);
const controls = new Gtk.Box({spacing:0});
header.pack_start(controls);
function button(icon, name, fn) {
    const b = new Gtk.Button({tooltip_text:name, focus_on_click:false, valign:Gtk.Align.CENTER});
    b.add(Gtk.Image.new_from_pixbuf(imports.gi.Rsvg.Handle.new_from_file(GLib.path_get_dirname(System.programPath)+"/../window-controls/light-"+icon+".svg").get_pixbuf()));
    b.connect("clicked",fn);
    controls.pack_start(b,false,false,0);
    return b;
}
let previous = null;
const fold = button("fold","Fold", () => {
    if (previous) {
        editor.show();
        window.resize(...previous);
        previous=null;
        editor.grab_focus();
    } else {
        previous=window.get_size();
        editor.hide();
        window.resize(previous[0],1);
    }
    if (previous) header.get_style_context().add_class("folded");
    else header.get_style_context().remove_class("folded");
    expand.sensitive=!previous;
    fold.tooltip_text=previous ? "Unfold" : "Fold";
});
function fullscreen() { return !!(window.get_window().get_state() & Gdk.WindowState.FULLSCREEN); }
const expand = button("expand","Fullscreen", () => window.fullscreen());
Gtk.Settings.get_default().gtk_titlebar_double_click = "none";
window.connect_after("key-press-event", (_, event) => {
    if (!window.is_active || previous) return false;
    const key = event.get_keyval()[1];
    if (key === Gdk.KEY_F6) {
        const dialog = new Gtk.MessageDialog({transient_for:window, modal:true, destroy_with_parent:true,
            text:"Document details", secondary_text:"This is a disposable Notes document.", buttons:Gtk.ButtonsType.CLOSE});
        dialog.connect("response", () => dialog.destroy());
        dialog.show_all();
        return true;
    }
    if (key === Gdk.KEY_F11 || (key === Gdk.KEY_Escape && fullscreen())) {
        if (fullscreen()) window.unfullscreen(); else window.fullscreen();
        return true;
    }
    return false;
});
if (GLib.getenv("SPACES_CHECK")) {
    // A counter, never the contents, proves the editor receives keys after a layer closes.
    editor.buffer.connect("changed", () =>
        GLib.file_set_contents(GLib.get_user_runtime_dir()+"/characters-"+pid, String(editor.buffer.get_char_count())));
}
button("close","Close", () => window.close());
window.connect("destroy", () => Gtk.main_quit());
GLib.timeout_add(GLib.PRIORITY_DEFAULT, Number(GLib.getenv("SPACES_NOTE_DELAY")||1), () => {
    window.show_all();
    if (GLib.getenv("SPACES_CHECK")) {
        const layout = editor.create_pango_layout("Notes");
        const run = layout.get_iter().get_run_readonly();
        const family = run.item.analysis.font.describe().get_family();
        GLib.file_set_contents(GLib.get_user_runtime_dir()+"/font-"+pid, family);
    }
    return GLib.SOURCE_REMOVE;
});
Gtk.main();
