// SPDX-License-Identifier: GPL-2.0-or-later
// One optional presentation on an already authenticated single-panel Home.
// KWin owns idle, focus and wake input. KScreenLocker remains independent.
#include "plugin.h"
#include "homebinding.h"
#include "main.h"
#include "workspace.h"
#include "window.h"
#include "virtualdesktops.h"
#include "core/session.h"
#include "core/inputdevice.h"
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
#include <QLineF>
#include <QPointer>
#include <QProcess>
#include <QSet>
#include <QRandomGenerator>
#include <QSaveFile>
#include <QSettings>
#include <QStandardPaths>
#include <QSocketNotifier>
#include <QTimer>
#include <fcntl.h>
#include <signal.h>
#include <sys/prctl.h>
#include <sys/socket.h>
#include <unistd.h>
#include <utility>

namespace KWin {
using namespace std::chrono_literals;
using Locker = ScreenLocker::KSldApp;

class Saver final : public Plugin, public InputEventFilter {
    int fd = -1;
    bool configured = false;
    bool connected = true;
    qint64 lastInterrupt = 0;
    bool playing = false;
    bool visible = false;
    bool cancelling = false;
    QString program;
    QString study = QStringLiteral("off");
    // Private per-session config. No client, window or frame crosses the lock.
    const QString configDir = QStandardPaths::writableLocation(QStandardPaths::ConfigLocation);
    pid_t shell = 0;
    HomeBinding binding;
    QPointer<Window> previous;
    QPointer<Window> artwork;
    QList<std::pair<QPointer<Window>, qreal>> hidden;
    QProcess child;
    quint32 seed = 2971;
    qint64 origin = 0;

    int lease = -1;

    void withdraw() {
        if (lease >= 0) ::close(std::exchange(lease, -1));
    }

    void resetScene() {
        origin = 0;
        seed = 2971;
        withdraw();
    }

    bool eligible() const {
        return configured && connected && study == "range"
            && Locker::self()->lockState() != Locker::Unlocked && !binding.refusal(true);
    }

    // File contents alone never grant permission. The lock belongs to this
    // open file description and disappears on close, even on a read-only FS.
    void publishScene() {
        if (!eligible()) withdraw();
        QTimer::singleShot(0, this, [this] {
            const auto path = configDir + "/spaces-scene";
            if (!eligible() || QSettings(configDir + "/spaces-appearance.ini", QSettings::IniFormat)
                    .value("reducedMotion", false).toBool()) {
                withdraw();
                QFile::remove(path);
                return;
            }
            if (lease >= 0) return; // same scene, e.g. repeat lock notification
            const auto data = study.toLatin1() + ' ' + QByteArray::number(origin ? seed : 2971)
                + ' ' + QByteArray::number(origin);
            QSaveFile scene(path);
            if (!scene.open(QIODevice::WriteOnly) || scene.write(data) != data.size()) return;
            struct flock lock = {};
            lock.l_type = F_WRLCK;
            lock.l_whence = SEEK_SET;
            if (::fcntl(scene.handle(), F_OFD_SETLK, &lock) < 0) return;
            lease = ::fcntl(scene.handle(), F_DUPFD_CLOEXEC, 3);
            if (lease < 0 || !scene.commit()) withdraw();
        });
    }
    QTimer startup;
    QTimer health;
    QTimer scrollTail;
    using Time = std::chrono::microseconds;
    // Only a gesture that dismissed the artwork can own a later press.
    // Keep it independent of the lifetime of the fullscreen child.
    struct Slide {
        QPointer<InputDevice> device;
        QPointF last;
        Time start{}, latest{};
        qreal travel = 0;
        bool holding = false;

        bool matches(InputDevice *source, Time time, Time gap) const {
            return device && device == source && time >= latest
                && time - latest <= gap && time - start <= 500ms;
        }
        void move(PointerMotionEvent *e) {
            // A stream can last longer than a click. End it on a pause or
            // purposeful travel, even if it doubles back to the start.
            if (!matches(e->device, e->timestamp, 110ms)
                || (travel += QLineF(last, e->position).length()) > 32) {
                *this = {};
                return;
            }
            last = e->position;
            latest = e->timestamp;
        }
        bool complete(InputDevice *source, Time time) {
            const bool same = matches(source, time, 220ms);
            *this = {};
            return same;
        }
    } slide;
    Time pendingHold{-1};
    QPointF restingPointer;
    QSet<quint32> keys, buttons;
    QSet<qint32> touches;
    QString comparison;

