// SPDX-License-Identifier: GPL-2.0-or-later
// Protected wallpaper only. No surface, seat, desktop capture or input grab.
#include <QFile>
#include <QFileSystemWatcher>
#include <QGuiApplication>
#include "framepump.h"
#include <QQmlExtensionPlugin>
#include <QQuickItem>
#include <QQuickWindow>
#include <QSGSimpleTextureNode>
#include <QStandardPaths>

class Landscape : public QQuickItem {
    Q_OBJECT
    Q_PROPERTY(bool carried READ carried NOTIFY liveChanged)
    Q_PROPERTY(bool live READ live NOTIFY liveChanged)

    const QString directory = QStandardPaths::writableLocation(QStandardPaths::ConfigLocation);
    QFileSystemWatcher watcher;
    FramePump pump;
    QTimer opening;
    QByteArray active;
    QImage frame;
    QSize size;
    bool failed = false;
    bool continuing = false;
    qint64 origin = 0;

    void present(const QImage &next) {
        const bool first = !live();
        frame = next;
        update();
        if (first) Q_EMIT liveChanged();
    }

    // Only the short-lived protected renderer writes this file. Each
    // atomic replacement is tagged with the currently leased scene.
    void initialFrame() {
        if (!continuing || active != permit()) return;
        const auto path = QFile::encodeName(directory + "/spaces-opening");
        int input = ::open(path.constData(), O_RDONLY | O_NOFOLLOW | O_NONBLOCK | O_CLOEXEC);
        if (input < 0) return;
        const QByteArray tag = active + '\n';
        char header[80];
        qint64 stamp = 0;
        QImage next(size, QImage::Format_RGBX8888);
        const bool complete = !next.isNull()
            && ::read(input, header, tag.size()) == tag.size()
            && QByteArrayView(header, tag.size()) == tag
            && ::read(input, &stamp, sizeof(stamp)) == sizeof(stamp)
            && stamp >= FramePump::now() - 200 && stamp <= FramePump::now()
            && ::read(input, next.bits(), next.sizeInBytes()) == next.sizeInBytes();
        ::close(input);
        if (complete && active == permit()) present(next);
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
        opening.stop();
        pump.stop();
        continuing = false;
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
        if (fields.size() != 3 || (fields[0] != "range" && fields[0] != "drift")) return;
        bool valid = false;
        const quint32 seed = fields[1].toUInt(&valid);
        if (!valid) return;
        const auto stamp = fields[2].toLongLong(&valid);
        const auto t = FramePump::now();
        if (!valid || stamp < 0 || stamp > t || (stamp && t - stamp > 86400000)) return;
        origin = stamp ? stamp : t - 4000;
        size = QSize(1280, qRound(1280 * height() / width()));
        if (size.height() < 64 || size.height() > 1440) return;
        active = grant;
        continuing = stamp != 0;
        if (continuing) {
            initialFrame();
            opening.start(33);
        }
        // Defer process startup until after the initial item is ready to paint.
        QTimer::singleShot(0, this, [this, grant, seed, fields] {
            if (active == grant && grant == permit())
                pump.start("@worker@", QString::fromLatin1(fields[0]), seed, origin, size);
        });
    }

public:
    Landscape() {
        setFlag(ItemHasContents);
        pump.allowed = [this] {
            if (active == permit()) return true;
            refresh();
            return false;
        };
        pump.failed = [this] { fail(); };
        pump.ready = [this](const QImage &next) {
            opening.stop();
            present(next);
        };
        connect(&opening, &QTimer::timeout, this, &Landscape::initialFrame);
        connect(this, &QQuickItem::windowChanged, this, &Landscape::refresh);
        connect(this, &QQuickItem::widthChanged, this, &Landscape::refresh);
        connect(this, &QQuickItem::heightChanged, this, &Landscape::refresh);
        connect(&watcher, &QFileSystemWatcher::directoryChanged, this, &Landscape::refresh);
        connect(this, &QQuickItem::visibleChanged, this, &Landscape::refresh);
        connect(qGuiApp, &QGuiApplication::screenAdded, this, &Landscape::stop);
        connect(qGuiApp, &QGuiApplication::screenRemoved, this, &Landscape::stop);
    }
    void componentComplete() override {
        QQuickItem::componentComplete();
        if (watcher.addPath(directory)) refresh();
    }
    ~Landscape() override { stop(); }
    bool carried() const { return continuing; }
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
