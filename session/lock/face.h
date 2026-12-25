// Shared painting only. This interface has no way to receive a password.
#pragma once
#include <cairo/cairo.h>
#include <pango/pangocairo.h>
#include <fontconfig/fontconfig.h>
#include "geometry.h"
#include <time.h>
#include <stdbool.h>

enum feedback { PROMPT, CHECKING, UNAVAILABLE };
struct face {
	const char *name;
	cairo_surface_t *avatar;
	int dots;
	double field_dx;
	bool caps, arrow_focus, outline;
	enum feedback feedback;
};

static void fonts(void) {
	FcConfig *config = FcConfigGetCurrent();
	FcConfigAppFontAddFile(config, (const FcChar8 *)"@tight@");
	FcConfigAppFontAddFile(config, (const FcChar8 *)"@inter@");
}

static void label(cairo_t *cr, const char *value, double x, double y,
		int size, bool tight, int width, PangoAlignment align) {
	PangoLayout *layout = pango_cairo_create_layout(cr);
	PangoFontDescription *font = pango_font_description_new();
	pango_font_description_set_family(font, tight ? "Inter Tight" : "Inter");
	pango_font_description_set_weight(font, tight ? PANGO_WEIGHT_SEMIBOLD : PANGO_WEIGHT_MEDIUM);
	pango_font_description_set_absolute_size(font, size * PANGO_SCALE);
	pango_layout_set_font_description(layout, font);
	pango_layout_set_width(layout, width * PANGO_SCALE);
	pango_layout_set_single_paragraph_mode(layout, true);
	pango_layout_set_ellipsize(layout, PANGO_ELLIPSIZE_END);
	pango_layout_set_alignment(layout, align);
	pango_layout_set_text(layout, value, -1);
	int h;
	pango_layout_get_pixel_size(layout, NULL, &h);
	cairo_move_to(cr, x - width / 2., y - h / 2.);
	pango_cairo_show_layout(cr, layout);
	pango_font_description_free(font);
	g_object_unref(layout);
}

static void rounded(cairo_t *cr, double x, double y, double w, double h, double r) {
	cairo_new_sub_path(cr);
	cairo_arc(cr, x+w-r, y+r, r, -G_PI_2, 0);
	cairo_arc(cr, x+w-r, y+h-r, r, 0, G_PI_2);
	cairo_arc(cr, x+r, y+h-r, r, G_PI_2, G_PI);
	cairo_arc(cr, x+r, y+r, r, G_PI, 3*G_PI_2);
	cairo_close_path(cr);
}

// Five equal segments. Ease in and out at each direction change.
static double shake_offset(int elapsed_ms) {
	static const int x[] = {0, -5, 4, -2, 1, 0};
	if (elapsed_ms <= 0 || elapsed_ms >= SHAKE_MS) return 0;
	double segment = elapsed_ms * 5. / SHAKE_MS;
	int i = (int)segment;
	double t = segment - i;
	return x[i] + (x[i+1] - x[i]) * t*t*(3 - 2*t);
}

