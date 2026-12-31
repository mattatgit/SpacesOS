// SPDX-License-Identifier: GPL-2.0-or-later
// Protected wallpaper only. No surface, seat, desktop capture or input grab.
#include <QFile>
#include <QFileSystemWatcher>
#include <QGuiApplication>
#include <QProcess>
#include <QQmlExtensionPlugin>
#include <QQuickItem>
#include <QQuickWindow>
#include <QSGSimpleTextureNode>
#include <QStandardPaths>
#include <QTimer>
#include <QtEndian>
#include <chrono>
#include <fcntl.h>
#include <signal.h>
#include <sys/mman.h>
#include <sys/prctl.h>
#include <unistd.h>

class Landscape : public QQuickItem {
    Q_OBJECT
    Q_PROPERTY(bool live READ live NOTIFY liveChanged)

    const QString directory = QStandardPaths::writableLocation(QStandardPaths::ConfigLocation);
    QFileSystemWatcher watcher;
    QTimer timer, deadline;
    QProcess *worker = nullptr;
    QByteArray active;
    QImage frame;
    QSize size;
    qint64 origin = 0;
    int fd = -1;
    bool pending = false;
    bool failed = false;

    static qint64 now() {
        return std::chrono::duration_cast<std::chrono::milliseconds>(
            std::chrono::steady_clock::now().time_since_epoch()).count();
    }

    QByteArray permit() const {
        if (qGuiApp->screens().size() != 1 || !window() || !isVisible()) return {};
        const auto path = QFile::encodeName(directory + "/spaces-scene");
        int input = ::open(path.constData(), O_RDONLY | O_NOFOLLOW | O_NONBLOCK | O_CLOEXEC);
        if (input < 0) return {};
        char data[64];
        const auto length = ::read(input, data, sizeof(data));
        // Recheck on every request and completion. Failed replacement or
        // unlink can leave readable bytes, but cannot keep a closed lease.
        struct flock lock = {};
        lock.l_type = F_RDLCK;
        lock.l_whence = SEEK_SET;
        const bool leased = ::fcntl(input, F_OFD_GETLK, &lock) == 0
            && lock.l_type == F_WRLCK && lock.l_pid == -1;
        ::close(input);
        if (!leased || length <= 0 || length == sizeof(data)) return {};
        return QByteArray(data, length);
    }

    void stop() {
        timer.stop();
        deadline.stop();
        pending = false;
        if (worker) {
            auto *p = std::exchange(worker, nullptr);
            p->disconnect(this);
            // Never wait for the driver, including at unlock.
            if (p->state() == QProcess::NotRunning) p->deleteLater();
            else {
                connect(p, &QProcess::finished, p, &QObject::deleteLater);
                p->kill();
            }
        }
        if (fd >= 0) ::close(std::exchange(fd, -1));
        active.clear();
        if (live()) {
            frame = {};
            update();
            Q_EMIT liveChanged();
        }
    }

    void fail() {
        failed = true; // Remain on the still. No retry loop in a locked session.
        stop();
    }

