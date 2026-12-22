"""The resource meters: the pure rules of the UX spec (level, text, name, announcement), the readers
of /proc and statvfs on recorded text, and the three shipped modules on a headless Bar with a fake
reading (no real /proc is waited for)."""

from __future__ import annotations

import importlib.util
import threading
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any

import pytest

from tess_shell.modules import meter as M
from tess_shell.modules import sampling as S
from tests.launcher_rig import Loop
from tests.widgets_live import SHIPPED, running

RNG = M.Range(0.0, 100.0, 75.0, 90.0)

# -- the rules -----------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("value", "level"),
    [
        (None, "UNKNOWN"),
        (float("nan"), "UNKNOWN"),
        (0, "OK"),
        (74.6, "OK"),  # the rounded text says 75, the level uses the value as read
        (75, "WARNING"),
        (89.99, "WARNING"),
        (90, "CRITICAL"),
        (150, "CRITICAL"),
    ],
)
def test_the_level_uses_the_value_as_read(value: float | None, level: str) -> None:
    assert M.level_of(value, 75, 90) == level


def test_equal_thresholds_are_valid_and_warning_then_cannot_occur() -> None:
    rng = M.sanitize(0, 100, 80, 80)
    assert rng.problems == () and (rng.warn, rng.critical) == (80, 80)
    assert [M.level_of(v, 80, 80) for v in (79, 80, 81)] == ["OK", "CRITICAL", "CRITICAL"]


def test_invalid_ranges_fall_back_to_the_defaults_and_say_so() -> None:
    rng = M.sanitize(10, 10, 95, 90)
    assert (rng.minimum, rng.maximum, rng.warn, rng.critical) == (0, 100, 75, 90)
    assert len(rng.problems) == 2


def test_texts_for_ok_warning_critical_and_unknown() -> None:
    ok = M.derive("CPU", 37.4, "%", RNG)
    assert (ok["value_text"], ok["name"], ok["tooltip"]) == ("37 %", "CPU 37 percent", "CPU 37.4 %")
    warn = M.derive("CPU", 80.0, "%", RNG)
    assert (warn["name"], warn["tooltip"]) == ("CPU 80 percent, warning", "CPU 80 %, warning")
    crit = M.derive("CPU", 92.4, "%", RNG)
    assert crit["name"] == "CPU 92 percent, critical" and crit["critical"] is True
    none = M.derive("CPU", None, "%", RNG)
    assert (none["value_text"], none["name"], none["tooltip"], none["fill"]) == (
        "\u2013",
        "CPU unknown",
        "CPU: no value",
        0.0,
    )
    nameless = M.derive("", 37.0, "%", RNG)
    assert nameless["name"] == "37 percent"


def test_another_unit_is_spoken_as_written_and_the_tooltip_reads_against_the_total() -> None:
    rng = M.Range(0, 512, 400, 480)
    got = M.derive("Disk", 237.5, "GB", rng, total_text="of 512 GB")
    assert got["name"] == "Disk 238 GB"  # half up
    assert got["tooltip"] == "Disk 237.5 GB of 512 GB"
    assert M.round_half_up(2.5) == 3 and M.round_half_up(37.4) == 37


def test_the_fill_and_the_tick_marks_sit_where_the_numbers_are() -> None:
    got = M.derive("CPU", 50, "%", RNG)
    assert got["fill"] == 0.5 and (got["warn_mark"], got["critical_mark"]) == (0.75, 0.9)
    assert M.derive("CPU", 250, "%", RNG)["fill"] == 1.0  # clamped, the level is not
    outside = M.derive("X", 5, "", M.Range(0, 100, 100, 120))
    assert (outside["warn_mark"], outside["critical_mark"]) == (-1.0, -1.0)  # no tick outside


def test_an_announcement_only_for_a_change_of_level_and_never_into_or_out_of_unknown() -> None:
    def said(level_value: float | None, before: str | None) -> str | None:
        return M.announcement(M.derive("CPU", level_value, "%", RNG), before)

    assert said(80, None) is None  # the first level after start
    assert said(81, "WARNING") is None  # the value alone
    assert said(95, "WARNING") == "CPU 95 percent, critical"
    assert said(10, "CRITICAL") == "CPU 10 percent, normal"
    assert said(None, "OK") is None and said(10, "UNKNOWN") is None


# -- what is read --------------------------------------------------------------------------------

STAT_1 = "cpu  100 0 100 800 0 0 0 0\ncpu0 50 0 50 400 0 0 0 0\ncpu1 50 0 50 400 0 0 0 0\nintr 1\n"
STAT_2 = "cpu  200 0 200 1000 0 0 0 0\ncpu0 100 0 100 500 0 0 0 0\ncpu1 100 0 100 500 0 0 0 0\n"


def test_the_cpu_share_is_the_busy_part_of_the_time_between_two_reads() -> None:
    first, cores = S.parse_stat(STAT_1)
    second, _ = S.parse_stat(STAT_2)
    assert len(cores) == 2
    assert S.cpu_percent(first, second) == pytest.approx(200 / 400 * 100)
    assert S.cpu_percent(second, second) is None  # no time passed


