// SPDX-License-Identifier: GPL-2.0-or-later
#include "plugin.h"
#include "main.h"
#include "scene/imageitem.h"
#include "scene/shadowitem.h"
#include "scene/windowitem.h"
#include "window.h"
#include "wayland/surface.h"
#include "workspace.h"

#include <KConfigGroup>
#include <QCache>
#include <QPointer>
#include <array>
#include <cmath>

namespace KWin {
namespace {
// All dimensions are logical pixels. Rasterise a small, size-independent
// kernel once. Only straight sections stretch when the window is resized.
constexpr int padding = 48;
constexpr int reach = 32;
constexpr int density = 2;
constexpr qreal resting = 0.76;
constexpr qreal uniform = 0.88;

struct Layer {
    double sigma, offset, opacity;
    double coverage(double x, double y) const {
        const double scale = std::sqrt(2.0) * sigma;
        return 0.25 * opacity * std::erfc(-x / scale) * std::erfc(-y / scale);
    }
};
constexpr Layer ambient{13, 4, 0.20};
constexpr Layer contact{3.8, 1.5, 0.14};

// Distances point inward from the two nearest edges. Along straight
// sections one axis is effectively infinite. The center is never filled.
QImage mask(int col, int row, int radius, int inset)
{
    // Shared, bounded CPU cache. The compositor owns the per-device textures.
    static QCache<int, QImage> cache(32);
    const int key = (3 * row + col) * 4096 + radius * 64 + inset;
    if (const auto cached = cache.object(key)) return *cached;
    const int length = (padding + inset) * density;
    QImage image(col == 1 ? 1 : length, row == 1 ? 1 : length, QImage::Format_ARGB32_Premultiplied);
    image.fill(Qt::transparent);
    auto inward = [length](int axis, int p) {
        if (axis == 1) return 1000.0;
        return ((axis == 0 ? p : length - 1 - p) + 0.5) / density - padding;
    };
    for (int j = 0; j < image.height(); ++j) {
        const double y = inward(row, j);
        auto line = reinterpret_cast<QRgb *>(image.scanLine(j));
        for (int i = 0; i < image.width(); ++i) {
            const double x = inward(col, i);
            // A subpixel of overlap under an opaque rounded frame prevents
            // a light seam between the two antialiased contours.
            if (x >= 0 && y >= 0 && (x >= radius || y >= radius
                    || std::hypot(radius - x, radius - y) <= radius - 0.75)) continue;
            const double a = ambient.coverage(x, y + (row - 1) * ambient.offset)
                + contact.coverage(x, y + (row - 1) * contact.offset);
            line[i] = qRgba(0, 0, 0, qRound(a * 255));
        }
    }
    cache.insert(key, new QImage(image));
    return image;
}

class Frame final : public QObject {
public:
    Frame(Window *window, QObject *owner, bool depth)
        : QObject(owner), w(window), item(w->windowItem()), vary(depth)
    {
        connect(item, &QObject::destroyed, this, [this] { delete this; });
        if (w->surface() && w->resourceClass() == QStringLiteral("org.spacesos.Shell"))
            connect(w->surface(), &SurfaceInterface::inputChanged, this, &Frame::update);
        connect(w, &Window::shadowChanged, this, &Frame::update);
        connect(w, &Window::decorationChanged, this, &Frame::update);
        connect(w, &Window::borderRadiusChanged, this, &Frame::update);
        connect(w, &Window::frameGeometryChanged, this, &Frame::update);
        connect(w, &Window::bufferGeometryChanged, this, &Frame::update);
        connect(w, &Window::fullScreenChanged, this, &Frame::update);
        connect(w, &Window::maximizedChanged, this, &Frame::update);
        connect(w, &Window::quickTileModeChanged, this, &Frame::update);
        connect(w, &Window::tileChanged, this, &Frame::update);
        connect(w, &Window::activeChanged, this, &Frame::update);
        update();
    }

