// SPDX-License-Identifier: GPL-2.0-or-later
// Disposable two-head VM only. The worker never needs the scene thread to
// complete an ioctl. The scene thread never takes the queue mutex here.
#pragma once
#include "displaytrace.h"
#include <thread>

namespace KWin::DisplayTrace {
inline std::mutex submission;
inline Number cutoff = 0; // protected by submission
inline std::atomic<Number> release{0};
inline thread_local bool cancelled = false;

// A deterministic scheduling probe, outside the submission critical section.
// The watchdog reports a failed experiment rather than hanging the guest.
inline void park(bool selected, Number frameId)
{
    const char *name = selected ? "/home/locktest/force-selected" : "/home/locktest/force-queued";
    if (!frameId || access(name, F_OK) != 0 || unlink(name) != 0) return;
    const auto initial = release.load();
    event("park", frameId, selected);
    const auto deadline = now() + 1500000000LL;
    while (release.load() == initial && now() < deadline)
        std::this_thread::sleep_for(std::chrono::microseconds(100));
    event(release.load() == initial ? "expired" : "resume", frameId, selected);
}
}
