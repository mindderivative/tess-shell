"""The shipped Layout_OSD module (SH-12): a click-through Panel that shows for a moment when the
active keyboard layout changes. It runs on a fake ``org.kde.keyboard`` on a private session bus, in
the headless shell of ``tests/widgets_live.py``. No real keyboard service or compositor is
involved."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

import pytest

from tess_shell.modules import keyboard_layout as K
from tests.fake_dbus import HAVE_DAEMON, wait_for
from tests.modules_rig import Desk, desk
from tests.osd_rig import Card, extra_for, shell_text, shipped_module
from tests.test_keyboard_layout import LAYOUTS, FakeKeyboard
from tests.widgets_live import running

M = shipped_module("Layout_OSD")
NAME = "Layout_OSD"
needs_daemon = pytest.mark.skipif(not HAVE_DAEMON, reason="dbus-daemon is not installed")


def test_the_values_are_the_short_and_the_long_name() -> None:
    assert M.values(LAYOUTS[0], False) == {
        "layout": "US",
        "name": "English (US)",
        "readout": "English (US)",
        "label": "Keyboard layout, English (US)",
    }
    assert M.values(LAYOUTS[1], False)["layout"] == "DE"
    assert M.values(LAYOUTS[1], True)["layout"] == "DE-NODEADKEYS"


@contextmanager
def osd(d: Desk, params: str = "") -> Iterator[Card]:
    with running(
        "", body=shell_text(NAME, params=params, height=84), home="Layout_Panel", dbus=d.layer,
        **extra_for(NAME),
    ) as w:  # fmt: skip
        try:
            yield Card(w, NAME, d.pump.drain)
        finally:
            w.host.stop_all()


def keyboard(d: Desk, count: int = 3) -> FakeKeyboard:
    fake = FakeKeyboard(d.session)
    fake.layouts = LAYOUTS[:count]
    fake.service.up()
    return fake


@needs_daemon
def test_nothing_is_shown_for_the_first_reading() -> None:
    with desk() as d:
        keyboard(d)
        with osd(d) as c:
            assert c.settle(lambda: c.values()["layout"] == "US"), c.w.log()
            c.run(5000)
            assert c.shown is False and c.shows == 0 and c.w.warnings() == []


@needs_daemon
def test_a_change_shows_the_click_through_panel_with_both_names() -> None:
    with desk() as d:
        fake = keyboard(d)
        with osd(d) as c:
            assert c.settle(lambda: c.values()["layout"] == "US")
            fake.index = 1
            fake.obj.emit("layoutChanged", 1)
            assert c.settle(lambda: c.shown and c.values()["layout"] == "DE"), c.w.log()
            assert c.window.get("input_region") == [] and c.window.get("keyboard") == "none"
            assert c.panel.planned.bar.layer == "OVERLAY"
            assert c.node("Code").get("text") == "DE" and c.node("Value").get("text") == "German"
            assert c.node("Root").get("label") == "Keyboard layout, German"
            assert c.w.warnings() == []


@needs_daemon
def test_show_variant_and_a_second_change_inside_the_time_restarts_it() -> None:
    with desk() as d:
        fake = keyboard(d)
        with osd(d, "duration: 1000, show_variant: true") as c:
            assert c.settle(lambda: c.values()["layout"] == "US")
            fake.obj.emit("layoutChanged", 1)
            assert c.settle(lambda: c.shown and c.values()["layout"] == "DE-NODEADKEYS")
            c.run(700)
            fake.obj.emit("layoutChanged", 2)
            assert c.settle(lambda: c.values()["layout"] == "FR")
            c.run(700)
            assert c.shown is True  # 700 ms after the second change
            c.run(400)
            assert c.shown is False


@needs_daemon
def test_one_layout_shows_nothing_and_the_same_layout_again_shows_nothing() -> None:
    with desk() as d:
        fake = keyboard(d, count=1)
        with osd(d) as c:
            assert c.settle(lambda: c.values()["layout"] == "US")
            fake.obj.emit("layoutChanged", 0)
            wait_for(lambda: False, timeout=0.3)
            c.run(100)
            assert c.shown is False and c.shows == 0
    with desk() as d:
        fake = keyboard(d)
        with osd(d) as c:
            assert c.settle(lambda: c.values()["layout"] == "US")
            fake.obj.emit("layoutChanged", 0)  # the same layout again
            wait_for(lambda: False, timeout=0.3)
            c.run(100)
            assert c.shown is False and c.shows == 0


@needs_daemon
def test_a_change_of_the_list_keeps_the_active_layout_as_the_baseline() -> None:
    with desk() as d:
        fake = keyboard(d)
        with osd(d) as c:
            assert c.settle(lambda: c.values()["layout"] == "US")
            fake.layouts = [LAYOUTS[2], LAYOUTS[0], LAYOUTS[1]]  # reordered: US is at 1 now
            fake.index = 1
            fake.obj.emit("layoutListChanged")
            wait_for(lambda: False, timeout=0.3)
            c.quiet(0.2)
            assert c.shown is False and c.shows == 0 and c.values()["layout"] == "US"
            fake.index = 2  # and from there, a switch shows
            fake.obj.emit("layoutChanged", 2)
            assert c.settle(lambda: c.shown and c.values()["layout"] == "DE")


@needs_daemon
def test_a_service_that_appears_late_or_comes_back_is_a_new_baseline() -> None:
    with desk() as d:
        fake = FakeKeyboard(d.session)  # not on the bus yet
        with osd(d) as c:
            c.quiet(0.3)
            assert c.shown is False and c.values()["layout"] == ""  # no service: never shows
            fake.service.up()
            assert c.settle(lambda: c.values()["layout"] == "US"), c.w.log()
            c.run(100)
            assert c.shown is False and c.shows == 0
            fake.service.down()
            wait_for(lambda: False, timeout=0.3)
            fake.index = 2
            fake.service.up()
            assert c.settle(lambda: c.values()["layout"] == "FR"), c.w.log()
            c.run(100)
            assert c.shown is False and c.shows == 0
    assert K.KBD == "org.kde.keyboard"


@pytest.mark.parametrize("duration", ["0", "-5", "61000"])
def test_a_bad_duration_is_reported_at_load(duration: str) -> None:
    with desk() as d:
        with osd(d, f"duration: {duration}") as c:
            assert [f.message for f in c.w.problems if "duration" in f.message], c.w.problems
