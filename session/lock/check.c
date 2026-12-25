// Reuse one context like a live indicator buffer. Only dummy, fixed data.
#include "face.h"
#include <stdio.h>

static void sample(cairo_t *cr, int percent, const char *name, struct face ui, const char *clock) {
	cairo_set_operator(cr, CAIRO_OPERATOR_CLEAR);
	cairo_paint(cr);
	cairo_set_operator(cr, CAIRO_OPERATOR_OVER);
	draw_face(cr, FACE_WIDTH, FACE_HEIGHT, &ui, clock, "Friday, 25 December");
	char file[80];
	snprintf(file, sizeof file, "%d-%s.png", percent, name);
	if (cairo_surface_write_to_png(cairo_get_target(cr), file)) exit(1);
}

int main(void) {
	fonts();
	for (int percent = 100; percent <= 200; percent += 50) {
		double scale = percent / 100.;
		cairo_surface_t *out = cairo_image_surface_create(CAIRO_FORMAT_ARGB32,
			FACE_WIDTH * scale, FACE_HEIGHT * scale);
		cairo_t *cr = cairo_create(out);
		cairo_scale(cr, scale, scale);
		struct face ui = {.name="Alex Morgan"};
		for (int i = 0; i < 12; ++i) {
			// Exercise a previous text position even without the old footer.
			if (i == 1) cairo_move_to(cr, FACE_WIDTH/2, FACE_HEIGHT-4);
			char name[24];
			snprintf(name, sizeof name, "draw%d", i);
			sample(cr, percent, name, ui, "10:42");
		}
		ui.arrow_focus = true;
		sample(cr, percent, "tab", ui, "10:42");
		ui.arrow_focus = false;
		ui.dots = 6;
		sample(cr, percent, "typed", ui, "10:42");
		ui.dots = 0;
		sample(cr, percent, "cleared", ui, "10:42");
		sample(cr, percent, "minute", ui, "10:43");
		for (int i = 0; i <= 5; ++i) {
			ui.field_dx = shake_offset(i * 52);
			char name[24];
			snprintf(name, sizeof name, "shake%d", i);
			sample(cr, percent, name, ui, "10:42");
		}
		ui.outline = true;
		sample(cr, percent, "reduced", ui, "10:42");
		ui.outline = false;
		ui.feedback = UNAVAILABLE;
		sample(cr, percent, "failure", ui, "10:42");
		ui.feedback = PROMPT;
		sample(cr, percent, "retry", ui, "10:42");
		cairo_destroy(cr);
		cairo_surface_destroy(out);
	}
	return 0;
}