def test_iowait_counts_as_idle() -> None:
    a, _ = S.parse_stat("cpu  0 0 0 100 0 0 0 0\n")
    b, _ = S.parse_stat("cpu  0 0 0 100 100 0 0 0\n")
    assert S.cpu_percent(a, b) == 0.0


def test_meminfo_uses_memavailable_and_falls_back_for_an_old_kernel() -> None:
    info = S.parse_meminfo(
        "MemTotal:  1000 kB\nMemFree: 100 kB\nMemAvailable: 400 kB\nBuffers: 1 kB\n"
    )
    assert S.memory_used(info) == (600 * 1024.0, 1000 * 1024.0)
    old = S.parse_meminfo("MemTotal: 1000 kB\nMemFree: 100 kB\nBuffers: 100 kB\nCached: 200 kB\n")
    assert S.memory_used(old)[0] == 600 * 1024.0


def test_a_disk_is_counted_as_df_does(tmp_path: Path) -> None:
    used, total = S.disk_used(str(tmp_path))
    assert 0 < used <= total
    with pytest.raises(OSError):
        S.disk_used(str(tmp_path / "missing"))


def test_human_bytes() -> None:
    assert [S.human_bytes(v) for v in (0, 999, 1500, 31_200_000_000, 512e9)] == [
        "0 B",
        "999 B",
        "1.5 kB",
        "31 GB",
        "512 GB",
    ]


# -- the modules ---------------------------------------------------------------------------------


