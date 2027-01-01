// SPDX-License-Identifier: GPL-2.0-or-later
#pragma once

#include "homebinding.h"
#include "input_event.h"
#include "pointer_input.h"
#include "wayland/seat.h"
#include "window.h"
#include <QTimer>

namespace KWin {

// Observe the existing pointer stream. Never reserve a KWin electric border,
// take a grab, move the cursor, or delay delivery to a client.
class HotCorners {
    HomeBinding &home;
    int enabled = 0;
    int occupied = 0;
    QTimer dwell;

    int corner(const QPointF &p) const {
        if (!home.output()) return 0;
        const auto r = home.output()->geometryF();
        if (!r.contains(p)) return 0;
        constexpr int edge = 4; // logical pixels, independent of panel scale
        const int side = p.x() < r.left() + edge ? 1 : p.x() >= r.right() - edge ? 2 : 0;
        if (p.y() < r.top() + edge) return side;
        if (p.y() >= r.bottom() - edge) return side << 2;
        return 0;
    }

    static bool menu(Window *w) {
        return !w->isDeleted() && w->isShown() && !w->isTooltip()
            && (w->hasPopupGrab() || w->isPopupWindow() || w->isMenu()
                || w->isPopupMenu() || w->isDropdownMenu() || w->applicationMenuActive());
    }

    static bool busy() {
        if (input()->pointer()->areButtonsPressed() || input()->pointer()->isConstrained()
            || waylandServer()->seat()->isDrag() || workspace()->moveResizeWindow()
            || workspace()->dpmsState() != Workspace::DpmsState::On) return true;
        for (auto *w : workspace()->windows())
            if (menu(w)) return true;
        return false;
    }

public:
    explicit HotCorners(HomeBinding &binding, std::function<void()> preview) : home(binding) {
        dwell.setSingleShot(true);
        dwell.setTimerType(Qt::PreciseTimer);
        dwell.setInterval(300);
        QObject::connect(&dwell, &QTimer::timeout, &dwell, [this, preview] {
            if ((occupied & enabled) && corner(input()->pointer()->pos()) == occupied && !busy())
                preview();
        });
        QObject::connect(workspace(), &Workspace::windowAdded, &dwell, [this](Window *w) {
            if (dwell.isActive() && menu(w)) cancel();
        });
        QObject::connect(workspace(), &Workspace::dpmsStateChanged, &dwell, [this] { sync(); });
        QObject::connect(kwinApp()->session(), &Session::aboutToSleep, &dwell, [this] { cancel(); });
    }

    // Cancellation consumes the entry, never the input. Another motion in
    // the same corner after a click, menu dismissal or wake cannot re-arm it.
    void cancel() { dwell.stop(); }

    void sync() {
        cancel();
        occupied = enabled ? corner(input()->pointer()->pos()) : 0;
    }

    void setMask(int mask) {
        enabled = mask >= 0 && mask <= 15 ? mask : 0;
        sync();
    }

    void motion(const PointerMotionEvent *e, bool available) {
        if (!enabled) return;
        const int next = corner(e->position);
        const bool entered = next != occupied;
        occupied = next;
        if (entered || e->warp || e->buttons || !available) cancel();
        if (entered && (next & enabled) && !e->warp && !e->buttons && available && !busy())
            dwell.start();
    }
};
}
