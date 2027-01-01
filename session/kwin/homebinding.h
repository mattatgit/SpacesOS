// SPDX-License-Identifier: GPL-2.0-or-later
#pragma once

#include "core/backendoutput.h"
#include "core/output.h"
#include "core/session.h"
#include "main.h"
#include "virtualdesktops.h"
#include "wayland_server.h"
#include "workspace.h"
#include <QJsonObject>
#include <QPointer>
#include <functional>

namespace KWin {
// One approval per plugin per login. Re-querying the same panel is common
// on resume. Never grant a new approval by matching a connector name alone.
class HomeBinding final : public QObject {
    QPointer<LogicalOutput> panel;
    QPointer<BackendOutput> backend;
    QPointer<VirtualDesktop> home;
    QString connector, uuid, desktopId;
    RectF geometry;
    QSize mode;
    OutputTransform transform;
    bool refreshing = false;
    const char *revoked = "unconfigured";

    const char *mismatch() const {
        const auto desks = VirtualDesktopManager::self();
        if (!home || desks->desktops().size() != 1 || desks->currentDesktop() != home
            || home->id() != desktopId) return "desktop";
        if (!panel || !backend || workspace()->outputs().size() != 1
            || workspace()->outputs().first() != panel || panel->backendOutput() != backend
            || !backend->isEnabled() || panel->isPlaceholder() || (!guest && !panel->isInternal())
            || panel->name() != connector || uuid.isEmpty() || panel->uuid() != uuid)
            return "panel identity";
        if (panel->scale() != 1.5 || backend->scale() != 1.5) return "scale";
        if (panel->geometryF() != geometry || panel->modeSize() != mode || backend->modeSize() != mode
            || panel->transform() != transform || backend->transform() != transform) return "geometry";
        return nullptr;
    }

public:
    bool guest = false;
    LogicalOutput *output() const { return panel; }

    // Lock, DPMS and session state block use, but cannot change identity.
    const char *refusal(bool protectedArtwork = false) const {
        if (revoked) return revoked;
        if (refreshing) return "refresh";
        if (auto reason = mismatch()) return reason;
        if (!protectedArtwork && waylandServer()->isScreenLocked()) return "locked";
        if (!kwinApp()->session()->isActive()) return "inactive";
        if (backend->dpmsMode() != BackendOutput::DpmsMode::On) return "power";
        return nullptr;
    }

    bool bind(const QJsonObject &cfg, const char *label, std::function<void()> cancel) {
        auto desks = VirtualDesktopManager::self();
        if (workspace()->outputs().size() != 1 || !desks->currentDesktop()) return false;
        panel = workspace()->outputs().first();
        backend = panel->backendOutput();
        if (!backend) return false;
        home = desks->currentDesktop();
        desktopId = cfg["home"].toString();
        connector = cfg["panel"].toString();
        guest = cfg["guest"].toBool() && connector == "WL-0";
        uuid = panel->uuid();
        geometry = panel->geometryF();
        mode = panel->modeSize();
        transform = panel->transform();
        revoked = mismatch();
        if (guest) qWarning() << label << "initial" << (revoked ? revoked : "approved");
        if (revoked || desktopId.isEmpty() || connector.isEmpty() || mode.isEmpty()) return false;

        auto revoke = [this, label, cancel](const char *reason) {
            if (!revoked) {
                revoked = reason;
                if (guest) qWarning() << label << "revoked" << reason;
                cancel();
            }
        };
        connect(panel, &LogicalOutput::aboutToChange, this, [this, cancel] {
            refreshing = true;
            cancel();
        });
        // outputsChanged is emitted after the final logical output list is
        // installed, including on backends that omit aboutToChange.
        connect(workspace(), &Workspace::outputsChanged, this, [this, label, cancel, revoke] {
            cancel();
            if (auto reason = mismatch()) revoke(reason);
            refreshing = false;
            if (guest) qWarning() << label << "refresh" << (revoked ? revoked : "same panel and Home");
        });
        auto identity = [revoke] { revoke("panel identity"); };
        connect(workspace(), &Workspace::outputAdded, this, identity);
        connect(workspace(), &Workspace::outputRemoved, this, identity);
        connect(backend, &BackendOutput::uuidChanged, this, identity);
        connect(backend, &BackendOutput::enabledChanged, this, identity);
        connect(panel, &LogicalOutput::scaleChanged, this, [revoke] { revoke("scale"); });
        connect(panel, &LogicalOutput::geometryChanged, this, [revoke] { revoke("geometry"); });
        connect(panel, &LogicalOutput::transformChanged, this, [revoke] { revoke("transform"); });
        auto desktop = [revoke] { revoke("desktop"); };
        connect(desks, &VirtualDesktopManager::countChanged, this, desktop);
        connect(desks, &VirtualDesktopManager::currentChanged, this, desktop);
        connect(desks, &VirtualDesktopManager::currentChanging, this, desktop);
        connect(backend, &BackendOutput::dpmsModeChanged, this, cancel);
        return true;
    }
};
}