    void refresh() {
        if (failed) return;
        const QByteArray grant = permit();
        if (active == grant) return;
        stop();
        if (grant.isEmpty() || width() < 1 || height() < 1) return;
        const auto fields = grant.split(' ');
        if (fields.size() != 3 || fields[0] != "range") return;
        bool valid = false;
        const quint32 seed = fields[1].toUInt(&valid);
        if (!valid) return;
        const auto stamp = fields[2].toLongLong(&valid);
        const auto t = now();
        if (!valid || stamp < 0 || stamp > t || (stamp && t - stamp > 86400000)) return;
        origin = stamp ? stamp : t - 4000;
        // A single bounded slot, never mapped from another client. Copy only a
        // complete frame, then allow another request on the next timer tick.
        size = QSize(1280, qRound(1280 * height() / width()));
        if (size.height() < 64 || size.height() > 1440) return;
        fd = memfd_create("landscape", MFD_CLOEXEC | MFD_ALLOW_SEALING);
        if (fd < 0 || ftruncate(fd, size.width() * size.height() * 4)
            || fcntl(fd, F_ADD_SEALS, F_SEAL_GROW | F_SEAL_SHRINK | F_SEAL_SEAL) < 0) {
            fail();
            return;
        }
        active = grant;
        worker = new QProcess(qApp);
        QProcessEnvironment env;
        for (const auto &key : {"HOME", "LANG", "XDG_CACHE_HOME", "XDG_DATA_DIRS"})
            if (qEnvironmentVariableIsSet(key)) env.insert(key, qEnvironmentVariable(key));
        env.insert("SPACES_LOCK_FRAME_SIZE", QString("1280x%1").arg(size.height()));
        worker->setProcessEnvironment(env);
        worker->setStandardErrorFile(QProcess::nullDevice());
        worker->setChildProcessModifier([slot = fd, parent = getpid()] {
            if (prctl(PR_SET_PDEATHSIG, SIGKILL) || getppid() != parent
                || dup2(slot, 198) < 0 || fcntl(198, F_SETFD, 0) < 0) _exit(1);
        });
        connect(worker, &QProcess::errorOccurred, this, &Landscape::fail);
        connect(worker, &QProcess::finished, this, &Landscape::fail);
        connect(worker, &QProcess::readyReadStandardOutput, this, [this] {
            if (!pending || worker->readAllStandardOutput() != "F") return fail();
            if (active != permit()) return refresh();
            QImage next(size, QImage::Format_RGBX8888);
            if (next.isNull() || pread(fd, next.bits(), next.sizeInBytes(), 0) != next.sizeInBytes())
                return fail();
            const bool first = !live();
            frame = std::move(next);
            pending = false;
            deadline.stop();
            update();
            if (first) Q_EMIT liveChanged();
        });
        worker->start("@worker@", {"--artwork", "ridgeline", "--study",
            QString::fromLatin1(fields[0]), "--seed", QString::number(seed)});
        timer.start();
    }

    void request() {
        if (active != permit()) return refresh();
        if (!worker || pending) return;
        const quint64 elapsed = qToLittleEndian<quint64>(now() - origin);
        pending = true;
        deadline.start(live() ? 1500 : 6000);
        if (worker->write(reinterpret_cast<const char *>(&elapsed), sizeof(elapsed)) != sizeof(elapsed))
            fail();
    }

public:
    Landscape() {
        setFlag(ItemHasContents);
        timer.setInterval(33);
        timer.setTimerType(Qt::PreciseTimer);
        deadline.setSingleShot(true);
        connect(&timer, &QTimer::timeout, this, &Landscape::request);
        connect(&deadline, &QTimer::timeout, this, &Landscape::fail);
        connect(&watcher, &QFileSystemWatcher::directoryChanged, this, &Landscape::refresh);
        connect(this, &QQuickItem::visibleChanged, this, &Landscape::refresh);
        connect(qGuiApp, &QGuiApplication::screenAdded, this, &Landscape::stop);
        connect(qGuiApp, &QGuiApplication::screenRemoved, this, &Landscape::stop);
    }
    void componentComplete() override {
        QQuickItem::componentComplete();
        if (watcher.addPath(directory)) QTimer::singleShot(0, this, &Landscape::refresh);
    }
    ~Landscape() override { stop(); }
    bool live() const { return !frame.isNull(); }
    QSGNode *updatePaintNode(QSGNode *node, UpdatePaintNodeData *) override {
        delete node;
        if (!live()) return nullptr;
        auto *texture = window()->createTextureFromImage(frame);
        if (!texture) return nullptr;
        auto *next = new QSGSimpleTextureNode;
        next->setOwnsTexture(true);
        next->setTexture(texture);
        next->setRect(boundingRect());
        next->setFiltering(QSGTexture::Linear);
        return next;
    }
Q_SIGNALS:
    void liveChanged();
};

class LandscapePlugin : public QQmlExtensionPlugin {
    Q_OBJECT
    Q_PLUGIN_METADATA(IID QQmlExtensionInterface_iid)
public:
    void registerTypes(const char *uri) override {
        qmlRegisterType<Landscape>(uri, 1, 0, "Landscape");
    }
};

#include "landscape.moc"
