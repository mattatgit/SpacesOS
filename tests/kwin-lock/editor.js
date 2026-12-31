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
const buffer = editor.buffer;
buffer.text = "ac";
buffer.place_cursor(buffer.get_iter_at_offset(1));
const prefix = ARGV[0];
if (prefix === "primary-displays") {
    // Timestamp the same GTK surface as the unsaved editor on every draw.
    // The two coloured ends locate the 32 data bits and byte checksum at
    // any display scale. Monotonic microseconds fit for this short VM run.
    const box = new Gtk.Box({orientation: Gtk.Orientation.VERTICAL});
    const marker = new Gtk.DrawingArea({width_request: 352, height_request: 28});
    marker.connect("draw", (_, cr) => {
        const stamp = GLib.get_monotonic_time();
        function bar(x, width, r, g, b) {
            cr.setSourceRGB(r, g, b);
            cr.rectangle(x, 0, width, 28);
            cr.fill();
        }
        bar(0, 16, 0, 1, 1);
        const check = stamp ^ (stamp >>> 8) ^ (stamp >>> 16) ^ (stamp >>> 24);
        for (let i = 0; i < 40; i++) {
            const bit = i < 32 ? (stamp >>> i) & 1 : (check >>> (i - 32)) & 1;
            bar(16 + 8 * i, 8, bit, bit, bit);
        }
        bar(336, 16, 1, 1, 0);
        return true;
    });
    marker.add_tick_callback(() => {
        marker.queue_draw();
        return true;
    });
    box.pack_start(editor, true, true, 0);
    box.pack_end(marker, false, false, 0);
    win.add(box);
} else {
    win.add(editor);
}
// Each unlock must insert b, then d, in the same unsaved document.
// Save only state and pass/fail, never buffer contents.
const automatic = prefix.startsWith("primary-edit-") || prefix === "primary-displays";
let edits = 0;
let expected = "a";
if (automatic) {
    const report = () => GLib.file_set_contents(prefix + ".focus",
        win.is_active && editor.has_focus ? "yes" : "no");
    win.connect("notify::is-active", report);
    editor.connect("notify::has-focus", report);
}
buffer.connect("changed", () => {
    if (automatic) {
        edits++;
        expected += edits % 2 ? "b" : "d";
        const valid = buffer.text === expected + "c" && buffer.cursor_position === edits + 1;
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