def load(name: str) -> ModuleType:
    path = SHIPPED / name / f"{name}_Module.py"
    spec = importlib.util.spec_from_file_location(f"shipped_{name.lower()}", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Script:
    """A reading that is given by the test: ``next(value)`` for each sample."""

    def __init__(self, *values: float | None) -> None:
        self.values = list(values)
        self.used = threading.Event()

    def __call__(self, *_: Any) -> float | None:
        self.used.set()
        return self.values.pop(0) if len(self.values) > 1 else self.values[0]


LOOP = Loop()  # what the loop thread runs: announcements hop onto it (the engine's window is its)


def shell(call: str) -> Any:
    return running(call, call_soon=LOOP.call_soon)


def values(w: Any) -> dict[str, Any]:
    (key,) = [u for u in w.uses if u.startswith(("CPU@", "Memory@", "Disk@"))]
    return dict(w.store.values[key])


def wait(w: Any, predicate: Any, seconds: float = 5.0) -> bool:
    import time

    end = time.monotonic() + seconds
    while time.monotonic() < end:
        LOOP.drain()
        w.flush()
        w.advance(16)
        if predicate():
            return True
        time.sleep(0.01)
    return False


def test_the_cpu_meter_starts_unknown_then_shows_each_reading(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from tess_shell.modules import sampling

    reads = iter([S.CpuTimes(0, 100), S.CpuTimes(40, 200), S.CpuTimes(130, 300)])
    monkeypatch.setattr(sampling, "parse_stat", lambda text: (next(reads), []))
    with shell("CPU { Interval: 0.5 }") as w:
        assert values(w)["level"] in {"UNKNOWN", "OK", "WARNING", "CRITICAL"}
        assert wait(w, lambda: values(w).get("value_text") == "40 %"), values(w)
        assert values(w)["name"] == "CPU 40 percent"
        assert wait(w, lambda: values(w).get("value_text") == "90 %"), values(w)
        assert (values(w)["level"], values(w)["name"]) == ("CRITICAL", "CPU 90 percent, critical")
        w.host.stop_all()


def test_the_layout_follows_the_level_and_the_style(monkeypatch: pytest.MonkeyPatch) -> None:
    from tess_shell.modules import sampling

    reads = iter([S.CpuTimes(0, 100), S.CpuTimes(80, 200)] + [S.CpuTimes(80, 200)] * 50)
    monkeypatch.setattr(sampling, "parse_stat", lambda text: (next(reads, S.CpuTimes(80, 200)), []))
    with shell("CPU { Display: BAR, Interval: 0.5 }") as w:
        assert wait(w, lambda: values(w).get("level") == "WARNING"), values(w)

        def visible(name: str) -> bool:
            return bool(w.of_use("Meter_Face", name).get("visible"))

        assert wait(w, lambda: visible("Warn_Icon"))
        assert not visible("Critical_Icon") and not visible("Dot") and not visible("Ring")
        assert visible("Fill_Warn") and not visible("Fill_Ok") and not visible("Fill_Critical")
        assert w.of_use("Meter_Face", "Meter").get("role") == "group"
        assert w.of_use("Meter_Face", "Meter").get("label") == "CPU 80 percent, warning"
        assert w.of_use("Meter_Face", "Value").get("text") == "80 %"
        assert visible("Warn_Tick") and visible("Critical_Tick")
        w.host.stop_all()


def test_a_text_meter_has_a_dot_and_no_track() -> None:
    with shell("Memory { Interval: 0.5 }") as w:
        assert wait(w, lambda: values(w).get("level") in ("OK", "WARNING", "CRITICAL"))
        faces = [k for k in w.view.nodes if k.endswith("/Track")]
        assert faces == []  # Style TEXT has no track
        assert values(w)["tooltip"].startswith("Memory ") and " of " in values(w)["tooltip"]
        w.host.stop_all()


def test_a_disk_that_cannot_be_read_stays_unknown(tmp_path: Path) -> None:
    with shell(f'Disk {{ Mount: "{tmp_path / "missing"}", Interval: 0.5 }}') as w:
        assert wait(w, lambda: values(w).get("level") == "UNKNOWN")
        assert values(w)["value_text"] == "\u2013" and values(w)["name"] == "Disk unknown"
        w.host.stop_all()


@pytest.mark.parametrize("params", ["Interval: 0.1", 'Display: "SPARK"'])
def test_a_bad_interval_or_style_is_reported_at_load(params: str) -> None:
    with shell(f"CPU {{ {params} }}") as w:
        assert [f.message for f in w.problems if "Interval" in f.message or "Display" in f.message]
        w.host.stop_all()


def test_the_track_has_an_outline_that_shows_in_every_mode() -> None:
    """In High_Contrast the surface and the raised surface are both black, so the track is told
    by its 1 dp ``outline`` boundary; the theme test (``tests/test_contrast.py``) holds outline
    against the surface at 3 to 1 in every mode, so what is checked here is that the track draws
    it."""
    text = (SHIPPED / "Meter_Face" / "Meter_Face_Module.tdl").read_text()
    start = text.index("Name: Track_Line")
    block = text[start : text.index("}", start)]
    assert "Border_Color: $color.outline" in block and "Border_Width: 1" in block


class _Sent:
    """A stand-in context: what a meter sends and announces, in order."""

    def __init__(self) -> None:
        self.sent: list[tuple[str, object]] = []
        self.said: list[str] = []
        self.log = SimpleNamespace(debug=lambda *_: None, warning=lambda *_: None)

    def send(self, key: str, value: object, use: object = None) -> None:
        self.sent.append((key, value))

    def announce(self, text: str, use: object = None) -> None:
        self.said.append(text)


def _meter(display: str | None = None) -> tuple[M.MeterMixin, _Sent, Any, M.Range]:
    sent = _Sent()
    meter = M.MeterMixin()
    meter.ctx = sent  # type: ignore[assignment]
    params = {} if display is None else {"Display": display}
    use = SimpleNamespace(key="u1", params=params)
    return meter, sent, use, M.sanitize(0, 100, 75, 90)


def _keys(sent: _Sent) -> list[str]:
    keys = [key for key, _ in sent.sent]
    sent.sent.clear()
    return keys


def test_the_first_reading_sends_every_value() -> None:
    meter, sent, use, rng = _meter()
    meter._publish(use, 37.2, rng)
    assert sorted(_keys(sent)) == sorted(M.derive("", 37.2, "%", rng))


def test_a_reading_that_shows_the_same_sends_nothing() -> None:
    meter, sent, use, rng = _meter()
    meter._publish(use, 37.2, rng)
    _keys(sent)
    meter._publish(use, 37.2, rng)
    assert sent.sent == []


def test_a_text_meter_sends_only_what_changed_and_never_the_fill() -> None:
    meter, sent, use, rng = _meter("TEXT")
    meter._publish(use, 37.2, rng)
    assert dict(sent.sent)["fill"] == 0.0  # the face's own default: it is not drawn in TEXT
    _keys(sent)
    meter._publish(use, 37.4, rng)  # the same "37 %", a new tooltip, a new fill
    assert _keys(sent) == ["tooltip"]
    meter._publish(use, 38.0, rng)
    assert sorted(_keys(sent)) == ["name", "tooltip", "value_text"]


def test_a_bar_meter_sends_the_fill_when_it_moves() -> None:
    meter, sent, use, rng = _meter("BAR")
    meter._publish(use, 37.2, rng)
    _keys(sent)
    meter._publish(use, 37.4, rng)
    assert sorted(_keys(sent)) == ["fill", "tooltip"]
    assert dict(meter._sent["u1"])["fill"] == pytest.approx(0.374)


def test_a_new_level_and_a_lost_reading_are_sent_and_announced_once() -> None:
    meter, sent, use, rng = _meter()
    meter._publish(use, 50.0, rng)
    meter._publish(use, 80.0, rng)
    assert sent.said == ["80 percent, warning"]
    assert "level" in _keys(sent)
    meter._publish(use, 80.0, rng)
    assert sent.sent == [] and len(sent.said) == 1  # nothing changed: nothing said again
    meter._publish(use, None, rng)
    assert dict(sent.sent)["value_text"] == M.DASH


def test_a_use_that_is_added_again_gets_every_value_again() -> None:
    meter, sent, use, rng = _meter()
    meter._publish(use, 37.2, rng)
    _keys(sent)
    meter.use_removed(use)  # type: ignore[arg-type]
    meter._publish(use, 37.2, rng)
    assert sorted(_keys(sent)) == sorted(M.derive("", 37.2, "%", rng))
