// SPDX-License-Identifier: GPL-2.0-or-later
#include "plugin.h"
#include "main.h"
#include "compositor.h"
#include "core/output.h"
#include "core/renderdevice.h"
#include "core/rendertarget.h"
#include "core/inputdevice.h"
#include "core/session.h"
#include "opengl/eglcontext.h"
#include "opengl/glframebuffer.h"
#include "opengl/gltexture.h"
#include "scene/workspacescene.h"
#include "scene/item.h"
#include "scene/windowitem.h"
#include "scene/itemrenderer.h"
#include "screenshotlayer.h"
#include "window.h"
#include "workspace.h"
#include "wayland_server.h"
#include "virtualdesktops.h"
#include "input.h"
#include "input_event.h"
#include <QImage>
#include <QScopeGuard>

#include "core/backendoutput.h"
#include <QtConcurrent/QtConcurrentRun>
#include <QDateTime>
#include <QDir>
#include <QFile>
#include <QFutureWatcher>
#include <QJsonDocument>
#include <QJsonObject>
#include <QPointer>
#include <QSocketNotifier>
#include <QUuid>
#include <fcntl.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <unistd.h>
#include <vector>

namespace KWin {
enum ScreenShotFlags { ScreenShotIncludeCursor = 2, ScreenShotNativeResolution = 4 };
// Leave the physical display treatment out of a document capture, just
// like the cursor. Exclusions exist only on the offscreen view.
static auto excludeDisplayCorners(SceneView &view, LogicalOutput *screen)
{
    std::vector<std::unique_ptr<ItemTreeView>> exclusions;
    for (auto *item : kwinApp()->scene()->overlayItem()->childItems()) {
        if (item->objectName() != QStringLiteral("spaces-display-corner")) continue;
        auto part = std::make_unique<ItemTreeView>(&view, item, screen, nullptr, nullptr);
        part->setExclusive(true);
        exclusions.push_back(std::move(part));
    }
    return exclusions;
}

#include "renderer.inc"

// The supervisor passes the one approved output, desktop and destination
// once. There is deliberately no function on an IPC interface to take a frame.
class Descriptor {
public:
    explicit Descriptor(int fd = -1) : value(fd) {}
    ~Descriptor() { if (value >= 0) ::close(value); }
    Descriptor(const Descriptor &) = delete;
    Descriptor &operator=(const Descriptor &) = delete;
    int value;
};

struct Pending {
    Descriptor dir;
    Descriptor file;
    QByteArray name;
    bool written = false;
};

static int destination(const QByteArray &relative, bool create)
{
    Descriptor parent(::open(QFile::encodeName(QDir::homePath()), O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC | O_RDONLY));
    if (parent.value < 0) return -1;
    for (const auto &part : relative.split('/')) {
        if (part.isEmpty() || part.startsWith('.') || part.contains('\0')) return -1;
        if (create && ::mkdirat(parent.value, part, 0700) && errno != EEXIST) return -1;
        int child = ::openat(parent.value, part, O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC | O_RDONLY);
        if (child < 0) return -1;
        ::close(std::exchange(parent.value, child));
    }
    return std::exchange(parent.value, -1);
}

static std::shared_ptr<Pending> encode(const QByteArray &path, const QImage &image, const QByteArray &name)
{
    auto job = std::make_shared<Pending>();
    job->name = name;
    job->dir.value = destination(path, true);
    if (job->dir.value < 0) return job;
    // No directory entry exists until the final compositor-side check.
    job->file.value = ::openat(job->dir.value, ".", O_TMPFILE | O_CLOEXEC | O_RDWR, 0600);
    if (job->file.value < 0) return job;
    QFile stream;
    job->written = stream.open(job->file.value, QIODevice::WriteOnly)
        && image.save(&stream, "PNG") && stream.flush() && ::fsync(job->file.value) == 0;
    return job;
}

static bool publish(const QByteArray &path, const Pending &job)
{
    if (!job.written) return false;
    Descriptor now(destination(path, false));
    struct stat first, last;
    if (now.value < 0 || ::fstat(now.value, &last) || ::fstat(job.dir.value, &first)
        || first.st_dev != last.st_dev || first.st_ino != last.st_ino) return false;
    const auto source = QByteArray("/proc/self/fd/") + QByteArray::number(job.file.value);
    return ::linkat(AT_FDCWD, source, now.value, job.name, AT_SYMLINK_FOLLOW) == 0;
}

class Capture final : public Plugin, public InputEventFilter {
    Descriptor channel;
    QPointer<LogicalOutput> panel;
    QPointer<VirtualDesktop> home;
    QByteArray path;
    pid_t shell = 0;
    bool guest = false;
    bool armed = false;
    bool held = false;
    bool reconfiguring = false;
    quint64 epoch = 0;
    int pending = 0;
    QThreadPool encoder;

