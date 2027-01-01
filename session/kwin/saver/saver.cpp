// SPDX-License-Identifier: GPL-2.0-or-later
// One optional presentation on an already authenticated single-panel Home.
// KWin owns idle, focus and wake input. KScreenLocker remains independent.
#include "plugin.h"
#include "homebinding.h"
#include "lockedpanel.h"
#include "hotcorners.h"
#include "scene/imageitem.h"
#include "scene/workspacescene.h"
#include "framepump.h"
#include <QVariantAnimation>
#include <QFutureWatcher>
#include <QtConcurrentRun>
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
#include <KSharedConfig>
#include <KConfigGroup>
#include <QJsonArray>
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
    std::unique_ptr<LockedPanel> lockedPanel;
    HotCorners corners{binding, [this] {
        if (!playing && unlocked()) launch();
    }};
    QPointer<Window> previous;
    QPointer<Window> artwork;
    QList<std::pair<QPointer<Window>, qreal>> hidden;
    QProcess child;
    quint32 seed = 2971;
    qint64 origin = 0;

    QVariantAnimation entrance;
    bool moving = false;
    qreal opacity = 1;

    void dissolve(qreal amount) {
        opacity = amount;
        if (artwork && !artwork->isDeleted()) artwork->setOpacity(amount);
        const auto &order = workspace()->stackingOrder();
        for (auto &[w, original] : hidden) {
            if (!w || w->isDeleted()) continue;
            // Only fade shell layers above the player. Home stays intact below.
            if (amount == 1 || order.indexOf(w) > order.indexOf(artwork))
                w->setOpacity(original * (1 - amount));
        }
    }

    QString renderer;
    FramePump preparation;
    QImage prepared;
    qint64 preparedAt = 0;
    std::unique_ptr<ImageItem> bridge;
    QFutureWatcher<void> publishing;
    QTimer expiry, accelerate;
    int lockMs = 300000, startMs = 0;
    std::unique_ptr<IdleDetector> idle;

    bool animatedStudy() const { return study == "range" || study == "drift"; }
    quint32 defaultSeed() const { return study == "drift" ? 32 : 2971; }

    QByteArray sceneData() const {
        return study.toLatin1() + ' ' + QByteArray::number(origin ? seed : defaultSeed())
            + ' ' + QByteArray::number(origin);
    }

    // A separate protected renderer. Only the study, seed and clock are
    // shared with the unlocked player. No client buffers are sampled.
    void prepare() {
        if (!moving || !origin || !renderer.startsWith('/')) return;
        const auto rect = binding.output()->geometryF();
        preparation.start(renderer, study, seed, origin,
                          QSize(1280, qRound(1280 * rect.height() / rect.width())));
        // Keep a recent frame for unexpected sleep. Approach the normal
        // idle deadline at full cadence without changing either idle timer.
        preparation.cadence(100);
        accelerate.start(qMax(0, lockMs - startMs - 15000));
    }

    void retire() {
        bridge.reset();
        accelerate.stop();
        expiry.stop();
        preparation.stop();
        prepared = {};
        preparedAt = 0;
        clearOpening();
    }

    void clearOpening() {
        if (!expiry.isActive() && !publishing.isRunning())
            QFile::remove(configDir + "/spaces-opening");
    }

    void offerFrame() {
        if (lease < 0 || prepared.isNull() || publishing.isRunning()) return;
        // Publish only synthetic protected frames, in the private runtime
        // directory, after lock. A slow writer never blocks a KWin event.
        const auto path = configDir + "/spaces-opening";
        publishing.setFuture(QtConcurrent::run([path, tag = sceneData() + '\n', image = prepared, stamp = preparedAt] {
            QSaveFile slot(path);
            if (slot.open(QIODevice::WriteOnly) && slot.write(tag) == tag.size()
                && slot.write(reinterpret_cast<const char *>(&stamp), sizeof(stamp)) == sizeof(stamp)
                && slot.write(reinterpret_cast<const char *>(image.constBits()), image.sizeInBytes())
                    == image.sizeInBytes()) slot.commit();
        }));
    }

    void coverStartup() {
        if (!visible || !origin || !eligible() || !moving) return;
        preparation.cadence(33);
        expiry.start(1200);
        if (bridge || prepared.isNull() || FramePump::now() - preparedAt > 200) return;
        for (auto *w : workspace()->windows())
            if (w->isLockScreen() && !w->isDeleted()) return;
        const auto rect = binding.output()->geometryF();
        bridge = std::make_unique<ImageItem>(kwinApp()->scene()->overlayItem());
        bridge->setPosition({rect.x(), rect.y()});
        bridge->setSize(QSizeF(rect.width(), rect.height()));
        bridge->setImage(prepared.convertToFormat(QImage::Format_RGB32));
    }

    int lease = -1;

    void withdraw() {
        if (expiry.isActive()) retire();
        if (lease >= 0) ::close(std::exchange(lease, -1));
    }

    void resetScene() {
        retire();
        origin = 0;
        seed = defaultSeed();
        withdraw();
    }

    bool eligible() const {
        return configured && connected && animatedStudy()
            && Locker::self()->lockState() != Locker::Unlocked && !binding.refusal(true);
    }

    // File contents alone never grant permission. The lock belongs to this
    // open file description and disappears on close, even on a read-only FS.
    void publishScene() {
        if (!eligible()) {
            withdraw();
            if (!connected || binding.refusal(true)) retire();
        }
        QTimer::singleShot(0, this, [this] {
            const auto path = configDir + "/spaces-scene";
            if (!eligible() || QSettings(configDir + "/spaces-appearance.ini", QSettings::IniFormat)
                    .value("reducedMotion", false).toBool()) {
                withdraw();
                QFile::remove(path);
                return;
            }
            if (lease >= 0) return; // same scene, e.g. repeat lock notification
            const auto data = sceneData();
            QSaveFile scene(path);
            if (!scene.open(QIODevice::WriteOnly) || scene.write(data) != data.size()) return withdraw();
            struct flock lock = {};
            lock.l_type = F_WRLCK;
            lock.l_whence = SEEK_SET;
            if (::fcntl(scene.handle(), F_OFD_SETLK, &lock) < 0) return withdraw();
            lease = ::fcntl(scene.handle(), F_DUPFD_CLOEXEC, 3);
            if (lease < 0 || !scene.commit()) withdraw();
            else offerFrame();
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
        // Observe the native locker registration without resetting its timeout.
        if (!KIdleTime::instance()->idleTimeouts().values().contains(lockMs)) return "locker timer";
        return nullptr;
    }

    void hideShell(Window *w) {
        if (w->pid() != shell || w->isLockScreen() || w->isDeleted()) return;
        hidden.append({w, w->opacity()});
        if (opacity == 1) w->setOpacity(0);
    }

    void mapped(Window *w) {
        // Remove before painting even the first greeter frame, with no input grab.
        if (w->isLockScreen()) bridge.reset();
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
        if (animatedStudy()) origin = now() / 1000000;
        artwork = w;
        visible = true;
        opacity = moving ? 0 : 1;
        w->setOpacity(opacity);
        for (auto *win : workspace()->windows()) hideShell(win);
        workspace()->activateWindow(w, true);
        if (moving) entrance.start();
        prepare();
        Cursors::self()->hideCursor();
    }

    void finish() {
        if (!playing) return;
        if (Locker::self()->lockState() == Locker::Unlocked) resetScene();
        entrance.stop();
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
        entrance.stop();
        cancelling = true;
        child.kill(); // asynchronous, never wait on the greeter or input path
    }

    void launch() {
        if (auto reason = refusal()) {
            if (binding.guest) qWarning() << "Ridgeline refused" << reason;
            return;
        }
        if (playing || study == "off" || !QFileInfo(program).isExecutable()) return;
        corners.cancel();
        previous = workspace()->activeWindow();
        restingPointer = Cursors::self()->mouse()->pos();
        slide = {};
        playing = true;
        QStringList args = {"--fullscreen", "--artwork", "ridgeline", "--study", study, "--fps", "30"};
        QSettings appearance(configDir + "/spaces-appearance.ini", QSettings::IniFormat);
        const bool held = comparison == "hold" || appearance.value("reducedMotion", false).toBool();
        moving = !held && comparison.isEmpty() && animatedStudy();
        seed = defaultSeed();
        if (held)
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
        corners.sync();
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

    void timing(int start, int lock, int sleep, int testDelay = 0) {
        if (start < 1 || lock <= start || lock > 120 || sleep < 1 || sleep > 120) return;
        // KWin has its own private config. Only the deadline changes. Never
        // replace the locker, simulate activity or touch the grace policy.
        auto config = KSharedConfig::openConfig(QStringLiteral("kscreenlockerrc"));
        KConfigGroup daemon(config, QStringLiteral("Daemon"));
        if (daemon.readEntry("Timeout", 5) != lock || (idle && lockMs != lock * 60000)) {
            daemon.writeEntry("Timeout", lock);
            if (!config->sync()) return;
            ScreenLocker::KSldApp::self()->configure();
        }
        lockMs = lock * 60000;
        lockedPanel->setTiming(lockMs, sleep * 60000);
        const int delay = testDelay ? testDelay : start * 60000;
        if (startMs == delay) return;
        startMs = delay;
        idle = std::make_unique<IdleDetector>(std::chrono::milliseconds(delay),
            IdleDetector::OperatingMode::FollowsInhibitors, this);
        connect(idle.get(), &IdleDetector::idle, this, &Saver::launch);
        connect(idle.get(), &IdleDetector::resumed, this, &Saver::stop, Qt::QueuedConnection);
    }

    // Reply on the supervisor's private socket, after earlier updates on the
    // same ordered channel. A saved Timeout alone is not proof of activation.
    void reportTiming(const QByteArray &request) const {
        QByteArray reply = request + ':';
        if (unlocked() && idle && lockedPanel && startMs % 60000 == 0
            && KIdleTime::instance()->idleTimeouts().values().contains(lockMs)) {
            reply += QByteArray::number(startMs / 60000) + ' ' + QByteArray::number(lockMs / 60000)
                + ' ' + QByteArray::number(lockedPanel->sleepMs() / 60000);
        }
        // Never block input if the supervisor or the requesting window left.
        ::send(fd, reply.constData(), reply.size(), MSG_DONTWAIT | MSG_NOSIGNAL);
    }

    void configure(const QJsonObject &cfg) {
        if (!binding.bind(cfg, "Ridgeline", [this] {
            corners.cancel();
            if (lockedPanel) lockedPanel->invalidate();
            publishScene();
            lastInterrupt = now();
            stop();
        })) return;
        renderer = cfg["worker"].toString();
        program = cfg["player"].toString();
        const auto display = cfg["display"].toString();
        shell = cfg["shell"].toInt();
        if (display.isEmpty() || shell <= 0 || !program.startsWith('/')) return;
        QProcessEnvironment env;
        for (auto name : {"HOME", "LANG", "XDG_RUNTIME_DIR", "XDG_CACHE_HOME", "XDG_DATA_DIRS"})
            if (qEnvironmentVariableIsSet(name)) env.insert(name, qEnvironmentVariable(name));
        env.insert("WAYLAND_DISPLAY", display);
        env.insert("XDG_SESSION_TYPE", "wayland");
        int delay = 0;
        if (binding.guest) {
            // Only the private Wayland test parent can request a comparison.
            comparison = cfg["comparison"].toString();
            if (cfg.contains("delay")) delay = qBound(500, cfg["delay"].toInt(), 360000);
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
        entrance.setDuration(600);
        entrance.setStartValue(0.0);
        entrance.setEndValue(1.0);
        entrance.setEasingCurve(QEasingCurve::InOutSine);
        connect(&entrance, &QVariantAnimation::valueChanged, this, [this](const QVariant &value) {
            if (visible && !cancelling && unlocked()) dissolve(value.toReal());
        });
        accelerate.setSingleShot(true);
        connect(&accelerate, &QTimer::timeout, this, [this] { preparation.cadence(33); });
        expiry.setSingleShot(true);
        connect(&expiry, &QTimer::timeout, this, &Saver::retire);
        connect(&publishing, &QFutureWatcher<void>::finished, this, &Saver::clearOpening);
        preparation.allowed = [this] {
            return connected && !binding.refusal(true)
                && ((visible && !cancelling && unlocked()) || (expiry.isActive() && eligible()));
        };
        preparation.failed = [this] { retire(); };
        preparation.ready = [this](const QImage &next) {
            prepared = next;
            preparedAt = FramePump::now();
            if (bridge) bridge->setImage(next.convertToFormat(QImage::Format_RGB32));
            offerFrame();
        };
        connect(waylandServer(), &WaylandServer::lockStateChanged, this, [this] {
            interrupt();
            coverStartup();
        });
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
        for (auto device : input()->devices()) watchHold(device);
        connect(input(), &InputRedirection::deviceAdded, this, &Saver::watchHold);
        input()->installInputEventFilter(this);
        configured = true;
        lockedPanel = std::make_unique<LockedPanel>(binding, 60s);
        const auto times = cfg["minutes"].toArray();
        timing(times.at(0).toInt(2), times.at(1).toInt(5), times.at(2).toInt(1), delay);
        select(cfg["study"].toString());
        corners.setMask(cfg["corners"].toInt());
    }

    void select(const QString &value) {
        if (value != "range" && value != "pulse" && value != "drift" && value != "off") return;
        if (study != value) { corners.sync(); resetScene(); stop(); }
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
                corners.setMask(0);
                lockedPanel.reset();
                publishScene();
                stop();
                return;
            }
            const QByteArray value(packet, n);
            if (!configured) {
                configure(QJsonDocument::fromJson(value).object());
                if (!configured) gate->setEnabled(false);
            } else if (value.startsWith("timers?")) {
                reportTiming(value);
            } else if (value.startsWith("times:")) {
                const auto times = value.sliced(6).split(' ');
                if (times.size() == 3 && unlocked())
                    timing(times[0].toInt(), times[1].toInt(), times[2].toInt());
            } else if (value.startsWith("corners:")) {
                bool valid;
                const int mask = value.sliced(8).toInt(&valid);
                corners.setMask(valid ? mask : 0);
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
        corners.cancel();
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
        corners.motion(e, !playing && study != "off" && unlocked() && buttons.isEmpty());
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
        corners.cancel();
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
        corners.cancel();
        if (!unlocked()) return false;
        const bool continuation = slide.complete(e->device, e->timestamp);
        if (!wake() && !continuation && !scrollTail.isActive()) return false;
        scrollTail.start(180);
        return true;
    }
    bool touchDown(TouchDownEvent *e) override {
        corners.cancel();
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
