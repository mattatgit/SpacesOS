"""Exercise the review menu, measure the dock and record only the isolated guest."""

import os
import statistics
import time

from check_dock_motion import capture_tools, interval
from measure import processes


def exercise_icons(out, outer, click, call, until, roots, press, capture, switch):
    key, move, record, _ = capture_tools(out, outer, click)
    initial = call()
    assert initial["live"] and initial["mode"] == "C" and initial["width"] == 1280
    x = initial["compareX"]

    def choose(row, field, value):
        press(x, 24)
        until(lambda s: s["comparing"])
        if row == 4:
            capture("menu")
        press(x + 26, 72 + 26 * row)
        until(lambda s: not s["comparing"] and s[field] == value)
        move(620, 580)
        time.sleep(0.35)

    def repeat():
        for _ in range(5):
            for pos in (450, 765):
                move(pos, 777)
                time.sleep(0.26)
                move(620, 580)
                time.sleep(0.21)

    def measure(mode):
        rss = sum(v[1] for v in processes(roots).values()) * os.sysconf("SC_PAGE_SIZE")
        print("MEASURE", mode, "guest RSS MiB", round(rss / 2**20, 1), flush=True)
        call("sample")
        interval(roots, mode + "-idle", lambda: time.sleep(2))
        settled = call("iconSamples")
        assert not settled["arlo"] and not settled["settings"]
        print("MEASURE", mode, "idle dock swaps", settled["swaps"], flush=True)
        interval(roots, mode + "-sweeps", repeat)

    choose(4, "height", 64)
    until(lambda s: s["botReady"] and s["studyReady"])
    capture("rendered")
    choose(0, "mode", "A")
    capture("original")
    measure("A")
    choose(2, "mode", "C")
    ready = until(lambda s: s["botReady"] and s["studyReady"])
    assert ready["glass"] == initial["glass"] or initial["height"] != 64
    call("sample")
    start = round(time.time() * 1000)
    move(450, 777)
    time.sleep(1.85)
    held = call()
    assert held["botFrame"] == 17 and not held["botMoving"]
    assert held["glass"] == ready["glass"] and held["anchor"] == ready["anchor"]
    move(620, 580)
    time.sleep(0.5)
    events = call("iconSamples")["arlo"]
    frames = [i for _, i in events]
    assert max(frames) == 29 and frames[-1] == 0 and frames.count(29) == 1
    end = frames.index(17, frames.index(29))
    assert frames[end:] == sorted(frames[end:], reverse=True)
    gaps = [b[0] - a[0] for a, b in zip(events[:end], events[1:]) if a[1] != 29]
    print(
        "MEASURE first Arlo change / hold ms",
        events[0][0] - start,
        events[end][0] - start,
        "gaps median / max",
        statistics.median(gaps),
        max(gaps),
        "poses",
        frames,
        flush=True,
    )
    call("sample")
    move(765, 777)
    time.sleep(0.5)
    assert call()["switchFrame"] == 10
    move(620, 580)
    time.sleep(0.35)
    steps = call("iconSamples")["settings"]
    assert steps[-1][1] == 0
    print(
        "MEASURE Settings entry+return", [round(p * 10) for _, p in steps], flush=True
    )
    measure("C")
    # Reverse during the turn and head back in before reaching rest.
    call("sample")
    move(450, 777)
    time.sleep(0.42)
    move(620, 580)
    time.sleep(0.05)
    move(450, 777)
    time.sleep(0.25)
    move(620, 580)
    time.sleep(0.55)
    poses = [p for _, p in call("iconSamples")["arlo"]]
    assert poses[-1] == 0 and 0 not in poses[:-1]
    assert any(a > b < c for a, b, c in zip(poses, poses[1:], poses[2:]))
    call("reduced", value=True)
    call("sample")
    move(450, 777)
    time.sleep(0.24)
    move(620, 580)
    time.sleep(0.18)
    assert [p for _, p in call("iconSamples")["arlo"]] == [17, 0]
    call("reduced", value=False)
    print(
        "PASS preloaded, live blur, stable glass, single exchange, stationary and repeated hover",
        flush=True,
    )

    for height, arlo, settings in [
        (56, 479, 738),
        (64, 466, 748),
        (72, 448, 758),
        (80, 430, 768),
    ]:
        choose([56, 64, 72, 80].index(height) + 3, "height", height)
        if height == 72:
            for row, color in [(8, "#ecebe7"), (9, "#21232a"), (7, "")]:
                choose(row, "background", color)
                move(settings + 17, 777)
                time.sleep(0.4)
                assert call()["switchFrame"] == 10
                capture("background-" + str(row))
                move(620, 580)
            continue
        with record("arlo" + str(height)):
            move(arlo - 18, 777)
            time.sleep(1.95)
            move(620, 580)
            time.sleep(0.38)
        for mode in ("C", "B"):
            if mode == "B":
                choose(1, "mode", "B")
            until(lambda s: s["studyReady"] and s["botReady"])
            with record(mode + str(height)):
                move(settings + 17, 777)
                time.sleep(0.8)
                assert call()["travel"] == 1
                move(620, 580)
                time.sleep(0.26)
            assert call()["travel"] == 0
        choose(2, "mode", "C")
        print("PASS recorded", height, "Arlo 04, Settings 02 and QML", flush=True)

    choose(4, "height", 64)
    for pos, menu in [(765, "settingsMenu"), (450, "open")]:
        move(pos, 777)
        time.sleep(0.095)
        click.state(1)
        time.sleep(0.03)
        click.state(0)
        s = until(lambda s: s[menu])
        assert s["botFrame"] == s["switchFrame"] == 0
        key("Escape")
        until(lambda s: not s[menu])
        move(620, 580)
    switch("ithos")
    move(450, 777)
    time.sleep(0.45)
    assert call()["botFrame"] == 0
    press(450, 777)
    assert not call()["open"]
    switch("home")
    print("PASS interrupted click, Escape and unavailable Arlo", flush=True)
