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
// The automatic-lock study keeps the very same editor and caret across
// both cycles. Save only state and pass/fail, never buffer contents.
const automatic = prefix.startsWith("primary-edit-") || prefix === "primary-displays";
let edits = 0;
if (automatic) {
    const report = () => GLib.file_set_contents(prefix + ".focus",
        win.is_active && editor.has_focus ? "yes" : "no");
    win.connect("notify::is-active", report);
    editor.connect("notify::has-focus", report);
}
buffer.connect("changed", () => {
    if (automatic) {
        const expected = ["abc", "abdc", "abdbc", "abdbdc"][edits++];
        const valid = expected && buffer.text === expected && buffer.cursor_position === edits + 1;
        const focused = win.is_active && editor.has_focus;
        GLib.file_set_contents(prefix + ".edit" + edits, valid && focused ? "pass" : "fail");
        return;
    }
    const valid = buffer.text === "abc" && buffer.cursor_position === 2;
    GLib.file_set_contents(prefix + (valid ? ".edited" : ".unexpected"), "");
});
win.show_all();
editor.grab_focus();
Gtk.main();