    static qint64 now() {
        return std::chrono::duration_cast<std::chrono::nanoseconds>(
            std::chrono::steady_clock::now().time_since_epoch()).count();
    }

    const char *refusal() const {
        if (!connected) return "channel closed";
        if (auto reason = binding.refusal()) return reason;
        if (Locker::self()->lockState() != Locker::Unlocked) return "locker";
        if (!input()->idleInhibitors().isEmpty()) return "inhibited";
        // Never register or reset the independent five-minute locker timeout.
        if (!KIdleTime::instance()->idleTimeouts().values().contains(300000)) return "locker timer";
        return nullptr;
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
        if (cancelling || refusal() || !w->isFullScreen() || w->frameGeometry() != binding.output()->geometry()) {
            w->setOpacity(0);
            stop();
            return;
        }
        startup.stop();
        if (study == "range") origin = now() / 1000000;
        artwork = w;
        visible = true;
        for (auto *win : workspace()->windows()) hideShell(win);
        workspace()->activateWindow(w, true);
        Cursors::self()->hideCursor();
    }

    void finish() {
        if (!playing) return;
        if (Locker::self()->lockState() == Locker::Unlocked) resetScene();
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
            if (!playing && restore && !restore->isDeleted() && !refusal() && restore->isShown()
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
        if (auto reason = refusal()) {
            if (binding.guest) qWarning() << "Ridgeline refused" << reason;
            return;
        }
        if (playing || study == "off" || !QFileInfo(program).isExecutable()) return;
        previous = workspace()->activeWindow();
        restingPointer = Cursors::self()->mouse()->pos();
        slide = {};
        playing = true;
        QStringList args = {"--fullscreen", "--artwork", "ridgeline", "--study", study, "--fps", "30"};
        QSettings appearance(configDir + "/spaces-appearance.ini", QSettings::IniFormat);
        if (comparison == "hold" || appearance.value("reducedMotion", false).toBool())
            args << "--hold" << "4";
        else if (study == "range") {
            seed = QRandomGenerator::global()->generate();
            args << "--seed" << QString::number(seed);
        }
        if (comparison == "benchmark") args << "--benchmark" << "94";
        startup.start(6000);
        health.start(120);
        child.start(program, args, QIODevice::ReadOnly);
    }

    void interrupt() {
        publishScene();
        lastInterrupt = now();
        slide = {};
        pendingHold = Time(-1);
        keys.clear();
        buttons.clear();
        touches.clear();
        scrollTail.stop();
        stop();
    }

    void configure(const QJsonObject &cfg) {
        if (!binding.bind(cfg, "Ridgeline", [this] {
            publishScene();
            lastInterrupt = now();
            stop();
        })) return;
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
        if (binding.guest) {
            // Only the private Wayland test parent can request a comparison.
            comparison = cfg["comparison"].toString();
            delay = qBound(500, cfg["delay"].toInt(delay), 360000);
        }
        child.setProcessEnvironment(env);
        child.setStandardOutputFile(QProcess::nullDevice());
        if (binding.guest) child.setProcessChannelMode(QProcess::ForwardedErrorChannel);
        else child.setStandardErrorFile(QProcess::nullDevice());
        child.setUnixProcessParameters(QProcess::UnixProcessFlag::CloseFileDescriptors);
        const auto parent = ::getpid();
        child.setChildProcessModifier([parent] {
            if (::prctl(PR_SET_PDEATHSIG, SIGKILL) || ::getppid() != parent) ::_exit(1);
        });
        // The player normally exits while locked. Its finish callback cannot
        // clear the handover for the next independent manual lock.
        connect(Locker::self(), &Locker::unlocked, this, &Saver::resetScene);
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
            if (refusal() || (visible && (!artwork || !artwork->isActive() || !artwork->isFullScreen()))) stop();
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
        for (auto device : input()->devices()) watchHold(device);
        connect(input(), &InputRedirection::deviceAdded, this, &Saver::watchHold);
        input()->installInputEventFilter(this);
        configured = true;
        select(cfg["study"].toString());
    }

    void select(const QString &value) {
        if (value != "range" && value != "pulse" && value != "drift" && value != "off") return;
        if (study != value) { resetScene(); stop(); }
        study = value;
        publishScene();
        QSettings(configDir + "/spaces-study.ini", QSettings::IniFormat).setValue("study", study);
    }

    bool unlocked() const {
        return Locker::self()->lockState() == Locker::Unlocked && !waylandServer()->isScreenLocked()
            && kwinApp()->session()->isActive();
    }

    bool wake() {
        if (!playing || !unlocked()) return false;
        stop();
        return true;
    }

    void watchHold(InputDevice *device) {
        // KWin 6.8 omits the device from the filtered hold event. Its own
        // input handler runs first on this signal. Pair only the hold that
        // the filter consumed with its source, never an unrelated mouse.
        connect(device, &InputDevice::holdGestureBegin, this,
                [this](int fingers, Time time, InputDevice *source) {
            if (fingers == 1 && pendingHold == time) {
                slide = {source, restingPointer, time, time, 0, true};
                pendingHold = Time(-1);
            }
        });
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
                connected = false;
                publishScene();
                stop();
                return;
            }
            const QByteArray value(packet, n);
            if (!configured) {
                configure(QJsonDocument::fromJson(value).object());
                if (!configured) gate->setEnabled(false);
            } else if (value.startsWith("preview:")) {
                // CLOCK_MONOTONIC at the original click, before either socket
                // queue. A delayed packet must not become a post-unlock launch.
                const qint64 sent = value.sliced(8).toLongLong();
                if (sent > lastInterrupt && sent <= now()) launch();
                else if (binding.guest) qWarning() << "Ridgeline discarded stale preview";
            } else {
                select(QString::fromUtf8(value));
            }
        });
    }
    ~Saver() override {
        withdraw();
        stop();
        if (fd >= 0) ::close(fd);
    }

    bool keyboardKey(KeyboardKeyEvent *e) override {
        if (!unlocked()) return false;
        slide = {};
        if (e->state == KeyboardKeyState::Released && keys.remove(e->nativeScanCode)) return true;
        if (keys.contains(e->nativeScanCode)) return true;
        if (keys.isEmpty() && !wake()) return false;
        if (e->state == KeyboardKeyState::Pressed) {
            keys.insert(e->nativeScanCode);
            input()->keyboard()->addFilteredKey(e->nativeScanCode);
        }
        return true;
    }
    bool pointerMotion(PointerMotionEvent *e) override {
        if (e->warp || !unlocked()) return false;
        if (!buttons.isEmpty()) return true;
        if (playing && !cancelling) {
            // The nested Wayland backend provides absolute positions with
            // zero delta. Libinput may coalesce a whole initial slide.
            const auto origin = e->delta.isNull() ? restingPointer : e->position - e->delta;
            slide = {e->device, origin, e->timestamp, e->timestamp};
        }
        if (slide.device) slide.move(e);
        return wake();
    }
    bool pointerButton(PointerButtonEvent *e) override {
        if (!unlocked()) return false;
        if (e->state == PointerButtonState::Released && buttons.remove(e->nativeButton)) return true;
        const bool continuation = slide.complete(e->device, e->timestamp);
        if (!wake() && !continuation && buttons.isEmpty()) return false;
        if (e->state == PointerButtonState::Pressed) {
            if (binding.guest) qWarning() << "Ridgeline wake press"
                << (continuation ? (playing ? "before exit" : "after exit") : "stationary");
            buttons.insert(e->nativeButton);
        }
        return true;
    }
    bool pointerAxis(PointerAxisEvent *e) override {
        if (!unlocked()) return false;
        const bool continuation = slide.complete(e->device, e->timestamp);
        if (!wake() && !continuation && !scrollTail.isActive()) return false;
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
    bool holdGestureBegin(PointerHoldGestureBeginEvent *e) override {
        slide = {};
        if (!wake()) return false;
        if (e->fingerCount == 1) pendingHold = e->time;
        return true;
    }
    bool holdGestureCancelled(PointerHoldGestureCancelEvent *e) override {
        // A hold cancelled into travel or a physical press is still one
        // contact. A normal hold end means the finger was lifted.
        if (!slide.holding || !unlocked()) return false;
        slide.holding = false;
        // Cancellation refreshes the gap, never the 500 ms wake deadline.
        slide.latest = e->time;
        return true;
    }
    bool holdGestureEnd(PointerHoldGestureEndEvent *) override {
        if (!slide.holding || !unlocked()) return false;
        slide = {};
        return true;
    }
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
