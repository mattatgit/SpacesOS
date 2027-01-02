// SPDX-License-Identifier: GPL-2.0-or-later
#pragma once

#include "homebinding.h"
#include "input.h"
#include "input_event.h"
#include "keyboard_input.h"
#include <KScreenLocker/ksldapp.h>
#include <QTimer>
#include <KIdleTime>
#include <optional>

namespace KWin {

// Independent of the study, greeter theme and the two unlocked idle deadlines.
// Only an approved, active, securely locked Home may request display sleep.
class LockedPanel final : public QObject, public InputEventFilter {
    HomeBinding &binding;
    QTimer deadline;
    int lockMs = 300000;
    bool suspending = false;
    // Retain only the dark-panel press until release, never prompt input.
    std::optional<quint32> wakeKey, wakeButton;

    bool locked() const {
        return ScreenLocker::KSldApp::self()->lockState() == ScreenLocker::KSldApp::Locked
            && waylandServer()->isScreenLocked();
    }

    bool allowed() const {
        return !suspending && locked() && !binding.refusal(true)
            && workspace()->dpmsState() == Workspace::DpmsState::On
            && binding.output()->backendOutput()->capabilities().testFlag(BackendOutput::Capability::Dpms);
    }

    void refresh() {
        deadline.stop();
        if (allowed()) deadline.start();
        if (!locked() || !kwinApp()->session()->isActive()) {
            wakeKey.reset();
            wakeButton.reset();
        }
    }

    bool activity() {
        if (deadline.isActive()) deadline.start();
        return false; // KWin owns delivery, lid policy and DPMS wake
    }

    bool dark() const {
        return locked() && workspace()->dpmsState() != Workspace::DpmsState::On;
    }

public:
    explicit LockedPanel(HomeBinding &home, std::chrono::milliseconds delay)
        : InputEventFilter(InputFilterOrder::PlaceholderOutput), binding(home) {
        deadline.setSingleShot(true);
        deadline.setTimerType(Qt::PreciseTimer);
        deadline.setInterval(delay);
        connect(&deadline, &QTimer::timeout, this, [this] {
            if (!allowed()) return;
            // KScreenLocker withdraws its idle registration while a
            // ScreenSaver or power-management inhibitor is held. As in Saver,
            // inspect that registration without ever resetting it.
            if (!input()->idleInhibitors().isEmpty()
                || !KIdleTime::instance()->idleTimeouts().values().contains(lockMs)) return refresh();
            workspace()->requestDpmsState(Workspace::DpmsState::Off);
        });
        connect(waylandServer(), &WaylandServer::lockStateChanged, this, &LockedPanel::refresh);
        auto session = kwinApp()->session();
        connect(session, &Session::activeChanged, this, &LockedPanel::refresh);
        connect(session, &Session::aboutToSleep, this, [this] { suspending = true; refresh(); });
        connect(session, &Session::awoke, this, [this] { suspending = false; refresh(); });
        connect(workspace(), &Workspace::dpmsStateChanged, this, &LockedPanel::refresh);
        connect(workspace(), &Workspace::outputsChanged, this, &LockedPanel::refresh);
        connect(binding.output()->backendOutput(), &BackendOutput::dpmsModeChanged,
                this, &LockedPanel::refresh);
        input()->installInputEventFilter(this);
        refresh();
    }

    void setTiming(int lock, int sleep) {
        lockMs = lock;
        if (deadline.interval() != sleep) deadline.setInterval(sleep);
    }

    int sleepMs() const { return deadline.interval(); }

    void invalidate() { deadline.stop(); }

    // Run just before KWin's native DPMS filter. It consumes the waking
    // press and removes itself synchronously. Swallow its repeat/release
    // tail as well, without a time window that loses the next keystroke.
    bool keyboardKey(KeyboardKeyEvent *e) override {
        if (e->state != KeyboardKeyState::Pressed && wakeKey == e->nativeScanCode) {
            if (e->state == KeyboardKeyState::Released) wakeKey.reset();
            return true;
        }
        // Native DPMS deliberately passes through media and ACPI keys.
        // Only pair keys that could edit or dismiss the password prompt.
        if (e->state == KeyboardKeyState::Pressed && dark()
            && (!e->text.isEmpty() || e->key == Qt::Key_Escape || e->key == Qt::Key_Backspace)) {
            wakeKey = e->nativeScanCode;
            input()->keyboard()->addFilteredKey(e->nativeScanCode);
        }
        return activity();
    }
    bool pointerButton(PointerButtonEvent *e) override {
        if (e->state == PointerButtonState::Released && wakeButton == e->nativeButton) {
            wakeButton.reset();
            return true;
        }
        if (e->state == PointerButtonState::Pressed && dark()) wakeButton = e->nativeButton;
        return activity();
    }
    bool pointerMotion(PointerMotionEvent *e) override {
        if (!e->warp) activity();
        return false;
    }
    bool pointerAxis(PointerAxisEvent *) override { return activity(); }
    bool touchDown(TouchDownEvent *) override { return activity(); }
    bool touchMotion(TouchMotionEvent *) override { return activity(); }
    bool touchUp(TouchUpEvent *) override { return activity(); }
    bool swipeGestureBegin(PointerSwipeGestureBeginEvent *) override { return activity(); }
    bool pinchGestureBegin(PointerPinchGestureBeginEvent *) override { return activity(); }
    bool holdGestureBegin(PointerHoldGestureBeginEvent *) override { return activity(); }
    bool tabletToolTipEvent(TabletToolTipEvent *) override { return activity(); }
    bool tabletToolButtonEvent(TabletToolButtonEvent *) override { return activity(); }
};
}
