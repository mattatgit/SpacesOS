// Included only by the PAM locker. No IPC to the desktop or preview.
#include "face.h"
#include <glob.h>
#include <pwd.h>
#include <unistd.h>
#include <ifaddrs.h>
#include <linux/if.h>

static struct face ui = { .battery = -1 };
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

static void status(void) {
	struct ifaddrs *list;
	ui.connected = false;
	if (!getifaddrs(&list)) {
		for (struct ifaddrs *it = list; it; it = it->ifa_next) {
			if (!(it->ifa_flags & IFF_LOOPBACK) && (it->ifa_flags & IFF_RUNNING)
					&& it->ifa_addr && (it->ifa_addr->sa_family == AF_INET ||
					it->ifa_addr->sa_family == AF_INET6)) ui.connected = true;
		}
		freeifaddrs(list);
	}
	glob_t files = {0};
	ui.battery = -1;
	if (glob("/sys/class/power_supply/BAT*/capacity", 0, NULL, &files) == 0) {
		FILE *f = fopen(files.gl_pathv[0], "r");
		if (f) {
			int value;
			if (fscanf(f, "%d", &value) == 1 && value >= 0 && value <= 100)
				ui.battery = value;
			fclose(f);
		}
	}
	globfree(&files);
}

void refresh_face(void *data) {
	struct swaylock_state *state = data;
	static time_t last;
	time_t now = time(NULL);
	if (!ui.name) account();
	if (!last || now / 15 != last / 15) {
		int battery = ui.battery;
		bool connected = ui.connected;
		status();
		struct tm local;
		localtime_r(&now, &local);
		strftime(clock_text, sizeof clock_text, "%H:%M", &local);
		strftime(date_text, sizeof date_text, "%A, %-d %B", &local);
		if (battery != ui.battery || connected != ui.connected || now/60 != last/60)
			damage_state(state);
		last = now;
	}
	loop_add_timer(state->eventloop, 1000, refresh_face, state);
}

static void spaces_frame(struct swaylock_surface *surface) {
	struct swaylock_state *state = surface->state;
	int w = MIN(440, surface->width), h = MIN(560, surface->height);
	struct pool_buffer *b = get_next_buffer(state->shm, surface->indicator_buffers,
		w * surface->scale, h * surface->scale);
	if (!b) return;
	ui.dots = g_utf8_strlen(state->password.buffer, state->password.len);
	ui.caps = state->xkb.caps_lock;
	ui.arrow_focus = state->arrow_focus;
	ui.feedback = state->auth_state == AUTH_STATE_VALIDATING ? CHECKING :
		state->auth_state == AUTH_STATE_UNAVAILABLE ? UNAVAILABLE :
		state->auth_state == AUTH_STATE_INVALID ? REJECTED :
		state->input_state == INPUT_STATE_CLEAR ? CLEARED : PROMPT;
	ui.layout = NULL;
	if (state->xkb.state) {
		xkb_layout_index_t idx = xkb_state_serialize_layout(state->xkb.state, XKB_STATE_LAYOUT_EFFECTIVE);
		ui.layout = xkb_keymap_layout_get_name(state->xkb.keymap, idx);
	}
	if (!ui.layout) ui.layout = "";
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
