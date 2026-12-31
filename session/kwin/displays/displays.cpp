// SPDX-License-Identifier: GPL-2.0-or-later
// Login-only containment. No new backend may present Home, even before Qt
// learns that an output exists or when a client requests mirroring.
#include "plugin.h"
#include "main.h"
#include "workspace.h"
#include "window.h"
#include "core/backendoutput.h"
#include "core/output.h"
#include "core/outputbackend.h"
#include "core/outputconfiguration.h"
#include "core/renderbackend.h"
#include "core/renderloop.h"
#include "scene/imageitem.h"
#include "scene/workspacescene.h"
#include <KScreenLocker/ksldapp.h>
#include <QFuture>
#include <QPointer>
#include <QPromise>
#include <QTimer>

namespace KWin {
using Locker = ScreenLocker::KSldApp;

static bool builtIn(BackendOutput *output)
{
    return output->isInternal() && !output->isPlaceholder() && !output->isNonDesktop();
}

// Locking input does not retire the last desktop buffer. Put an opaque
// item above the scene immediately. Only presentation of a frame containing
// this particular cover can acknowledge the display lock. An older flip,
// a discarded frame or a repaint on another output cannot satisfy it.
class LockCover final : public ImageItem {
    QPromise<void> shown;
    QPointer<LogicalOutput> target;
    quint64 binding = 0;
    bool pending = true;

    struct Feedback final : PresentationFeedback {
        QPointer<LockCover> cover;
        const quint64 binding;
        explicit Feedback(LockCover *item) : cover(item), binding(item->binding) {}

        void presented(OutputFrame *, std::chrono::nanoseconds, PresentationMode,
                       PresentationFeedbackFlags) override
        {
            if (!cover || !cover->pending || !cover->target || binding != cover->binding
                || Locker::self()->lockState() != Locker::Locked) return;
            cover->pending = false;
            cover->shown.finish();
            cover->setVisible(false); // reveal only KWin's native locked scene
        }
    };

    void handleFramePainted(SceneView *, LogicalOutput *output, OutputFrame *frame,
                            std::chrono::milliseconds) override
    {
        if (pending && frame && target && output == target && Locker::self()->lockState() == Locker::Locked)
            frame->addFeedback(std::make_shared<Feedback>(this), {});
    }

public:
    LockCover() : ImageItem(kwinApp()->scene()->overlayItem())
    {
        shown.start();
        QImage black(1, 1, QImage::Format_ARGB32_Premultiplied);
        black.fill(Qt::black);
        setImage(black);
    }

    QFuture<void> presentation() { return shown.future(); }

    void bind(BackendOutput *panel)
    {
        if (!pending) return;
        ++binding; // ignore a late presentation from the previous layout
        target = panel && panel->isEnabled() && panel->replicationSource().isEmpty()
            ? workspace()->findOutput(panel) : nullptr;
        if (!target || target->backendOutput() != panel) {
            target = nullptr;
            return;
        }
        const auto rect = target->geometryF();
        setPosition({rect.x(), rect.y()});
        setSize({rect.width(), rect.height()});
        kwinApp()->scene()->addRepaintFull();
    }
};

class DisplayGuard final : public Plugin {
    OutputBackend *const backend = kwinApp()->outputBackend();
    const QString connector;
    QPointer<BackendOutput> panel;
    QPointer<Window> displaced;
    std::unique_ptr<LockCover> cover;
    QTimer settle;
    int attempts = 0;
    bool applying = false;

    void trackPanel(BackendOutput *output)
    {
        panel = output;
        connect(output, &BackendOutput::aboutToChange, this, [this, output](OutputChangeSet *change) {
            // Acquire the native lock before KWin can move the editor away
            // or another observer can lock in response to the new layout.
            if (output == panel && change->enabled == false && !applying) secure();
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
        auto *locker = Locker::self();
        if (locker->lockState() == Locker::Unlocked) {
            cover = std::make_unique<LockCover>();
            cover->bind(panel);
            // VT handoff removes the DRM device itself. There is then no
            // trusted scanout to wait for, and all other heads are inhibited.
            // Keep the cover for the panel's return under native lock.
            if (panel)
                locker->setProperty("_spacesDisplayFrame", QVariant::fromValue(cover->presentation()));
        }
        locker->lock(ScreenLocker::EstablishLock::Immediate);
        locker->setProperty("_spacesDisplayFrame", {});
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
        connect(Locker::self(), &Locker::unlocked, this, [this] { cover.reset(); });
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
            if (cover) cover->bind(panel);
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