    void report(const QByteArray &data) {
        ::send(channel.value, data.constData(), data.size(), MSG_DONTWAIT | MSG_NOSIGNAL);
    }
    bool valid() const {
        const auto desks = VirtualDesktopManager::self();
        return armed && !reconfiguring && home && panel && kwinApp()->session()->isActive()
            && !waylandServer()->isScreenLocked() && workspace()->outputs().size() == 1
            && workspace()->outputs().constFirst() == panel && panel->scale() == 1.5
            && panel->backendOutput() && panel->backendOutput()->dpmsMode() == BackendOutput::DpmsMode::On
            && desks->desktops().size() == 1 && desks->currentDesktop() == home;
    }
    void configure() {
        char packet[8192];
        const auto count = ::recv(channel.value, packet, sizeof(packet), MSG_DONTWAIT);
        if (count <= 0 || count >= sizeof(packet)) return;
        const auto config = QJsonDocument::fromJson(QByteArray(packet, count)).object();
        const auto desks = VirtualDesktopManager::self();
        if (workspace()->outputs().size() != 1 || !desks->currentDesktop()) return;
        home = desks->currentDesktop();
        panel = workspace()->outputs().constFirst();
        shell = config.value("shell").toInt();
        guest = config.value("guest").toBool() && panel->name() == "WL-0";
        if (!panel->backendOutput() || shell <= 0 || home->id() != config.value("home").toString()
            || panel->name() != config.value("panel").toString() || (!guest && !panel->isInternal())) return;
        path = QFile::encodeName(config.value("path").toString());
        // A topology change revokes approval for the remainder of the login.
        // Lock and session changes cancel even an encode that finishes after unlock.
        auto revoke = [this] { armed = false; ++epoch; };
        auto interrupt = [this] { held = false; ++epoch; };
        connect(panel, &LogicalOutput::aboutToChange, this, [this] { ++epoch; reconfiguring = true; });
        connect(panel, &LogicalOutput::changed, this, [this] { reconfiguring = false; });
        connect(workspace(), &Workspace::outputsChanged, this, revoke);
        connect(panel, &LogicalOutput::scaleChanged, this, revoke);
        connect(panel, &LogicalOutput::geometryChanged, this, revoke);
        connect(desks, &VirtualDesktopManager::countChanged, this, revoke);
        connect(desks, &VirtualDesktopManager::currentChanged, this, revoke);
        connect(desks, &VirtualDesktopManager::currentChanging, this, revoke);
        connect(waylandServer(), &WaylandServer::lockStateChanged, this, interrupt);
        connect(kwinApp()->session(), &Session::activeChanged, this, interrupt);
        connect(panel->backendOutput(), &BackendOutput::dpmsModeChanged, this, interrupt);
        armed = true;
        input()->installInputEventFilter(this);
        report("ready");
    }
    void take() {
        if (!valid()) return;
        if (pending >= 3 || path.isEmpty()) { report("error"); return; }
        const quint64 request = epoch;
        const auto name = "Screenshot " + QDateTime::currentDateTime().toString("yyyy-MM-dd HH.mm.ss.zzz").toLatin1()
            + " " + QUuid::createUuid().toByteArray(QUuid::Id128).left(10) + ".png";
        // Synchronous scene readback binds the single image to this input
        // event. Only PNG encoding and writes to an unnamed inode are queued.
        const auto frame = renderOutput(panel, ScreenShotNativeResolution, shell);
        if (!valid() || request != epoch) return;
        if (!frame || frame->isNull() || frame->size() != panel->modeSize()) {
            report("error");
            return;
        }
        using Watcher = QFutureWatcher<std::shared_ptr<Pending>>;
        auto watcher = new Watcher(this);
        ++pending;
        connect(watcher, &Watcher::finished, this, [this, watcher, request] {
            --pending;
            watcher->deleteLater();
            if (request != epoch || !valid()) return;
            const auto job = watcher->result();
            report(publish(path, *job) ? job->name : QByteArray("error"));
        });
        watcher->setFuture(QtConcurrent::run(&encoder, encode, path, *frame, name));
    }
public:
    Capture() : InputEventFilter(InputFilterOrder::ScreenEdge) {
        bool ok = false;
        const int fd = qEnvironmentVariableIntValue("SPACES_F11_FD", &ok);
        qunsetenv("SPACES_F11_FD");
        if (!ok || fd < 3 || ::fcntl(fd, F_SETFD, FD_CLOEXEC) < 0) return;
        channel.value = fd;
        encoder.setMaxThreadCount(1);
        auto gate = new QSocketNotifier(fd, QSocketNotifier::Read, this);
        connect(gate, &QSocketNotifier::activated, this, [this, gate] {
            gate->setEnabled(false);
            configure();
        });
    }
    ~Capture() override { encoder.waitForDone(); }
    bool keyboardKey(KeyboardKeyEvent *event) override {
        if (event->key != Qt::Key_F11 || !event->device || !event->device->isKeyboard()
            || !event->device->inherits(guest ? "KWin::Wayland::WaylandInputDevice" : "KWin::LibInput::Device"))
            return false;
        if (event->state == KeyboardKeyState::Released) return std::exchange(held, false);
        if (held) return true;
        if (event->state != KeyboardKeyState::Pressed || event->modifiersRelevantForGlobalShortcuts != Qt::NoModifier)
            return false;
        held = true;
        take();
        return true;
    }
};
class Factory final : public PluginFactory {
    Q_OBJECT
    Q_PLUGIN_METADATA(IID PluginFactory_iid FILE "spaces.json")
    Q_INTERFACES(KWin::PluginFactory)
public:
    std::unique_ptr<Plugin> create() const override { return std::make_unique<Capture>(); }
};
}
#include "capture.moc"
