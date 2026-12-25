#include <wayland-cursor.h>
#include <linux/input-event-codes.h>
#include "geometry.h"

static void show_cursor(struct swaylock_seat *seat, uint32_t serial) {
	if (!seat->theme) seat->theme = wl_cursor_theme_load(NULL, 28, seat->state->shm);
	if (!seat->theme) return;
	struct wl_cursor *cursor = wl_cursor_theme_get_cursor(seat->theme, "left_ptr");
	if (!cursor || !cursor->image_count) return;
	struct wl_cursor_image *image = cursor->images[0];
	if (!seat->cursor) seat->cursor = wl_compositor_create_surface(seat->state->compositor);
	wl_pointer_set_cursor(seat->pointer, serial, seat->cursor, image->hotspot_x, image->hotspot_y);
	wl_surface_attach(seat->cursor, wl_cursor_image_get_buffer(image), 0, 0);
	wl_surface_damage(seat->cursor, 0, 0, image->width, image->height);
	wl_surface_commit(seat->cursor);
}

static void activate(struct swaylock_seat *seat) {
	struct swaylock_surface *s;
	wl_list_for_each(s, &seat->state->surfaces, link) {
		if (s->child != seat->over && s->surface != seat->over) continue;
		double w = fmin(FACE_WIDTH, s->width), h = fmin(FACE_HEIGHT, s->height);
		double scale = fit(w,h);
		if (scale <= 0) return;
		double x = (seat->x - (seat->over == s->child ? w : s->width)/2.)/scale - s->field_dx;
		double y = (seat->y - (seat->over == s->child ? h : s->height)/2.)/scale;
		if (hypot(x-ARROW_X, y-FIELD_Y) <= 22) {
			swaylock_handle_key(seat->state, XKB_KEY_Return, 0);
		} else if (fabs(x) <= 170 && fabs(y-FIELD_Y) <= 26) {
			seat->state->arrow_focus = false;
			damage_state(seat->state);
		}
		return;
	}
}
