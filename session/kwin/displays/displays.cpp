// SPDX-License-Identifier: GPL-2.0-or-later
// Login-only containment. No new backend may present Home, even before Qt
// learns that an output exists or when a client requests mirroring.
#include "plugin.h"
#include "main.h"
#include "workspace.h"
#include "window.h"
#include "core/backendoutput.h"
#include "core/outputbackend.h"
#include "core/outputconfiguration.h"
#include "core/renderloop.h"
#include <KScreenLocker/ksldapp.h>
#include <QPointer>
#include <QTimer>

namespace KWin {
using Locker = ScreenLocker::KSldApp;

static bool builtIn(BackendOutput *output)
{
    return output->isInternal() && !output->isPlaceholder() && !output->isNonDesktop();
}

class DisplayGuard final : public Plugin {
    OutputBackend *const backend = kwinApp()->outputBackend();
    const QString connector;
    QPointer<BackendOutput> panel;
    QPointer<Window> displaced;
    QTimer settle;
    int attempts = 0;
    bool applying = false;

    void trackPanel(BackendOutput *output)
    {
        panel = output;
        connect(output, &BackendOutput::aboutToChange, this, [this, output](OutputChangeSet *change) {
            if (output == panel && change->enabled == false) rememberFocus();
        });
    }

    void rememberFocus()
    {
        auto *active = workspace()->activeWindow();
        if (Locker::self()->lockState() == Locker::Unlocked && active
            && active->isNormalWindow() && !active->skipSwitcher())
            displaced = active;
    }

    void resumeFocus()
    {
        // Removing a logical output can leave no keyboard target. Never
        // displace a new focus owner or unminimise a window on unlock.
        auto *window = displaced.data();
        displaced.clear();
        auto *current = workspace()->activeWindow();
        // A remapped layer-shell wallpaper has DesktopLayer but a normal
        // window type because it uses a custom namespace.
        if (!window || (current && current->layer() != DesktopLayer) || needsRepair()
            || Locker::self()->lockState() != Locker::Unlocked || window->isDeleted()
            || !window->isShown() || !window->isOnCurrentDesktop() || !window->isOnCurrentActivity()
            || window->isHiddenByShowDesktop() || window->isMinimized()) return;
        workspace()->requestFocus(window);
    }

    void quarantine(BackendOutput *output)
    {
        // outputAdded runs synchronously, before outputsQueried, layer
        // assignment and the first frame. Never resume this untrusted loop
        // when the locker goes away. Disabled outputs can be re-enabled.
        output->renderLoop()->inhibit();
    }

    void secure()
    {
        rememberFocus();
        Locker::self()->lock(ScreenLocker::EstablishLock::Immediate);
        attempts = 0;
        settle.start(0);
    }

    bool needsRepair() const
    {
        if (!panel || !panel->isEnabled() || !panel->replicationSource().isEmpty())
            return true;
        for (auto *o : backend->outputs()) {
            if (o != panel && o->isEnabled() && !o->isNonDesktop())
                return true;
        }
        return false;
    }

    void restore()
    {
        if (!panel || !needsRepair()) return;
        // Never re-enter a backend transaction from an output signal.
        OutputConfiguration config;
        for (auto *o : backend->outputs()) {
            if (o->isNonDesktop()) continue;
            const auto change = config.changeSet(o);
            change->enabled = o == panel;
            change->replicationSource = QString();
            if (o == panel) {
                change->pos = QPoint(0, 0);
                change->priority = 1;
                change->scale = 1.5;
                change->scaleSetting = 1.5;
            }
        }
        applying = true;
        const auto result = workspace()->applyOutputConfiguration(config);
        applying = false;
        if (!result || needsRepair()) {
            // A modeset may still be in flight. Leave blocked outputs
            // inhibited and the shell guard intact if the retry also fails.
            if (++attempts < 3) settle.start(250);
            else qWarning() << "Spaces could not restore the internal panel";
        }
    }

public:
    explicit DisplayGuard(BackendOutput *approved)
        : connector(approved->name())
    {
        trackPanel(approved);
        connect(Locker::self(), &Locker::unlocked, this, &DisplayGuard::resumeFocus, Qt::QueuedConnection);
        settle.setSingleShot(true);
        connect(&settle, &QTimer::timeout, this, &DisplayGuard::restore);
        for (auto *o : backend->outputs())
            if (o != panel) quarantine(o);

        connect(backend, &OutputBackend::outputAdded, this, [this](BackendOutput *o) {
            if (!panel && builtIn(o) && o->name() == connector) trackPanel(o);
            else quarantine(o);
            secure();
        });
        connect(backend, &OutputBackend::outputRemoved, this, [this](BackendOutput *o) {
            if (o == panel) panel = nullptr;
            secure();
        });
        connect(workspace(), &Workspace::outputsChanged, this, [this] {
            if (!applying && needsRepair()) secure();
        });
        // Startup can have a second monitor already attached. No clients
        // are admitted by the supervisor until it verifies the final layout.
        settle.start(0);
    }
};

class Factory final : public PluginFactory {
    Q_OBJECT
    Q_PLUGIN_METADATA(IID PluginFactory_iid FILE "spaces.json")
    Q_INTERFACES(KWin::PluginFactory)
public:
    std::unique_ptr<Plugin> create() const override
    {
        BackendOutput *panel = nullptr;
        for (auto *o : kwinApp()->outputBackend()->outputs()) {
            if (!builtIn(o)) continue;
            if (panel) return nullptr;
            panel = o;
        }
        if (!panel) return nullptr;
        return std::make_unique<DisplayGuard>(panel);
    }
};
}
#include "displays.moc"
