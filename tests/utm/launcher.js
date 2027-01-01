// A separate guest Wayland client stays usable if the nested desktop stalls.
imports.gi.versions.Gtk = '3.0';
const {Gtk, Gdk, GdkPixbuf, GLib, Gio} = imports.gi;
GLib.set_prgname('spaces-guest');
Gtk.init(null);
const [runner, mark] = ARGV;
const window = new Gtk.Window({title:'Spaces', resizable:false, decorated:false});
window.connect('delete-event', () => true);
const style = new Gtk.CssProvider();
style.load_from_data(`
window { background:#202327; color:#fcfcfd; }
button { border:0; border-radius:12px; padding:11px 19px; background:#35393f; color:white; box-shadow:none; text-shadow:none; font-weight:600; }
button:hover { background:#474d56; }
button:disabled { opacity:.45; }
button#home { background:#eef2fc; color:#171920; }
button#home:hover { background:white; }
button:focus { outline:2px solid #92bfff; outline-offset:3px; }
#hint { color:#bec4cc; font-size:14px; }
#title { font-size:29px; font-weight:700; }
`);
Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), style, 600);
const box = new Gtk.Box({orientation:Gtk.Orientation.VERTICAL, spacing:18, margin:36});
window.add(box);
// GTK 3 uses an integer buffer scale even on a fractional Wayland output.
const scale = window.get_scale_factor();
const icon = GdkPixbuf.Pixbuf.new_from_file_at_scale(mark, 96 * scale, 96 * scale, true);
box.add(Gtk.Image.new_from_surface(Gdk.cairo_surface_create_from_pixbuf(icon, scale, null)));
box.add(new Gtk.Label({label:'Spaces', name:'title'}));
const info = new Gtk.Label({label:'Open a local desktop or explore the shared canvas.', name:'hint'});
box.add(info);
const row = new Gtk.Box({spacing:12,halign:Gtk.Align.CENTER});
box.add(row);
function button(label, fn) {
    const item = new Gtk.Button({label});
    item.connect('clicked', fn);
    row.add(item);
    return item;
}
let active = null;
function start(mode) {
    if (active) return;
    if (GLib.getenv("WLR_RENDERER") === "pixman" || !GLib.file_test('/dev/dri/renderD128', GLib.FileTest.EXISTS)) {
        info.set_text('Enable a GL display in UTM, then restart this VM.');
        return;
    }
    try {
        active = Gio.Subprocess.new([runner, mode], Gio.SubprocessFlags.NONE);
        row.set_sensitive(false);
        info.set_text('Opening ' + (mode === 'home' ? 'Spaces' : 'Ithos') + '…');
        active.wait_async(null, (proc, result) => {
            proc.wait_finish(result);
            active = null;
            row.set_sensitive(true);
            info.set_text(proc.get_successful() ? 'Choose a desktop to open.' : 'Spaces closed unexpectedly. You can try again.');
            home.grab_focus();
        });
    } catch (e) {
        active = null;
        row.set_sensitive(true);
        info.set_text('Could not open Spaces. Try again.');
    }
}
const home = button('Open Spaces', () => start('home'));
home.set_name('home');
button('Local Ithos', () => start('ithos'));
button('Shut down VM', () => Gio.Subprocess.new(['systemctl','poweroff'], Gio.SubprocessFlags.NONE));
box.add(new Gtk.Label({name:'hint',label:'Ctrl + Alt + Enter   Full screen     ·     Ctrl + Alt + Q   Exit Spaces'}));
window.show_all();
home.grab_focus();
Gtk.main();
