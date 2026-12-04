"""The shipped Brightness_OSD module (M8b): a click-through Panel that shows for a moment when the
screen brightness changes. It runs on a fake KDE power management on a private session bus,
in the headless shell of ``tests/widgets_live.py``; time is the window's
own clock, so no test sleeps for a Panel to go away. No real power management or compositor is
involved."""

from __future__ import annotations

import importlib.util
from collections.abc import Iterator
from contextlib import contextmanager
from types import ModuleType
from typing import Any

import pytest

from tess_shell.files.icons import IconSets
from tests.fake_dbus import HAVE_DAEMON, FakeObject, FakeService, wait_for
from tests.modules_rig import Desk, desk
from tests.widgets_live import SHIPPED, running

needs_daemon = pytest.mark.skipif(not HAVE_DAEMON, reason="dbus-daemon is not installed")

PANEL = (
    "Panel { Name: Brightness_Panel, Layer: OVERLAY, Keyboard: NONE, Input_Region: [], "
    "Visible: false, Anchor: [BOTTOM], Inset: [0, 0, 0, 80], Width: 300, Height: 64, "
    "%s Children { Brightness_OSD { %s } } }"
)
BAR = "Bar { Name: Top_Bar, Edge: TOP, Width: EXPAND, Height: 32, Children { %s } }"


