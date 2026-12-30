// A native terminal widget fed only synthetic lines, with no host shell.
imports.gi.versions.Gtk = "3.0";
imports.gi.versions.Vte = "2.91";
const {GLib,Gtk,Vte} = imports.gi;
Gtk.init(null);
const window = new Gtk.Window({title:"Terminal study", default_width:480, default_height:440});
const terminal = new Vte.Terminal();
terminal.set_input_enabled(false);
window.add(terminal);
window.connect("destroy", () => Gtk.main_quit());
window.show_all();
let line = 0;
function append() {
    terminal.feed("\x1b[36m" + String(++line).padStart(5,"0") + "\x1b[0m   Testing material contrast and scrolling text\r\n");
    return GLib.SOURCE_CONTINUE;
}
for (let i=0; i<45; ++i) append();
GLib.timeout_add(GLib.PRIORITY_DEFAULT, 105, append);
Gtk.main();
