// Wayland compositors can withhold window positions. Never guess from a title.
imports.gi.versions.Gtk = '3.0';
const {Gtk, Libxfce4windowing: Xfw} = imports.gi;
Gtk.init(null);
const window = Xfw.Screen.get_default().get_active_window();
const box = window && !window.is_minimized() ? window.get_geometry() : null;
if (box && box.width > 1 && box.height > 1)
    print(box.x + ',' + box.y + ' ' + box.width + 'x' + box.height);
