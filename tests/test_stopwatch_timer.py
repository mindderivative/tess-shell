"""The Stopwatch and the Timer: the counting (no drift, a pause holds, a suspend counts), the texts,
and both modules on a headless Bar with a clock the test moves."""

from __future__ import annotations

from typing import Any

import pytest

from tess_shell.module import Event
from tess_shell.modules import countdown as C
from tests.launcher_rig import Loop
from tests.widgets_live import running

LOOP = Loop()


def test_the_count_holds_while_paused_and_a_late_tick_does_not_drift() -> None:
    count = C.Count()
    count.start(100.0)
    assert count.elapsed(100.0) == 0 and count.elapsed(160.4) == pytest.approx(60.4)
    count.pause(170.0)
    assert count.state == C.PAUSED and count.elapsed(900.0) == pytest.approx(70.0)
    count.start(1000.0)
    assert count.elapsed(1005.0) == pytest.approx(75.0)  # 70 counted + 5 since the resume
    count.reset()
    assert (count.state, count.elapsed(2000.0)) == (C.IDLE, 0)


def test_the_clock_text_is_minutes_and_seconds_and_hours_from_one_hour() -> None:
    assert [C.clock_text(s) for s in (0, 5, 59, 60, 605, 3599, 3600, 3725, 359999)] == [
        "00:00",
        "00:05",
        "00:59",
        "01:00",
        "10:05",
        "59:59",
        "1:00:00",
        "1:02:05",
        "99:59:59",
    ]


def test_a_duration_is_one_to_359999_seconds_and_a_number() -> None:
    assert C.duration_of(300) == 300 and C.duration_of(1) == 1 and C.duration_of(359999) == 359999
    for bad in (0, -5, 360000, "300", None, True):
        with pytest.raises(ValueError):
            C.duration_of(bad)


def test_a_timer_shows_the_time_left_rounded_up_and_ends_at_zero() -> None:
    count = C.Count()
    count.start(0.0)
    two = C.derive("timer", "Tea", count, 10, 7.2)
    assert (two["text"], two["state"], two["running"]) == ("00:03", C.RUNNING, True)
    assert two["tooltip"] == "Tea: Running, 00:03 left of 00:10"
    assert two["progress"] == pytest.approx(0.72)
    count.pause(7.2)
    assert C.derive("timer", "Tea", count, 10, 99.0)["tooltip"] == (
        "Tea: Paused, 00:03 left of 00:10"
    )
    count.state, count.base = C.FINISHED, 10.0
    done = C.derive("timer", "Tea", count, 10, 50.0)
    assert (done["text"], done["finished"], done["progress"]) == ("00:00", True, 1.0)
    assert done["name"] == "Tea 00:00"


def test_a_stopwatch_counts_up_and_names_itself_without_a_label() -> None:
    count = C.Count()
    count.start(0.0)
    got = C.derive("stopwatch", "", count, 0, 125.9)
    assert (got["text"], got["name"], got["tooltip"]) == ("02:05", "02:05", "Running, 02:05")


class Clock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> Clock:
    fake = Clock()
    monkeypatch.setattr(C, "clock", fake)
    return fake


def module(call: str) -> Any:
    return running(call, call_soon=LOOP.call_soon)


def values(w: Any, name: str) -> dict[str, Any]:
    (key,) = [u for u in w.uses if u.startswith(f"{name}@")]
    return dict(w.store.values.get(key, {}))


def instance_of(w: Any, name: str) -> tuple[Any, Any]:
    loaded = w.host.loaded[name]
    (use,) = list(loaded.ctx.uses.values())
    return loaded.instance, use


def test_a_stopwatch_starts_pauses_resumes_and_resets(clock: Clock) -> None:
    with module('Stopwatch { Label: "Work" }') as w:
        sw, use = instance_of(w, "Stopwatch")
        assert sw.tick is None and values(w, "Stopwatch")["text"] == "00:00"
        sw.toggle(Event("click", use.key))
        assert sw.tick is not None  # a one-second tick runs while it runs
        clock.now += 65
        sw.on_tick()
        LOOP.drain()
        w.flush()
        assert values(w, "Stopwatch")["text"] == "01:05"
        sw.toggle(Event("click", use.key))  # pause
        assert sw.tick is None  # no tick while nothing runs
        clock.now += 500
        LOOP.drain()
        w.flush()
        assert (
            values(w, "Stopwatch")["text"] == "01:05"
            and values(w, "Stopwatch")["state"] == "PAUSED"
        )
        sw.toggle(Event("click", use.key))
        clock.now += 5
        sw.on_tick()
        LOOP.drain()
        w.flush()
        assert values(w, "Stopwatch")["text"] == "01:10"
        sw.reset(Event("click", use.key))
        LOOP.drain()
        w.flush()
        assert (
            values(w, "Stopwatch")["text"] == "00:00" and values(w, "Stopwatch")["state"] == "IDLE"
        )
        w.host.stop_all()


