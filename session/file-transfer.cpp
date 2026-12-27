// The receiving Wayland client can request MIME data after the gesture began.
// Keep only a single local file eligible and check it again at delivery.
#include "media.h"
#include <QDir>
#include <QIcon>
#include <QDrag>
#include <QFileInfo>
#include <QMimeData>
#include <QPointer>
#include <QQmlExtensionPlugin>
#include <QQuickItem>
#include <QUrl>
#include <sys/stat.h>
#include <unistd.h>

class FileOffer : public QMimeData {
public:
    QPointer<QObject> catalogue;
    QString token, path, identity;
    bool valid() const {
        if (!catalogue || catalogue->property("offerToken").toString() != token || token.isEmpty())
            return false;
        const QByteArray file = QFile::encodeName(path);
        struct stat st;
        return path.startsWith(QDir::homePath() + "/") && QFileInfo(path).canonicalFilePath() == path
            && !lstat(file.constData(), &st) && S_ISREG(st.st_mode) && !access(file.constData(), R_OK)
            && QString::number(st.st_dev) + ":" + QString::number(st.st_ino) == identity;
    }
    QStringList formats() const override { return {"text/uri-list"}; }
    QVariant retrieveData(const QString &type, QMetaType preferred) const override {
        if (type != "text/uri-list" || !valid()) return {};
        const auto url = QUrl::fromLocalFile(path);
        if (preferred.id() == QMetaType::QVariantList) return QVariantList{url};
        return url.toEncoded() + "\r\n";
    }
};

class FileTransfer : public QObject {
    Q_OBJECT
    QPointer<QDrag> current;
public:
    Q_INVOKABLE void cancel() { if (current) QDrag::cancel(); }
    Q_INVOKABLE bool start(QQuickItem *source, QObject *catalogue, QString token,
                           QUrl url, QString identity) {
        if (current || !source || !url.isLocalFile()) return false;
        auto *offer = new FileOffer;
        offer->catalogue = catalogue;
        offer->token = token;
        offer->path = url.toLocalFile();
        offer->identity = identity;
        if (!offer->valid()) { delete offer; return false; }
        auto *drag = new QDrag(source);
        current = drag;
        drag->setMimeData(offer);
        // A generic page avoids showing the private thumbnail over a destination.
        drag->setPixmap(QIcon::fromTheme("text-x-generic").pixmap(40));
        drag->setHotSpot(QPoint(9, 9));
        const auto result = drag->exec(Qt::CopyAction);
        current = nullptr;
        return result == Qt::CopyAction;
    }
};

class TransferPlugin : public QQmlExtensionPlugin {
    Q_OBJECT
    Q_PLUGIN_METADATA(IID QQmlExtensionInterface_iid)
public:
    void registerTypes(const char *uri) override {
        qmlRegisterType<VideoHandle>(uri, 1, 0, "VideoHandle");
        qmlRegisterType<PosterStore>(uri, 1, 0, "PosterStore");
        qmlRegisterType<FileTransfer>(uri, 1, 0, "FileTransfer");
    }
};
#include "transfer.moc"
