// SPDX-License-Identifier: GPL-2.0-or-later
#pragma once

#include <QCoreApplication>
#include <QImage>
#include <QProcess>
#include <QTimer>
#include <QtEndian>
#include <chrono>
#include <fcntl.h>
#include <signal.h>
#include <sys/mman.h>
#include <sys/prctl.h>
#include <unistd.h>
#include <functional>
#include <utility>

// One outstanding request to a windowless, display-independent Moyo process.
// Neither the compositor nor the greeter waits for a renderer or a GPU fence.
class FramePump : public QObject {
    QTimer timer, deadline;
    QProcess *worker = nullptr;
    int fd = -1;
    bool pending = false;
    QSize size;
    qint64 origin = 0;

    void fail() {
        stop();
        failed();
    }

    void request() {
        if (!allowed() || !worker || pending) return;
        const quint64 elapsed = qToLittleEndian<quint64>(now() - origin);
        pending = true;
        deadline.start();
        if (worker->write(reinterpret_cast<const char *>(&elapsed), sizeof(elapsed)) != sizeof(elapsed))
            fail();
    }

public:
    std::function<bool()> allowed;
    std::function<void()> failed;
    std::function<void(const QImage &)> ready;

    FramePump() {
        timer.setTimerType(Qt::PreciseTimer);
        deadline.setSingleShot(true);
        connect(&timer, &QTimer::timeout, this, &FramePump::request);
        connect(&deadline, &QTimer::timeout, this, &FramePump::fail);
    }
    ~FramePump() override { stop(); }
    void cadence(int ms) { if (worker) timer.setInterval(ms); }
    static qint64 now() {
        return std::chrono::duration_cast<std::chrono::milliseconds>(
            std::chrono::steady_clock::now().time_since_epoch()).count();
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
    }

    void start(const QString &program, const QString &study, quint32 seed, qint64 stamp, QSize dimensions) {
        stop();
        size = dimensions;
        origin = stamp;
        deadline.setInterval(6000);
        if (size.width() != 1280 || size.height() < 64 || size.height() > 1440) return fail();
        fd = memfd_create("landscape", MFD_CLOEXEC | MFD_ALLOW_SEALING);
        if (fd < 0 || ftruncate(fd, size.width() * size.height() * 4)
            || fcntl(fd, F_ADD_SEALS, F_SEAL_GROW | F_SEAL_SHRINK | F_SEAL_SEAL) < 0) {
            fail();
            return;
        }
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
        connect(worker, &QProcess::errorOccurred, this, &FramePump::fail);
        connect(worker, &QProcess::finished, this, &FramePump::fail);
        connect(worker, &QProcess::readyReadStandardOutput, this, [this] {
            if (!pending || worker->readAllStandardOutput() != "F") return fail();
            if (!allowed()) return;
            QImage next(size, QImage::Format_RGBX8888);
            if (next.isNull() || pread(fd, next.bits(), next.sizeInBytes(), 0) != next.sizeInBytes())
                return fail();
            pending = false;
            deadline.stop();
            deadline.setInterval(1500);
            ready(next);
        });
        worker->start(program, {"--artwork", "ridgeline", "--study", study, "--seed", QString::number(seed)});
        timer.start(33);
        request();
    }
};