def test_a_timer_finishes_once_announces_and_starts_again_from_finished(clock: Clock) -> None:
    with module('Timer { Label: "Tea", Duration: 5, Notify: false }') as w:
        timer, use = instance_of(w, "Timer")
        said: list[tuple[str, str]] = []
        timer.ctx.announce = lambda text, politeness="polite", use=None: said.append(  # type: ignore[method-assign]
            (text, politeness)
        )
        assert values(w, "Timer")["text"] == "00:05"
        timer.toggle(Event("click", use.key))
        clock.now += 3
        timer.on_tick()
        LOOP.drain()
        w.flush()
        assert values(w, "Timer")["text"] == "00:02" and not said
        clock.now += 2.5
        timer.on_tick()
        timer.on_tick()  # a second tick after the finish does nothing more
        LOOP.drain()
        w.flush()
        got = values(w, "Timer")
        assert (got["state"], got["text"], got["progress"]) == ("FINISHED", "00:00", 1.0)
        assert said == [("Tea finished", "assertive")] and timer.tick is None
        timer.toggle(Event("click", use.key))  # from FINISHED it starts again
        LOOP.drain()
        w.flush()
        assert values(w, "Timer")["state"] == "RUNNING" and values(w, "Timer")["text"] == "00:05"
        w.host.stop_all()


def test_set_duration_is_ignored_while_running_and_clamped_otherwise(clock: Clock) -> None:
    with module("Timer { Duration: 60, Notify: false }") as w:
        timer, use = instance_of(w, "Timer")
        timer.set_duration(Event("click", use.key), 90)
        LOOP.drain()
        w.flush()
        assert values(w, "Timer")["text"] == "01:30"
        timer.toggle(Event("click", use.key))
        timer.set_duration(Event("click", use.key), 10)  # running: ignored
        timer.toggle(Event("click", use.key))  # pause
        timer.set_duration(Event("click", use.key), 10_000_000)  # clamped
        LOOP.drain()
        w.flush()
        assert values(w, "Timer")["text"] == "99:59:59"
        w.host.stop_all()


def test_a_notification_is_sent_only_with_notify(clock: Clock) -> None:
    for notify, expected in (("true", ["Tea"]), ("false", [])):
        with module(f'Timer {{ Label: "Tea", Duration: 1, Notify: {notify} }}') as w:
            timer, use = instance_of(w, "Timer")
            sent: list[str] = []
            timer.notify = sent.append  # type: ignore[method-assign]
            timer.toggle(Event("click", use.key))
            clock.now += 2
            timer.on_tick()
            assert sent == expected
            w.host.stop_all()


def test_a_duration_out_of_range_is_reported_at_load(clock: Clock) -> None:
    with module("Timer { Duration: 0 }") as w:
        assert [f.message for f in w.problems if "Duration" in f.message], w.problems
        w.host.stop_all()


def test_a_timer_raises_finished_once_for_the_handler_the_user_wrote(clock: Clock) -> None:
    call = (
        'Timer { Label: "Tea", Duration: 2, Notify: false, '
        'On_Finished { Action: Call, Target: "Driver.pressed", label: <| event.data.label |> } }'
    )
    with module(call) as w:
        timer, use = instance_of(w, "Timer")
        timer.toggle(Event("click", use.key))
        clock.now += 1
        timer.on_tick()
        LOOP.drain()
        assert w.host.loaded["Driver"].instance.seen == []  # not yet
        clock.now += 1.5
        timer.on_tick()
        timer.on_tick()  # a second tick after the finish: no second event
        LOOP.drain()
        seen = w.host.loaded["Driver"].instance.seen
        assert [(s[0], s[2]["label"]) for s in seen] == [("pressed", "Tea")]
        w.host.stop_all()
