// Included only by the PAM locker. No IPC to the desktop or preview.
#include "face.h"
#include <pwd.h>
#include <unistd.h>

static struct face ui;
static bool reduced_motion;
static gint64 rejected_at;
static char clock_text[32], date_text[128];

static void account(void) {
	fonts();
	struct passwd *pw = getpwuid(getuid());
	ui.name = "Spaces";
	if (!pw) return;
	char **parts = g_strsplit(pw->pw_gecos ? pw->pw_gecos : "", ",", 2);
	ui.name = g_utf8_make_valid(parts[0] && *parts[0] ? parts[0] : pw->pw_name, -1);
	g_strfreev(parts);
#if HAVE_GDK_PIXBUF
	char *path = g_build_filename("/var/lib/AccountsService/icons", pw->pw_name, NULL);
	GdkPixbuf *pix = gdk_pixbuf_new_from_file_at_scale(path, 192, 192, TRUE, NULL);
	if (pix) {
		ui.avatar = gdk_cairo_image_surface_create_from_pixbuf(pix);
		g_object_unref(pix);
	}
	g_free(path);
#endif
}

void refresh_face(void *data) {
	struct swaylock_state *state = data;
	static time_t last;
	bool first = !ui.name;
	time_t now = time(NULL);
	if (!ui.name) {
		account();
		reduced_motion = g_strcmp0(g_getenv("SPACES_REDUCED_MOTION"), "1") == 0;
	}
	if (now / 60 != last / 60) {
		struct tm local;
		localtime_r(&now, &local);
		strftime(clock_text, sizeof clock_text, "%H:%M", &local);
		strftime(date_text, sizeof date_text, "%A, %-d %B", &local);
		damage_state(state);
		last = now;
	}
	// Keep the existing clock timer. Only repaint a focused prompt.
	if (!reduced_motion && !state->arrow_focus && state->auth_state != AUTH_STATE_VALIDATING) {
		ui.hide_caret = !first && !ui.hide_caret;
		damage_state(state);
	} else {
		ui.hide_caret = false;
	}
	loop_add_timer(state->eventloop, reduced_motion ? 1000 : 550, refresh_face, state);
}

// Reuse swaylock's cancellable auth timer. Typing immediately cancels the
// pending tick and restores the resting field. No per-output animation loops.
static void rejection_tick(void *data) {
	struct swaylock_state *state = data;
	int elapsed = (g_get_monotonic_time() - rejected_at) / 1000;
	state->auth_idle_timer = NULL;
	if (state->auth_state != AUTH_STATE_INVALID) return;
	if (elapsed < SHAKE_MS) {
		int remaining = SHAKE_MS - elapsed;
		state->auth_idle_timer = loop_add_timer(state->eventloop,
			reduced_motion ? remaining : MIN(16, remaining), rejection_tick, state);
	}
	if (!state->auth_idle_timer) state->auth_state = AUTH_STATE_IDLE;
	damage_state(state);
}

void reject_face(struct swaylock_state *state) {
	if (state->auth_idle_timer)
		loop_remove_timer(state->eventloop, state->auth_idle_timer);
	rejected_at = g_get_monotonic_time();
	rejection_tick(state);
}

static void spaces_frame(struct swaylock_surface *surface) {
	struct swaylock_state *state = surface->state;
	int w = MIN(FACE_WIDTH, surface->width), h = MIN(FACE_HEIGHT, surface->height);
	struct pool_buffer *b = get_next_buffer(state->shm, surface->indicator_buffers,
		w * surface->scale, h * surface->scale);
	if (!b) return;
	ui.dots = g_utf8_strlen(state->password.buffer, state->password.len);
	ui.caps = state->xkb.caps_lock;
	ui.arrow_focus = state->arrow_focus;
	ui.feedback = state->auth_state == AUTH_STATE_VALIDATING ? CHECKING :
		state->auth_state == AUTH_STATE_UNAVAILABLE ? UNAVAILABLE : PROMPT;
	bool rejected = state->auth_state == AUTH_STATE_INVALID;
	ui.outline = rejected && reduced_motion;
	ui.field_dx = rejected && !reduced_motion ?
		shake_offset((g_get_monotonic_time() - rejected_at) / 1000) : 0;
	surface->field_dx = ui.field_dx;
	cairo_t *cr = b->cairo;
	cairo_save(cr);
	cairo_identity_matrix(cr);
	cairo_set_operator(cr, CAIRO_OPERATOR_CLEAR);
	cairo_paint(cr);
	cairo_set_operator(cr, CAIRO_OPERATOR_OVER);
	cairo_scale(cr, surface->scale, surface->scale);
	draw_face(cr, w, h, &ui, clock_text, date_text);
	cairo_restore(cr);
	wl_subsurface_set_position(surface->subsurface, (surface->width-w)/2, (surface->height-h)/2);
	wl_surface_set_buffer_scale(surface->child, surface->scale);
	wl_surface_attach(surface->child, b->buffer, 0, 0);
	wl_surface_damage_buffer(surface->child, 0, 0, INT32_MAX, INT32_MAX);
	wl_surface_commit(surface->child);
}