    ~Frame() override {
        if (native) native->setOpacity(original);
    }

private:
    void update()
    {
        if (w->isDeleted()) return;
        const auto frame = w->frameGeometry();
        const auto buffer = w->bufferGeometry();
        // Extra client pixels outside xdg window geometry can already
        // contain a painted shadow. Never clip them or draw underneath.
        const bool client = !w->isDecorated() && (buffer.left() < frame.left() - 1
            || buffer.top() < frame.top() - 1 || buffer.right() > frame.right() + 1
            || buffer.bottom() > frame.bottom() + 1);
        if (native != item->shadowItem()) {
            native = item->shadowItem();
            if (native) original = native->opacity();
        }
        if (native) native->setOpacity(0);

        const bool show = !client && w->wantsShadowToBeRendered()
            && w->maximizeMode() == MaximizeRestore && !w->quickTileMode() && !w->tile()
            && !frame.isEmpty();
        if (!show) {
            for (auto &part : parts) if (part) part->setVisible(false);
            return;
        }
        auto radii = w->borderRadius();
        // Frameless Settings has no server decoration to supply its radius.
        // Recognise the shell's rounded input mask, never the translated title.
        // Do not round rectangular clients or change compositor clipping.
        if (radii.isNull() && !w->isDecorated() && w->surface()
            && w->resourceClass() == QStringLiteral("org.spacesos.Shell")) {
            const auto input = w->surface()->input();
            if (!input.contains(QPointF(1, 1)) && input.contains(QPointF(16, 1))
                && input.contains(QPointF(1, 16))) radii = BorderRadius(16);
        }
        const std::array<qreal, 9> corners{radii.topLeft(), 0, radii.topRight(),
            0, 0, 0, radii.bottomLeft(), 0, radii.bottomRight()};
        const int inset = std::min(reach, int(std::min(frame.width(), frame.height()) / 2));
        const auto cuts = [inset](qreal size) {
            return std::array<qreal, 4>{-padding, qreal(inset), size - inset, size + padding};
        };
        const auto x = cuts(frame.width());
        const auto y = cuts(frame.height());
        for (int index = 0; index < 9; ++index) {
            if (index == 4) continue;
            const int col = index % 3;
            const int row = index / 3;
            auto &part = parts[index];
            const int radius = qBound(0, qRound(corners[index]), inset);
            if (!part) {
                part = std::make_unique<ImageItem>(item);
                part->setZ(-1);
            }
            if (previousInset != inset || previous[index] != radius) {
                part->setImage(mask(col, row, radius, inset));
                previous[index] = radius;
            }
            part->setPosition({x[col], y[row]});
            part->setSize({x[col + 1] - x[col], y[row + 1] - y[row]});
            part->setOpacity(vary ? (w->isActive() ? 1.0 : resting) : uniform);
            part->setVisible(true);
        }
        previousInset = inset;
    }

    Window *const w;
    WindowItem *const item;
    const bool vary;
    QPointer<ShadowItem> native;
    qreal original = 1.0;
    int previousInset = -1;
    std::array<int, 9> previous{};
    std::array<std::unique_ptr<ImageItem>, 9> parts;
};

class Shadows final : public Plugin {
public:
    Shadows() {
        const bool vary = kwinApp()->config()->group("SpacesShadows").readEntry("ActiveDepth", true);
        const auto attach = [this, vary](Window *w) {
            if (!w->windowItem() || !w->inherits("KWin::XdgToplevelWindow")
                || (!w->isNormalWindow() && !w->isDialog()) || w->isPopupWindow()
                || w->isLockScreen() || w->isLockScreenOverlay() || w->isInternal()) return;
            new Frame(w, this, vary);
        };
        connect(workspace(), &Workspace::windowAdded, this, attach);
        for (auto w : workspace()->windows()) attach(w);
    }
};
}
class Factory final : public PluginFactory {
    Q_OBJECT
    Q_PLUGIN_METADATA(IID PluginFactory_iid FILE "spaces.json")
    Q_INTERFACES(KWin::PluginFactory)
public:
    std::unique_ptr<Plugin> create() const override { return std::make_unique<Shadows>(); }
};
}
#include "shadows.moc"
