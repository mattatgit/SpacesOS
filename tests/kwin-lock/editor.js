// Synthetic unsaved document in the VM. Report only whether the known
// edit landed at the original caret. Never log or save entered text.
imports.gi.versions.Gtk = "3.0";
const {Gtk, GLib, Gdk} = imports.gi;
Gtk.init(null);
const win = new Gtk.Window({title: "Unsaved", default_width: 380, default_height: 220});
const editor = new Gtk.TextView();
const css = new Gtk.CssProvider();
css.load_from_data("textview text { background-color: #f211ab; }");
Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION);
win.add(editor);
const buffer = editor.buffer;
buffer.text = "ac";
buffer.place_cursor(buffer.get_iter_at_offset(1));
const prefix = ARGV[0];
buffer.connect("changed", () => {
    const valid = buffer.text === "abc" && buffer.cursor_position === 2;
    GLib.file_set_contents(prefix + (valid ? ".edited" : ".unexpected"), "");
});
win.show_all();
editor.grab_focus();
Gtk.main();
