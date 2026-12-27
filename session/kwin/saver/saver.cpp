// SPDX-License-Identifier: GPL-2.0-or-later
// One optional presentation on an already authenticated single-panel Home.
// KWin owns idle, focus and wake input. KScreenLocker remains independent.
#include "plugin.h"
#include "main.h"
#include "workspace.h"
#include "window.h"
#include "virtualdesktops.h"
#include "core/session.h"
#include "core/output.h"
#include "core/backendoutput.h"
#include "cursor.h"
#include "idledetector.h"
#include "input.h"
#include "input_event.h"
#include "keyboard_input.h"
#include "wayland_server.h"
#include <KScreenLocker/ksldapp.h>
#include <KIdleTime>
#include <QFileInfo>
#include <QJsonDocument>
#include <QJsonObject>
#include <QPointer>
#include <QProcess>
#include <QSet>
#include <QSocketNotifier>
#include <QTimer>
#include <fcntl.h>
#include <signal.h>
#include <sys/prctl.h>
#include <sys/socket.h>
#include <unistd.h>

namespace KWin {
using namespace std::chrono_literals;
using Locker = ScreenLocker::KSldApp;

class Saver final : public Plugin, public InputEventFilter {
    int fd = -1;
    bool bound = false;
    bool playing = false;
    bool visible = false;
    bool cancelling = false;
    QString program;
    QString study = QStringLiteral("off");
    pid_t shell = 0;
    QPointer<LogicalOutput> panel;
    QPointer<VirtualDesktop> home;
    QPointer<Window> previous;
    QPointer<Window> artwork;
    QList<std::pair<QPointer<Window>, qreal>> hidden;
    QProcess child;
    QTimer startup;
    QTimer health;
    QTimer scrollTail;
    QSet<quint32> keys, buttons;
    QSet<qint32> touches;
    QString comparison;

    bool eligible() const {
        const auto desks = VirtualDesktopManager::self();
        // The legacy screensaver / power inhibitor removes the locker's
        // five-minute timeout. Observe its presence, never register or reset it.
        return bound && panel && home && kwinApp()->session()->isActive()
            && Locker::self()->lockState() == Locker::Unlocked
            && input()->idleInhibitors().isEmpty()
            && KIdleTime::instance()->idleTimeouts().values().contains(300000)
            && workspace()->outputs().size() == 1 && workspace()->outputs().first() == panel
            && panel->scale() == 1.5 && panel->backendOutput()
            && panel->backendOutput()->dpmsMode() == BackendOutput::DpmsMode::On
            && desks->desktops().size() == 1 && desks->currentDesktop() == home;
    }

    void hideShell(Window *w) {
        if (w->pid() != shell || w->isLockScreen() || w->isDeleted()) return;
        hidden.append({w, w->opacity()});
        w->setOpacity(0);
    }

    void mapped(Window *w) {
        if (!playing || !child.processId()) return;
        if (w->pid() != child.processId()) {
            if (visible) hideShell(w);
            return;
        }
        w->setSkipTaskbar(true);
        w->setSkipSwitcher(true);
        w->setSkipPager(true);
        w->setSkipCloseAnimation(true);
        if (cancelling || !eligible() || !w->isFullScreen() || w->frameGeometry() != panel->geometry()) {
            w->setOpacity(0);
            stop();
            return;
        }
        startup.stop();
        artwork = w;
        visible = true;
        for (auto *win : workspace()->windows()) hideShell(win);
        workspace()->activateWindow(w, true);
        Cursors::self()->hideCursor();
    }

    void finish() {
        if (!playing) return;
        playing = cancelling = false;
        startup.stop();
        health.stop();
        if (visible) {
            Cursors::self()->showCursor();
            for (auto &[window, opacity] : hidden)
                if (window && !window->isDeleted()) window->setOpacity(opacity);
            hidden.clear();
            visible = false;
        }
        auto restore = previous;
        previous.clear();
        artwork.clear();
        // Do not activate a different document or switch desktops if the
        // original window has gone away or the session has since locked.
        QTimer::singleShot(0, this, [this, restore] {
            if (!playing && restore && !restore->isDeleted() && eligible() && restore->isShown()
                && restore->isOnCurrentDesktop() && restore->isOnCurrentActivity())
                workspace()->requestFocus(restore);
        });
    }