def load() -> ModuleType:
    path = SHIPPED / "Brightness_OSD" / "Brightness_OSD_Module.py"
    spec = importlib.util.spec_from_file_location("shipped_brightness_osd", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


M = load()
SETS = IconSets([SHIPPED / "Icons"])


def shell_text(panel: str = "", params: str = "") -> str:
    return (
        "Shell { Monitor { Name: Main, Index: 0, Children { "
        + BAR % "Rectangle { Width: 4, Height: 4 }"
        + " "
        + PANEL % (panel, params)
        + " } } }"
    )


# -- the derivations ----------------------------------------------------------------------------


def test_every_icon_the_python_can_send_is_in_the_shipped_mdi_set() -> None:
    missing = sorted(n for n in M.ICONS if SETS.lookup(f"mdi:{n}") is None)
    assert missing == [], f"not in the shipped mdi set: {missing}"
    assert {M.level_icon(p) for p in (0, 33, 34, 66, 67, 100)} == set(M.ICONS)


@pytest.mark.parametrize(
    ("raw", "maximum", "percent"),
    [
        (0, 100, 0),
        (50, 100, 50),
        (19200, 96000, 20),
        (96000, 96000, 100),
        (5, 0, 0),
        (200, 100, 100),
    ],
)
def test_the_percent_is_of_the_maximum_and_stays_in_range(
    raw: int, maximum: int, percent: int
) -> None:
    assert M.percent_of(raw, maximum) == percent


# -- the module on a fake power management ------------------------------------------------------


class Fake:
    def __init__(self, service: FakeService, obj: FakeObject) -> None:
        self.service, self.obj = service, obj
        self.level = 50

    def set(self, raw: int) -> None:
        self.level = raw
        self.obj.emit("brightnessChanged", raw)


def power(d: Desk, level: int = 50, maximum: int = 100) -> Fake:
    service = d.session.service(M.SERVICE)
    state = {"level": level}
    obj = service.add(
        M.PATH,
        M.INTERFACE,
        methods={
            "brightness": ([], "i", lambda: state["level"]),
            "brightnessMax": ([], "i", lambda: maximum),
        },
        signals={"brightnessChanged": "i", "brightnessMaxChanged": "i"},
    )
    fake = Fake(service, obj)
    fake.level = level
    original = fake.set

    def set_(raw: int) -> None:
        state["level"] = raw
        original(raw)

    fake.set = set_  # type: ignore[method-assign]
    return fake


class View:
    def __init__(self, d: Desk, w: Any) -> None:
        self.d, self.w = d, w

    @property
    def panel(self) -> Any:
        return self.w.surface("Brightness_Panel")

    @property
    def shown(self) -> bool:
        return not self.panel.hidden

    @property
    def shows(self) -> int:
        return sum(1 for x in self.w.lines if "Panel Brightness_Panel" in x and " shown (" in x)

    def values(self) -> dict[str, Any]:
        (key,) = [u for u in self.w.uses if u.startswith("Brightness_OSD@")]
        return dict(self.w.store.values[key])

    def settle(self, predicate: Any) -> bool:
        return self.d.settle(self.w, predicate)

    def run(self, ms: float) -> None:
        self.d.pump.drain()
        self.panel.window.advance(ms)
        self.w.flush()


@contextmanager
def osd(d: Desk, text: str | None = None) -> Iterator[View]:
    with running("", body=text or shell_text(), home="Brightness_Panel", dbus=d.layer) as w:
        try:
            yield View(d, w)
        finally:
            w.host.stop_all()


@needs_daemon
def test_nothing_is_shown_for_the_first_reading() -> None:
    with desk() as d:
        fake = power(d, level=40)
        fake.service.up()
        with osd(d) as v:
            assert v.settle(lambda: v.values()["percent"] == 40), v.w.log()
            v.run(5000)
            assert v.shown is False and v.shows == 0
            assert v.w.warnings() == []


@needs_daemon
def test_a_change_shows_the_click_through_panel_with_the_level() -> None:
    with desk() as d:
        fake = power(d, level=40)
        fake.service.up()
        with osd(d) as v:
            assert v.settle(lambda: v.values()["percent"] == 40)
            fake.set(80)
            assert v.settle(lambda: v.shown and v.values()["percent"] == 80), v.w.log()
            w = v.panel.window
            assert w.get("input_region") == [] and w.get("keyboard") == "none"
            assert v.panel.planned.bar.layer == "OVERLAY"
            assert v.w.of_use("Brightness_OSD", "Value").get("text") == "80 %"
            assert v.w.of_use("ProgressBar", "Root").get("value") == 80
            assert v.w.of_use("Brightness_OSD", "Root").get("label") == "Brightness, 80 %"
            assert v.values()["icon"] == "brightness-7"
            assert v.w.warnings() == []


@needs_daemon
def test_it_hides_after_the_duration_and_a_change_restarts_the_time() -> None:
    with desk() as d:
        fake = power(d)
        fake.service.up()
        with osd(d, shell_text(params="duration: 1000")) as v:
            assert v.settle(lambda: v.values()["percent"] == 50)
            fake.set(60)
            assert v.settle(lambda: v.shown and v.values()["percent"] == 60)
            v.run(700)
            fake.set(70)
            assert v.settle(lambda: v.values()["percent"] == 70)
            v.run(700)
            assert v.shown is True  # 700 ms after the second change
            v.run(400)
            assert v.shown is False


@needs_daemon
def test_the_same_level_again_shows_nothing_and_a_missing_service_never_shows() -> None:
    with desk() as d:
        fake = power(d)
        fake.service.up()
        with osd(d) as v:
            assert v.settle(lambda: v.values()["percent"] == 50)
            fake.set(50)
            wait_for(lambda: False, timeout=0.3)
            v.run(100)
            assert v.shown is False and v.shows == 0
    with desk() as d:  # no power management on the bus at all
        with osd(d) as v:
            v.run(2000)
            assert v.shown is False and v.values()["percent"] == 0
            assert v.w.warnings() == []


@pytest.mark.parametrize("duration", ["0", "-5", "61000"])
def test_a_bad_duration_is_reported_at_load(duration: str) -> None:
    with desk() as d:
        with osd(d, shell_text(params=f"duration: {duration}")) as v:
            assert [f.message for f in v.w.problems if "duration" in f.message], v.w.problems


@needs_daemon
def test_the_card_and_its_bar_keep_their_size_at_every_level() -> None:
    """Owner's KWin check 6: above about 85 % the bar and the card grew for half a second (the bar
    was a flex item that sized itself from its fill). Sizes are read frame by frame while the fill
    eases to each level."""
    with desk() as d:
        fake = power(d, level=10)
        fake.service.up()
        with osd(d) as v:
            assert v.settle(lambda: v.values()["percent"] == 10)
            seen: set[tuple[float, ...]] = set()
            for level in (0, 25, 50, 84, 85, 86, 90, 95, 100, 40, 100):
                fake.set(level)
                assert v.settle(lambda level=level: v.values()["percent"] == level and v.shown)
                for _ in range(40):  # the fill eases over the medium duration
                    v.run(16)
                    parts = [
                        v.w.of_use("ProgressBar", "Root"),
                        v.w.of_use("Brightness_OSD", "Root"),
                        v.w.of_use("Brightness_OSD", "Glyph"),
                        v.w.of_use("Brightness_OSD", "Value"),
                    ]
                    seen.add(tuple(float(p.get("layout_width")) for p in parts))
            assert len(seen) == 1, sorted(seen)
            bar, root, glyph, value = seen.pop()
            assert (root, glyph, value) == (300.0, 24.0, 64.0)  # nothing shrinks or grows
            assert bar > 100  # and the bar takes what is left