static void draw_face(cairo_t *cr, int width, int height, const struct face *ui,
		const char *clock, const char *date) {
	// Cairo paths survive save/restore and painting over a reused buffer.
	cairo_new_path(cr);
	cairo_save(cr);
	cairo_translate(cr, width/2., height/2.);
	double scale = fit(width, height);
	cairo_scale(cr, scale, scale);
	cairo_set_line_cap(cr, CAIRO_LINE_CAP_ROUND);
	cairo_set_line_join(cr, CAIRO_LINE_JOIN_ROUND);
	cairo_set_source_rgb(cr, 1,1,1);
	cairo_set_line_width(cr, 2);
	cairo_arc(cr, 0,-190,5,G_PI,2*G_PI);
	cairo_line_to(cr,5,-185);
	cairo_move_to(cr,-5,-190); cairo_line_to(cr,-5,-185);
	cairo_stroke(cr);
	rounded(cr,-8,-186,16,12,3);
	cairo_fill(cr);
	label(cr,clock,0,-122,86,true,430,PANGO_ALIGN_CENTER);
	label(cr,date,0,-59,21,true,430,PANGO_ALIGN_CENTER);

	cairo_save(cr);
	cairo_new_sub_path(cr);
	cairo_arc(cr,0,42,41,0,2*G_PI);
	cairo_clip(cr);
	cairo_set_source_rgb(cr,.77,.82,.89);
	cairo_paint(cr);
	if (ui->avatar) {
		double w = cairo_image_surface_get_width(ui->avatar);
		double h = cairo_image_surface_get_height(ui->avatar);
		double z = 82/fmin(w,h);
		cairo_translate(cr,-w*z/2,42-h*z/2);
		cairo_scale(cr,z,z);
		cairo_set_source_surface(cr,ui->avatar,0,0);
		cairo_paint(cr);
	} else {
		cairo_set_source_rgb(cr,.38,.44,.51);
		cairo_arc(cr,0,32,14,0,2*G_PI);
		cairo_fill(cr);
		cairo_arc(cr,0,81,30,0,2*G_PI);
		cairo_fill(cr);
	}
	cairo_restore(cr);
	label(cr,ui->name,0,110,23,true,410,PANGO_ALIGN_CENTER);

	cairo_save(cr);
	cairo_translate(cr,ui->field_dx,FIELD_Y);
	rounded(cr,-170,-26,340,52,16);
	cairo_set_source_rgba(cr,.045,.054,.068,.64);
	cairo_fill_preserve(cr);
	if (ui->outline) cairo_set_source_rgb(cr,1,.65,.52);
	else cairo_set_source_rgba(cr,1,1,1,ui->arrow_focus ? .42 : .9);
	cairo_set_line_width(cr,ui->outline ? 2.5 : 1.5);
	cairo_stroke(cr);
	cairo_set_source_rgba(cr,1,1,1,.9);
	if (!ui->dots) {
		label(cr,ui->feedback == CHECKING ? "Checking…" : "Password",
			-34,0,16,false,220,PANGO_ALIGN_LEFT);
	} else {
		for (int i=0; i<MIN(ui->dots,23); ++i) {
			cairo_new_sub_path(cr);
			cairo_arc(cr,-147+i*10,0,3,0,2*G_PI);
			cairo_fill(cr);
		}
	}
	if (!ui->arrow_focus && !ui->dots && ui->feedback != CHECKING) {
		cairo_rectangle(cr,-152,-10,1.5,20);
		cairo_fill(cr);
	}
	cairo_set_source_rgb(cr,1,1,1);
	if (ui->caps) {
		// Caps Lock symbol, kept clear of both the mask and submit target.
		cairo_move_to(cr,94,0); cairo_line_to(cr,102,-9); cairo_line_to(cr,110,0);
		cairo_line_to(cr,106,0); cairo_line_to(cr,106,4); cairo_line_to(cr,98,4);
		cairo_line_to(cr,98,0); cairo_close_path(cr);
		cairo_rectangle(cr,98,6,8,2);
		cairo_fill(cr);
	}
	cairo_translate(cr,ARROW_X,0);
	if (ui->arrow_focus) {
		cairo_new_sub_path(cr);
		cairo_arc(cr,0,0,21,0,2*G_PI);
		cairo_stroke(cr);
	}
	cairo_new_sub_path(cr);
	cairo_arc(cr,0,0,16,0,2*G_PI);
	cairo_fill(cr);
	cairo_set_source_rgb(cr,.11,.13,.15);
	cairo_set_line_width(cr,2);
	cairo_move_to(cr,-7,0); cairo_line_to(cr,7,0);
	cairo_move_to(cr,1,-6); cairo_line_to(cr,7,0); cairo_line_to(cr,1,6);
	cairo_stroke(cr);
	cairo_restore(cr);
	if (ui->feedback == UNAVAILABLE) {
		cairo_set_source_rgb(cr,1,.84,.75);
		label(cr,"Authentication unavailable. Wait a moment and retry.",
			0,FIELD_Y+46,14,false,436,PANGO_ALIGN_CENTER);
	}
	cairo_restore(cr);
}