    void stop() {
        if (!playing || cancelling) return;
        cancelling = true;
        child.kill(); // asynchronous, never wait on the greeter or input path
    }

    void launch() {
        if (playing || study == "off" || !eligible() || !QFileInfo(program).isExecutable()) return;
        previous = workspace()->activeWindow();
        playing = true;
        QStringList args = {"--fullscreen", "--artwork", "ridgeline", "--study", study, "--fps", "30"};
        if (comparison == "hold") args << "--hold" << "4";
        if (comparison == "benchmark") args << "--benchmark" << "94";
        startup.start(6000);
        health.start(120);
        child.start(program, args, QIODevice::ReadOnly);
    }

    void interrupt() {
        keys.clear();
        buttons.clear();
        touches.clear();
        scrollTail.stop();
        stop();
    }

    void configure(const QJsonObject &cfg) {
        if (workspace()->outputs().size() != 1) return;
        panel = workspace()->outputs().first();
        home = VirtualDesktopManager::self()->currentDesktop();
        const bool guest = panel->name() == "WL-0" && cfg["guest"].toBool();
        if (!home || !panel->backendOutput() || (!guest && !panel->isInternal())
            || panel->name() != cfg["panel"].toString() || home->id() != cfg["home"].toString()) return;
        program = cfg["player"].toString();
        const auto display = cfg["display"].toString();
        shell = cfg["shell"].toInt();
        if (display.isEmpty() || shell <= 0 || !program.startsWith('/')) return;
        QProcessEnvironment env;
        for (auto name : {"HOME", "LANG", "XDG_RUNTIME_DIR", "XDG_CACHE_HOME", "XDG_DATA_DIRS"})
            if (qEnvironmentVariableIsSet(name)) env.insert(name, qEnvironmentVariable(name));
        env.insert("WAYLAND_DISPLAY", display);
        env.insert("XDG_SESSION_TYPE", "wayland");
        int delay = 120000;
        if (guest) {
            // Only the private Wayland test parent can request a comparison.
            comparison = cfg["comparison"].toString();
            delay = qBound(500, cfg["delay"].toInt(delay), 360000);
        }
        child.setProcessEnvironment(env);
        child.setStandardOutputFile(QProcess::nullDevice());
        if (guest) child.setProcessChannelMode(QProcess::ForwardedErrorChannel);
        else child.setStandardErrorFile(QProcess::nullDevice());
        child.setUnixProcessParameters(QProcess::UnixProcessFlag::CloseFileDescriptors);
        const auto parent = ::getpid();
        child.setChildProcessModifier([parent] {
            if (::prctl(PR_SET_PDEATHSIG, SIGKILL) || ::getppid() != parent) ::_exit(1);
        });
        auto revoke = [this] { bound = false; stop(); };
        connect(workspace(), &Workspace::outputsChanged, this, revoke);
        connect(panel, &LogicalOutput::geometryChanged, this, revoke);
        connect(panel, &LogicalOutput::scaleChanged, this, revoke);
        connect(panel, &LogicalOutput::aboutToChange, this, &Saver::stop);
        connect(panel->backendOutput(), &BackendOutput::dpmsModeChanged, this, &Saver::stop);
        auto desks = VirtualDesktopManager::self();
        connect(desks, &VirtualDesktopManager::countChanged, this, revoke);
        connect(desks, &VirtualDesktopManager::currentChanged, this, revoke);
        connect(desks, &VirtualDesktopManager::currentChanging, this, revoke);
        connect(waylandServer(), &WaylandServer::lockStateChanged, this, &Saver::interrupt);
        connect(kwinApp()->session(), &Session::activeChanged, this, &Saver::interrupt);
        connect(workspace(), &Workspace::windowAdded, this, &Saver::mapped);
        connect(workspace(), &Workspace::windowRemoved, this, [this](Window *w) {
            if (artwork == w) stop();
        });
        startup.setSingleShot(true);
        scrollTail.setSingleShot(true);
        connect(&startup, &QTimer::timeout, this, &Saver::stop);
        connect(&health, &QTimer::timeout, this, [this] {
            if (!eligible() || (visible && (!artwork || !artwork->isActive() || !artwork->isFullScreen()))) stop();
        });
        connect(&child, &QProcess::started, this, [this] { if (cancelling) child.kill(); });
        connect(&child, &QProcess::finished, this, &Saver::finish);
        connect(&child, &QProcess::errorOccurred, this, [this](QProcess::ProcessError error) {
            if (error == QProcess::FailedToStart) finish();
        });
        // One idle edge per real cycle, including failed/early player exits.
        auto idle = new IdleDetector(std::chrono::milliseconds(delay), IdleDetector::OperatingMode::FollowsInhibitors, this);
        connect(idle, &IdleDetector::idle, this, &Saver::launch);
        connect(idle, &IdleDetector::resumed, this, &Saver::stop, Qt::QueuedConnection);
        input()->installInputEventFilter(this);
        bound = true;
        select(cfg["study"].toString());
    }

