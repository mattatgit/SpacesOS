// Event-only observer for the single KWin Home output. Never request a mode.
#include <stdio.h>
#include <string.h>
#include <wayland-client.h>
#include "dpms-client.h"

static struct wl_output *output;
static struct org_kde_kwin_dpms_manager *manager;
static uint32_t outputId, mode;

static void global(void *data, struct wl_registry *registry, uint32_t id,
                   const char *interface, uint32_t version) {
    if (!strcmp(interface, wl_output_interface.name) && !output) {
        output = wl_registry_bind(registry, id, &wl_output_interface, 1);
        outputId = id;
    } else if (!strcmp(interface, org_kde_kwin_dpms_manager_interface.name)) {
        manager = wl_registry_bind(registry, id, &org_kde_kwin_dpms_manager_interface, 1);
    }
}

static void removed(void *data, struct wl_registry *registry, uint32_t id) {
    if (id == outputId) output = NULL;
}

static void supported(void *data, struct org_kde_kwin_dpms *dpms, uint32_t value) {}
static void changed(void *data, struct org_kde_kwin_dpms *dpms, uint32_t value) {
    mode = value;
}
static void done(void *data, struct org_kde_kwin_dpms *dpms) {
    puts(mode == ORG_KDE_KWIN_DPMS_MODE_ON ? "on" : "off");
    fflush(stdout);
}

int main(void) {
    const struct wl_registry_listener registryEvents = {global, removed};
    const struct org_kde_kwin_dpms_listener powerEvents = {supported, changed, done};
    struct wl_display *display = wl_display_connect(NULL);
    if (!display) return 1;
    struct wl_registry *registry = wl_display_get_registry(display);
    wl_registry_add_listener(registry, &registryEvents, NULL);
    if (wl_display_roundtrip(display) < 0 || !output || !manager) return 1;
    struct org_kde_kwin_dpms *power = org_kde_kwin_dpms_manager_get(manager, output);
    org_kde_kwin_dpms_add_listener(power, &powerEvents, NULL);
    while (output && wl_display_dispatch(display) >= 0) {}
    wl_display_disconnect(display);
    return 0;
}
