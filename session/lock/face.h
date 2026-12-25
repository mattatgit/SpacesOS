// Shared painting only. This interface has no way to receive a password.
#pragma once
#include <cairo/cairo.h>
#include <pango/pangocairo.h>
#include <fontconfig/fontconfig.h>
#include <math.h>
#include <time.h>
#include <stdbool.h>

enum feedback { PROMPT, CHECKING, REJECTED, UNAVAILABLE, CLEARED };
struct face {
	const char *name, *layout;
	cairo_surface_t *avatar;
	int dots, battery;
	bool connected, caps, arrow_focus;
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

static double fit(double width, double height) {
	return fmin(1., fmin(width / 440., height / 560.));
}

static void draw_face(cairo_t *cr, int width, int height, const struct face *ui,
		const char *clock, const char *date) {
	cairo_save(cr);
	cairo_translate(cr, width/2., height/2.);
	double scale = fit(width, height);
	cairo_scale(cr, scale, scale);
	cairo_set_line_cap(cr, CAIRO_LINE_CAP_ROUND);
	cairo_set_line_join(cr, CAIRO_LINE_JOIN_ROUND);
	cairo_set_source_rgb(cr, 1,1,1);
	cairo_set_line_width(cr, 2);
	cairo_arc(cr, 0,-244,5,G_PI,2*G_PI);
	cairo_line_to(cr,5,-239);
	cairo_stroke(cr);
	rounded(cr,-8,-240,16,12,3);
	cairo_fill(cr);
	label(cr,clock,0,-176,86,true,430,PANGO_ALIGN_CENTER);
	label(cr,date,0,-113,21,true,430,PANGO_ALIGN_CENTER);

	cairo_save(cr);
	cairo_arc(cr,0,-12,41,0,2*G_PI);
	cairo_clip(cr);
	cairo_set_source_rgb(cr,.77,.82,.89);
	cairo_paint(cr);
	if (ui->avatar) {
		double w = cairo_image_surface_get_width(ui->avatar);
		double h = cairo_image_surface_get_height(ui->avatar);
		double z = 82/fmin(w,h);
		cairo_translate(cr,-w*z/2,-12-h*z/2);
		cairo_scale(cr,z,z);
		cairo_set_source_surface(cr,ui->avatar,0,0);
		cairo_paint(cr);
	} else {
		cairo_set_source_rgb(cr,.38,.44,.51);
		cairo_arc(cr,0,-22,14,0,2*G_PI);
		cairo_fill(cr);
		cairo_arc(cr,0,27,30,0,2*G_PI);
		cairo_fill(cr);
	}
	cairo_restore(cr);
	label(cr,ui->name,0,56,23,true,410,PANGO_ALIGN_CENTER);

	rounded(cr,-170,86,340,52,16);
	cairo_set_source_rgba(cr,.045,.054,.068,.64);
	cairo_fill_preserve(cr);
	cairo_set_source_rgba(cr,1,1,1,ui->arrow_focus ? .42 : .9);
	cairo_set_line_width(cr,1.5);
	cairo_stroke(cr);
	if (!ui->dots) {
		label(cr,"Password",-14,112,16,false,260,PANGO_ALIGN_LEFT);
	} else {
		for (int i=0; i<MIN(ui->dots,24); ++i) {
			cairo_arc(cr,-147+i*10,112,3,0,2*G_PI);
			cairo_fill(cr);
		}
	}
	if (!ui->arrow_focus && !ui->dots && ui->feedback != CHECKING) {
		cairo_rectangle(cr,-152,102,1.5,20);
		cairo_fill(cr);
	}
	cairo_set_source_rgb(cr,1,1,1);
	if (ui->arrow_focus) {
		cairo_arc(cr,144,112,21,0,2*G_PI);
		cairo_stroke(cr);
	}
	cairo_arc(cr,144,112,16,0,2*G_PI);
	cairo_fill(cr);
	cairo_set_source_rgb(cr,.11,.13,.15);
	cairo_set_line_width(cr,2);
	cairo_move_to(cr,137,112); cairo_line_to(cr,151,112);
	cairo_move_to(cr,145,106); cairo_line_to(cr,151,112); cairo_line_to(cr,145,118);
	cairo_stroke(cr);
	cairo_set_source_rgb(cr,1,1,1);
	label(cr,"Enter your login password to unlock Spaces",0,162,15,false,432,PANGO_ALIGN_CENTER);
	const char *message[] = {"", "Checking password…", "Incorrect password. Try again.",
		"Authentication unavailable. Wait a moment and retry.", "Password cleared"};
	if (ui->feedback == REJECTED || ui->feedback == UNAVAILABLE)
		cairo_set_source_rgb(cr,1,.79,.69);
	label(cr,message[ui->feedback],0,189,14,false,436,PANGO_ALIGN_CENTER);
	char status[256];
	g_snprintf(status,sizeof status,"%s%s",ui->caps ? "Caps Lock on    ·    " : "",ui->layout);
	cairo_set_source_rgba(cr,1,1,1,.92);
	label(cr,status,0,219,14,false,416,PANGO_ALIGN_CENTER);
	// Generic link state only. Never paint a network or interface name.
	cairo_set_line_width(cr,1.6);
	int x = ui->battery >= 0 ? -46 : 0;
	for (int i=0; i<3; ++i) {
		rounded(cr,x-8+6*i,260-(5+4*i),4,5+4*i,1);
		if (ui->connected) cairo_fill(cr); else cairo_stroke(cr);
	}
	if (!ui->connected) {
		cairo_move_to(cr,x-11,245); cairo_line_to(cr,x+11,262); cairo_stroke(cr);
	}
	if (ui->battery >= 0) {
		rounded(cr,27,247,24,12,3); cairo_stroke(cr);
		cairo_rectangle(cr,53,251,2,4); cairo_fill(cr);
		cairo_rectangle(cr,29.5,249.5,19*ui->battery/100.,7); cairo_fill(cr);
		g_snprintf(status,sizeof status,"%d%%",ui->battery);
		label(cr,status,-5,253,13,false,50,PANGO_ALIGN_RIGHT);
	}
	cairo_restore(cr);
}
