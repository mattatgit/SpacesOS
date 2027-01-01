// Only compiled by tests/kwin-wake. Use the private parent pointer and
// KWin's normal spies, filters, dispatch and focus. No keyboard input.
if (binding.guest && value == "corner-warp" && unlocked() && !playing) {
    input()->pointer()->warp({1, 1});
    return;
}
if (binding.guest && unlocked() && ((playing && value.startsWith("slide:"))
                                  || (!playing && value == "corner-motion"))) {
    QPointer<InputDevice> pointer;
    for (auto device : input()->devices()) {
        if (device->isPointer() && device->inherits("KWin::Wayland::WaylandInputDevice")) {
            pointer = device;
            break;
        }
    }
    if (!pointer) return;
    const auto start = std::chrono::duration_cast<std::chrono::microseconds>(
        std::chrono::steady_clock::now().time_since_epoch());
    if (value == "corner-motion") {
        const QPointF delta(-24, -24);
        pointer->pointerMotion(delta, delta, start, pointer);
        pointer->pointerFrame(pointer);
        return;
    }
    for (const auto &part : value.sliced(6).split(',')) {
        const auto pair = part.split('/');
        if (pair.size() != 2) return;
        const auto delay = std::chrono::milliseconds(pair[0].toInt());
        const auto action = pair[1];
        auto send = [this, pointer, action, t = start + delay] {
            if (!pointer || !unlocked()) return;
            if (action == "hold") pointer->holdGestureBegin(1, t, pointer);
            else if (action == "cancel") pointer->holdGestureCancelled(t, pointer);
            else if (action == "lift") pointer->holdGestureEnd(t, pointer);
            else if (action == "down" || action == "up") {
                if (action == "down") {
                    const QByteArray phase = playing ? "before" : "after";
                    ::send(fd, phase.data(), phase.size(), MSG_DONTWAIT | MSG_NOSIGNAL);
                    qWarning() << "PROBE press" << phase << "exit";
                }
                pointer->pointerButtonChanged(272, action == "down" ? PointerButtonState::Pressed
                                                                    : PointerButtonState::Released, t, pointer);
            } else {
                qWarning() << "PROBE motion" << (playing ? (cancelling ? "cancelling" : "playing") : "exited");
                const QPointF delta(action.toDouble(), 0);
                pointer->pointerMotion(delta, delta, t, pointer);
            }
            pointer->pointerFrame(pointer);
        };
        if (delay == 0ms) send();
        else QTimer::singleShot(delay, Qt::PreciseTimer, this, send);
    }
    return;
}
