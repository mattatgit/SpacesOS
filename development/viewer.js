// Only the host endpoint can reach labwc. No clipboard or file-transfer bridge.
imports.gi.versions.Gtk = '3.0';
imports.gi.versions.GtkVnc = '2.0';
const {Gio, GioUnix, GLib, Gtk, GtkVnc} = imports.gi;
GLib.set_prgname('org.spacesos.Development');
Gtk.init(null);
const window = new Gtk.Window({
    title: 'Notes · SpacesOS Development',
    default_width: 960, default_height: 600
});
const screen = new GtkVnc.Display();
screen.set_scaling(true);
screen.set_keep_aspect_ratio(true);
screen.set_keyboard_grab(false);
screen.set_pointer_grab(false);
screen.set_force_size(false);
screen.set_allow_resize(false);
window.add(screen);
screen.connect('vnc-disconnected', () => Gtk.main_quit());
screen.connect('vnc-error', (_display, message) => printerr(message));
window.connect('destroy', () => Gtk.main_quit());
window.show_all();
screen.grab_focus();
if (!screen.open_fd(Number(ARGV[0]))) throw new Error('Display unavailable');
// The private owner can raise the existing viewer without opening another
// display stream or replacing the guest document.
const input = new Gio.DataInputStream({base_stream: new GioUnix.InputStream({fd: 0})});
function read() {
    input.read_line_async(GLib.PRIORITY_DEFAULT, null, (_stream, result) => {
        const [action] = input.read_line_finish_utf8(result);
        if (action === null) { Gtk.main_quit(); return; }
        if (action === 'present') {
            window.deiconify();
            window.present();
            screen.grab_focus();
        }
        read();
    });
}
read();
Gtk.main();
