// Native GTK 3 controls. The caller owns the document, close policy and window state.
imports.gi.versions.Rsvg = "2.0";
const {Gdk, GLib, Gtk, Rsvg} = imports.gi;

const art = new Map();
function paint(cr, directory, name, x, y, width, height, sx = 1, sy = 1) {
    const file = GLib.build_filenamev([directory, name + ".svg"]);
    if (!art.has(file)) art.set(file, Rsvg.Handle.new_from_file(file));
    cr.save();
    cr.translate(x, y);
    cr.scale(sx, sy);
    // The GTK draw context already maps logical coordinates to the current
    // backing buffer. Never stretch a 1x pixbuf or apply the output scale twice.
    art.get(file).render_document(cr, new Rsvg.Rectangle({x:0, y:0, width, height}));
    cr.restore();
}

function rounded(cr, x, y, w, h, r) {
    const q = Math.PI / 2;
    cr.newSubPath();
    cr.arc(x + w - r, y + r, r, -q, 0);
    cr.arc(x + w - r, y + h - r, r, 0, q);
    cr.arc(x + r, y + h - r, r, q, 2*q);
    cr.arc(x + r, y + r, r, 2*q, 3*q);
    cr.closePath();
}

function create(window, directory, actions) {
    const group = new Gtk.Box({valign:Gtk.Align.CENTER, halign:Gtk.Align.START});
    group.set_direction(Gtk.TextDirection.LTR);
    group.get_style_context().add_class("spaces-controls");
    const css = new Gtk.CssProvider();
    css.load_from_data(`
        .spaces-controls button, .spaces-controls button:backdrop {
            border: none; background: none; box-shadow: none; padding: 0;
            margin: 0; min-width: 0; min-height: 0; outline: none; transition: none;
        }
    `);
    let dark = false, restoring = false;
    // GTK keeps PRELIGHT under a stationary pointer during Tab navigation.
    // Give one input at a time ownership of the fill, even on an overlay.
    let input = "pointer";
    function select(source) {
        if (source === input) return;
        input = source;
        group.queue_draw();
    }
    function usePointer() {
        select("pointer");
        return false;
    }
    group.connect("draw", (_, cr) => {
        cr.save();
        if (window.is_active) {
            if (dark) cr.setSourceRGBA(0,0,0,0.2);
            else cr.setSourceRGB(0.98,0.98,0.98);
            rounded(cr,0,0,64,24,8);
            cr.fill();
        } else {
            const ink = dark ? 1 : 0.09;
            cr.setSourceRGBA(ink,ink,ink,0.2);
            rounded(cr,0.5,0.5,63,23,7.5);
            cr.setLineWidth(1);
            cr.stroke();
        }
        cr.restore();
        return false;
    });

    function button(kind, width, centre, name) {
        const b = new Gtk.Button({focus_on_click:false, can_focus:true});
        b.get_style_context().add_provider(css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION);
        const canvas = new Gtk.DrawingArea({width_request:width, height_request:24});
        // Ask for motion within the same button. Merely mapping an overlay
        // can synthesise an enter under a stationary pointer.
        b.add_events(Gdk.EventMask.POINTER_MOTION_MASK);
        b.connect("motion-notify-event", usePointer);
        b.connect("leave-notify-event", usePointer);
        b.connect("button-press-event", usePointer);
        b.add(canvas);
        group.pack_start(b, false, false, 0);
        b.connect("clicked", actions[kind]);
        b.connect("state-flags-changed", () => canvas.queue_draw());
        canvas.connect("draw", (_, cr) => {
            const flags = b.get_state_flags();
            const pressed = !!(flags & Gtk.StateFlags.ACTIVE);
            const selected = input === "keyboard" ? b.has_focus
                : input === "pointer" && (flags & Gtk.StateFlags.PRELIGHT);
            const hover = b.is_sensitive() && (pressed || selected);
            const dim = !b.is_sensitive() || (!window.is_active && !hover);
            const suffix = dim ? "-disabled" : "";
            const mode = dark ? "dark-" : "light-";
            const ink = dark ? 1 : 0.09;
            const glyph = hover ? (dark ? "light-" : "dark-") : mode;
            if (hover && kind !== "fold") {
                cr.setSourceRGB(ink,ink,ink);
                rounded(cr,centre-9,3,18,18,6);
                cr.fill();
            }
            if (kind === "fold") {
                paint(cr,directory,mode + "fold" + (hover ? "-hover" : suffix),centre-10,0,20,24);
            } else if (kind === "close") {
                paint(cr,directory,glyph + "close" + suffix,centre-5,7,10,10);
            } else if (!restoring) {
                paint(cr,directory,glyph + "expand" + suffix,centre+5.4375,6.5625,10.875,10.875,-1);
            } else {
                // The four return corners have no separate disabled export.
                if (dim) cr.pushGroup();
                for (const sx of [-1,1]) for (const sy of [-1,1])
                    paint(cr,directory,glyph + "return-" + (sx < 0 ? "left" : "right"),
                        centre+sx*1.4,12+sy*1.4,4.7,4.7,sx,sy);
                if (dim) { cr.popGroupToSource(); cr.paintWithAlpha(0.2); }
            }
            if (pressed) {
                cr.setSourceRGBA(1-ink,1-ink,1-ink,0.26);
                rounded(cr,centre-9,3,18,18,6);
                cr.fill();
            }
            return false;
        });
        label(b, name);
        return b;
    }
    function label(b, text) {
        const accessible = b.get_accessible();
        if (accessible.accessible_name !== text) accessible.set_name(text);
    }
    // Contiguous targets [0,22), [22,42), [42,64), centres at 12, 32, 52.
    const fold = button("fold",22,12,"Fold");
    const expand = button("fullscreen",20,10,"Fullscreen");
    const close = button("close",22,10,"Close");
    const buttons = [fold, expand, close];
    window.connect("set-focus", (_, widget) => {
        if (buttons.includes(widget) && window.get_focus_visible()) select("keyboard");
        else if (input === "keyboard") select("quiet");
        group.queue_draw();
    });
    window.connect("key-press-event", (_, event) => {
        if (buttons.includes(window.get_focus()) &&
            [Gdk.KEY_Tab, Gdk.KEY_ISO_Left_Tab, Gdk.KEY_space, Gdk.KEY_Return].includes(event.get_keyval()[1]))
            select("keyboard");
        return false;
    });
    // Reparenting into the fullscreen overlay may unmap the button under
    // the pointer before GTK can deliver its leave event.
    group.connect("unmap", () => {
        for (const b of buttons) b.unset_state_flags(Gtk.StateFlags.PRELIGHT);
    });
    window.connect("notify::is-active", () => group.queue_draw());
    return {
        group, fold, expand, close,
        focusFirst() {
            window.set_focus_visible(true);
            buttons.find(b => b.sensitive)?.grab_focus();
            select("keyboard");
        },
        update(state) {
            dark = state.dark;
            restoring = state.fullscreen;
            fold.sensitive = !restoring && state.canFold;
            expand.sensitive = !state.folded && (restoring || window.resizable);
            close.sensitive = window.deletable;
            label(fold, state.folded ? "Unfold" : "Fold");
            label(expand, restoring ? "Restore" : "Fullscreen");
            group.queue_draw();
        }
    };
}
