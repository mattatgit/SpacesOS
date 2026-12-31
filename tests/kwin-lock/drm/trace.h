// SPDX-License-Identifier: GPL-2.0-or-later
// Disposable KWin build only. No surface content, pointers or input.
#pragma once
#include <atomic>
#include <cerrno>
#include <chrono>
#include <cstdio>
#include <mutex>
#include <unordered_map>
#include <unistd.h>

namespace KWin::DisplayTrace {
using Number = long long;
inline Number now()
{
    return std::chrono::duration_cast<std::chrono::nanoseconds>(
        std::chrono::steady_clock::now().time_since_epoch()).count();
}

inline std::atomic<Number> serial{0};
inline thread_local Number modeset = 0;
inline std::mutex idsMutex;
inline std::unordered_map<const void *, Number> ids;

inline Number frame(const void *key, bool assign = false)
{
    if (!key) return 0;
    std::lock_guard lock(idsMutex);
    if (assign) ids[key] = ++serial;
    const auto it = ids.find(key);
    return it != ids.end() ? it->second : 0;
}

inline void event(const char *name, Number a = 0, Number b = 0, Number c = 0, Number d = 0,
                  Number at = now())
{
    const int saved = errno;
    std::fprintf(stderr, "DTRACE %lld %d %s %lld %lld %lld %lld\n",
                 at, int(gettid()), name, a, b, c, d);
    errno = saved;
}
}
