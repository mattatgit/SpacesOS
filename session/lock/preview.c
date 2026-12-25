// Offline sample renderer. No Wayland, PAM, input, user settings or account data.
#include "face.h"
#include <stdio.h>

int main(int argc, char **argv) {
	if (argc != 2) return 2;
	fonts();
	const char *names[] = {"prompt", "checking", "rejected", "unavailable", "reduced-motion", "caps"};
	for (int i=0; i<6; i++) {
		cairo_surface_t *out = cairo_image_surface_create(CAIRO_FORMAT_RGB24,1920,1200);
		cairo_t *cr = cairo_create(out);
		cairo_scale(cr,1.5,1.5);
		cairo_set_source_rgb(cr,.14,.15,.145);
		cairo_paint(cr);
		if (i != 3) {
			char *path = g_build_filename(argv[1],i%2 ? "ithos.png" : "home.png",NULL);
			cairo_surface_t *bg = cairo_image_surface_create_from_png(path);
			g_free(path);
			if (cairo_surface_status(bg)) return 1;
			double w = cairo_image_surface_get_width(bg), h = cairo_image_surface_get_height(bg);
			double z = fmax(1280/w,800/h);
			cairo_save(cr);
			cairo_translate(cr,(1280-w*z)/2,(800-h*z)/2);
			cairo_scale(cr,z,z);
			cairo_set_source_surface(cr,bg,0,0);
			cairo_paint(cr);
			cairo_restore(cr);
			cairo_surface_destroy(bg);
		}
		struct face ui = {.name="Alex Morgan",
			.feedback=i==1 ? CHECKING : i==3 ? UNAVAILABLE : PROMPT,
			.field_dx=i==2 ? shake_offset(52) : 0, .outline=i==4,
			.caps=i==5, .arrow_focus=i==5, .dots=i==5 ? 7 : 0};
		draw_face(cr,1280,800,&ui,"10:42","Friday, 25 December");
		cairo_set_source_rgb(cr,1,1,1);
		label(cr,"Visual sample only",100,32,14,false,180,PANGO_ALIGN_CENTER);
		char *name = g_strdup_printf("sample-%s.png",names[i]);
		if (cairo_surface_write_to_png(out,name)) return 1;
		puts(name);
		g_free(name);
		cairo_destroy(cr);
		cairo_surface_destroy(out);
	}
	return 0;
}
