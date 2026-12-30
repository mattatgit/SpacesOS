#pragma once

#include <QCache>
#include <QDir>
#include <QFile>
#include <QProcess>
#include <QQueue>
#include <QTimer>
#include <QUrl>
#include <QVariantMap>
#include <fcntl.h>
#include <linux/openat2.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <unistd.h>

// Keep the validated inode open across asynchronous demuxing. Neither a
// replaced parent nor a playlist renamed to .mp4 is a playable source.
class VideoHandle : public QObject {
    Q_OBJECT
    QFile file;
public:
    static bool acquire(QFile &file, const QVariantMap &row) {
        const auto relative = row.value("id").toString();
        if (row.value("space") != "home" || !row.value("video").toBool()
            || !relative.endsWith(".mp4", Qt::CaseInsensitive) || relative.contains(QChar::Null))
            return false;
        for (const auto &part : relative.split('/'))
            if (part.isEmpty() || part.startsWith('.')) return false;
        const int home = ::open(QFile::encodeName(QDir::homePath()), O_PATH | O_DIRECTORY | O_CLOEXEC);
        if (home < 0) return false;
        struct open_how how = {};
        how.flags = O_RDONLY | O_CLOEXEC | O_NONBLOCK;
        how.resolve = RESOLVE_BENEATH | RESOLVE_NO_SYMLINKS;
        const int fd = syscall(SYS_openat2, home, QFile::encodeName(relative).constData(), &how, sizeof(how));
        ::close(home);
        if (fd < 0) return false;
        struct stat st;
        if (::fstat(fd, &st) != 0 || !S_ISREG(st.st_mode) ||
            !file.open(fd, QIODevice::ReadOnly, QFileDevice::AutoCloseHandle)) {
            ::close(fd);
            return false;
        }
        const auto identity = QString::number(st.st_dev) + ":" + QString::number(st.st_ino);
        const auto version = QString("%1:%2:%3:%4:%5:%6").arg(row.value("key").toString())
            .arg(st.st_size).arg(st.st_mtim.tv_sec).arg(st.st_mtim.tv_nsec/1000)
            .arg(st.st_ctim.tv_sec).arg(st.st_ctim.tv_nsec/1000);
        const auto header = file.peek(12);
        return identity == row.value("identity").toString() && version == row.value("poster").toString()
            && header.size() == 12 && header.mid(4,4) == "ftyp" && header[0] == 0;
    }
    Q_INVOKABLE QUrl pin(const QVariantMap &row) {
        file.close();
        if (!acquire(file, row)) { file.close(); return {}; }
        return QUrl::fromLocalFile(QString("/proc/self/fd/%1").arg(file.handle()));
    }
};

// A single decoder shared by both Files presentations. Cache only small
// JPEGs in this shell's memory. No filename or thumbnail is saved on disk.
class PosterStore : public QObject {
    Q_OBJECT
    QCache<QString, QString> cache{64};
    QQueue<QVariantMap> queue;
    QProcess worker;
    QFile source;
    QTimer limit;
    QString current;
    void finish(bool success) {
        limit.stop();
        const auto jpeg = worker.readAllStandardOutput();
        const auto key = std::exchange(current, {});
        source.close();
        if (!key.isEmpty()) {
            const QString url = success && jpeg.startsWith("\xff\xd8") && jpeg.size() < 256*1024
                ? "data:image/jpeg;base64," + QString::fromLatin1(jpeg.toBase64()) : QString();
            cache.insert(key, new QString(url));
            emit ready(key, url);
        }
        QTimer::singleShot(0, this, &PosterStore::next);
    }
    void next() {
        if (queue.isEmpty() || !current.isEmpty() || worker.state() != QProcess::NotRunning) return;
        const auto row = queue.dequeue();
        current = row.value("poster").toString();
        if (!VideoHandle::acquire(source, row)) { finish(false); return; }
        const int fd = source.handle();
        worker.setChildProcessModifier([fd] { if (dup2(fd, 0) < 0) _exit(1); });
        // Force the local MOV demuxer, disable external references and stop
        // after the first non-black sample. FFmpeg autorotates before scaling.
        worker.start("@ffmpeg@", {"-nostdin","-v","error","-threads","1","-filter_threads","1",
            "-protocol_whitelist","file","-f","mov","-enable_drefs","0","-t","10",
            "-i","/proc/self/fd/0","-an","-sn","-map","0:v:0","-vf",
            "fps=4:round=up,scale=432:432:force_original_aspect_ratio=decrease:force_divisible_by=2:reset_sar=1,"
            "blackframe=amount=0:threshold=24,metadata=mode=select:key=lavfi.blackframe.pblack:value=96:function=less",
            "-frames:v","1","-threads","1","-c:v","mjpeg","-q:v","3","-f","image2pipe","pipe:1"});
        limit.start(5000);
    }
public:
    PosterStore() {
        limit.setSingleShot(true);
        worker.setStandardErrorFile(QProcess::nullDevice());
        connect(&limit, &QTimer::timeout, &worker, &QProcess::kill);
        connect(&worker, &QProcess::finished, this, [this](int code, QProcess::ExitStatus status) {
            finish(status == QProcess::NormalExit && code == 0);
        });
        connect(&worker, &QProcess::errorOccurred, this, [this](QProcess::ProcessError error) {
            if (error == QProcess::FailedToStart) finish(false);
        });
    }
    ~PosterStore() override { worker.disconnect(this); clear(); }
    Q_INVOKABLE QString request(const QVariantMap &row) {
        const auto key = row.value("poster").toString();
        if (key.isEmpty() || key == current) return {};
        if (auto value = cache.object(key)) return *value;
        for (const auto &job : queue) if (job.value("poster") == key) return {};
        if (queue.size() == 64) queue.dequeue();
        queue.enqueue(row);
        next();
        return {};
    }
    Q_INVOKABLE void clear() {
        cache.clear(); queue.clear(); current.clear();
        if (worker.state() != QProcess::NotRunning) worker.kill();
    }
signals:
    void ready(QString key, QString url);
};