    void select(const QString &value) {
        if (value != "range" && value != "pulse" && value != "drift" && value != "off") return;
        if (study != value) stop();
        study = value;
    }

    bool wake() {
        if (!playing || Locker::self()->lockState() != Locker::Unlocked) return false;
        stop();
        return true;
    }

public:
    Saver() : InputEventFilter(InputFilterOrder::LockScreen) {
        bool ok;
        const int raw = qEnvironmentVariableIntValue("SPACES_SAVER_FD", &ok);
        qunsetenv("SPACES_SAVER_FD");
        if (!ok || raw < 3 || ::fcntl(raw, F_SETFD, FD_CLOEXEC) < 0) return;
        fd = raw;
        auto gate = new QSocketNotifier(fd, QSocketNotifier::Read, this);
        connect(gate, &QSocketNotifier::activated, this, [this, gate] {
            char packet[4096];
            auto n = ::recv(fd, packet, sizeof(packet), MSG_DONTWAIT);
            if (n <= 0 || n >= sizeof(packet)) {
                gate->setEnabled(false);
                bound = false;
                stop();
                return;
            }
            if (!panel) configure(QJsonDocument::fromJson(QByteArray(packet, n)).object());
            else if (bound) {
                const auto value = QString::fromUtf8(packet, n);
                if (value == "preview") launch();
                else select(value);
            }
        });
    }
    ~Saver() override {
        stop();
        if (fd >= 0) ::close(fd);
    }

    bool keyboardKey(KeyboardKeyEvent *e) override {
        if (e->state == KeyboardKeyState::Released && keys.remove(e->nativeScanCode)) return true;
        if (keys.contains(e->nativeScanCode)) return true;
        if (keys.isEmpty() && !wake()) return false;
        if (e->state == KeyboardKeyState::Pressed) {
            keys.insert(e->nativeScanCode);
            input()->keyboard()->addFilteredKey(e->nativeScanCode);
        }
        return true;
    }
    bool pointerMotion(PointerMotionEvent *e) override { return !e->warp && wake(); }
    bool pointerButton(PointerButtonEvent *e) override {
        if (e->state == PointerButtonState::Released && buttons.remove(e->nativeButton)) return true;
        if (!wake()) return false;
        if (e->state == PointerButtonState::Pressed) buttons.insert(e->nativeButton);
        return true;
    }
    bool pointerAxis(PointerAxisEvent *) override {
        if (!scrollTail.isActive() && !wake()) return false;
        scrollTail.start(180);
        return true;
    }
    bool touchDown(TouchDownEvent *e) override {
        if (!wake() && touches.isEmpty()) return false;
        touches.insert(e->id);
        return true;
    }
    bool touchMotion(TouchMotionEvent *e) override { return touches.contains(e->id) || wake(); }
    bool touchUp(TouchUpEvent *e) override { return touches.remove(e->id) || wake(); }
    bool touchCancel() override { return !std::exchange(touches, {}).isEmpty(); }
    bool swipeGestureBegin(PointerSwipeGestureBeginEvent *) override { return wake(); }
    bool pinchGestureBegin(PointerPinchGestureBeginEvent *) override { return wake(); }
    bool holdGestureBegin(PointerHoldGestureBeginEvent *) override { return wake(); }
};

class Factory final : public PluginFactory {
    Q_OBJECT
    Q_PLUGIN_METADATA(IID PluginFactory_iid FILE "spaces.json")
    Q_INTERFACES(KWin::PluginFactory)
public:
    std::unique_ptr<Plugin> create() const override { return std::make_unique<Saver>(); }
};
}
#include "saver.moc"
