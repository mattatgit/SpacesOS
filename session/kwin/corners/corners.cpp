// SPDX-License-Identifier: GPL-2.0-or-later
// Output decoration only. No surfaces, input regions, struts or frame timer.
#include "plugin.h"
#include "main.h"
#include "core/output.h"
#include "scene/imageitem.h"
#include "scene/workspacescene.h"
#include "wayland_server.h"
#include "window.h"
#include "workspace.h"

#include <QPainter>
#include <QPointer>
#include <array>

namespace KWin {
namespace {
constexpr int radius = 20;

QImage mask(int pixels)
{
    QImage result(pixels, pixels, QImage::Format_ARGB32_Premultiplied);
    result.fill(Qt::black);
    QPainter p(&result);
    p.setRenderHint(QPainter::Antialiasing);
    p.setCompositionMode(QPainter::CompositionMode_Clear);
    p.setPen(Qt::NoPen);
    p.setBrush(Qt::black);
    p.drawEllipse(QPointF(pixels, pixels), pixels, pixels);
    return result;
}

class Corners final : public Plugin {
    QPointer<LogicalOutput> panel;
    std::array<std::unique_ptr<ImageItem>, 4> corners;

    void updateVisibility()
    {
        if (!panel) return;
        bool show = !waylandServer()->isScreenLocked();
        for (Window *w : workspace()->windows()) {
            if (!w->isDeleted() && w->isFullScreen() && w->isShown()
                && w->isOnCurrentDesktop() && w->isOnCurrentActivity()) {
                show = false;
                break;
            }
        }
        for (const auto &part : corners) part->setVisible(show);
    }

    void layout()
    {
        if (!panel) return;
        const auto rect = panel->geometryF();
        const auto topLeft = mask(qRound(radius * panel->scale()));
        for (int i = 0; i < 4; ++i) {
            auto &part = corners[i];
            if (!part) {
                part = std::make_unique<ImageItem>(kwinApp()->scene()->overlayItem());
                part->setObjectName(QStringLiteral("spaces-display-corner"));
                part->setSize(QSizeF(radius, radius));
            }
            const bool right = i & 1;
            const bool bottom = i & 2;
            part->setImage(topLeft.flipped((right ? Qt::Horizontal : Qt::Orientations{})
                                          | (bottom ? Qt::Vertical : Qt::Orientations{})));
            part->setPosition({rect.x() + (right ? rect.width() - radius : 0),
                               rect.y() + (bottom ? rect.height() - radius : 0)});
        }
        updateVisibility();
    }

    void bindOutput()
    {
        if (panel) disconnect(panel, nullptr, this, nullptr);
        const auto outputs = workspace()->outputs();
        panel = outputs.size() == 1 ? outputs.first() : nullptr;
        if (!panel) {
            for (auto &part : corners) part.reset();
            return;
        }
        connect(panel, &LogicalOutput::geometryChanged, this, &Corners::layout);
        connect(panel, &LogicalOutput::scaleChanged, this, &Corners::layout);
        layout();
    }

public:
    Corners()
    {
        const auto track = [this](Window *w) {
            connect(w, &Window::fullScreenChanged, this, &Corners::updateVisibility);
            connect(w, &Window::minimizedChanged, this, &Corners::updateVisibility);
            connect(w, &Window::hiddenChanged, this, &Corners::updateVisibility);
            updateVisibility();
        };
        connect(workspace(), &Workspace::outputsChanged, this, &Corners::bindOutput);
        connect(waylandServer(), &WaylandServer::lockStateChanged, this, &Corners::updateVisibility);
        connect(workspace(), &Workspace::windowAdded, this, track);
        connect(workspace(), &Workspace::windowRemoved, this, &Corners::updateVisibility);
        for (auto *w : workspace()->windows()) track(w);
        bindOutput();
    }
};
}

class Factory final : public PluginFactory {
    Q_OBJECT
    Q_PLUGIN_METADATA(IID PluginFactory_iid FILE "spaces.json")
    Q_INTERFACES(KWin::PluginFactory)
public:
    std::unique_ptr<Plugin> create() const override { return std::make_unique<Corners>(); }
};
}
#include "corners.moc"
