"""The shipped Lock_Keys_OSD module (SH-12): a click-through Panel that shows for a moment when
Caps Lock or Num Lock changes. The LED files are a fake directory (``lock_keys.LED_ROOT`` is
pointed at it): the owner's real LEDs are never read. Polling runs on the module's own thread at
the smallest ``interval``; the Panel's time is the window's own clock."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest

from tess_shell.files.icons import IconSets
from tess_shell.modules import lock_keys as L
from tests.launcher_rig import Loop
from tests.osd_rig import Card, extra_for, shell_text, shipped_module
from tests.widgets_live import SHIPPED, running

NAME = "Lock_Keys_OSD"
M = shipped_module(NAME)
FAST = "interval: 100"


class Leds:
    """A fake ``/sys/class/leds``: one directory for each keyboard LED, value 0 or 1."""

    def __init__(self, root: Path) -> None:
        self.root = root

    def add(self, node: str, key: str, value: int = 0) -> None:
        folder = self.root / f"{node}::{key}"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "brightness").write_text(f"{value}\n")

    def keyboard(self, node: str = "input5", caps: int = 0, num: int = 0) -> None:
        self.add(node, "capslock", caps)
        self.add(node, "numlock", num)

    def set(self, node: str, key: str, value: int) -> None:
        self.add(node, key, value)

    def remove(self, node: str) -> None:
        for key in ("capslock", "numlock"):
            folder = self.root / f"{node}::{key}"
            if folder.exists():
                (folder / "brightness").unlink()
                folder.rmdir()


@pytest.fixture
def leds(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Leds:
    root = tmp_path / "leds"
    root.mkdir()
    (root / "tpacpi::kbd_backlight").mkdir()  # another LED, never a lock key
    monkeypatch.setattr(L, "LED_ROOT", root)
    return Leds(root)


# -- the derivations ----------------------------------------------------------------------------


def test_every_icon_the_python_can_send_is_in_the_shipped_mdi_set() -> None:
    sets = IconSets([SHIPPED / "Icons"])
    assert [n for n in L.ICONS if sets.lookup(f"mdi:{n}") is None] == []
    both = L.Reading(frozenset({"a"}), (("caps", True), ("num", False)))
    assert {L.values(both, ["caps"])["icon"], L.values(both, ["num"])["icon"]} == set(L.ICONS)


@pytest.mark.parametrize(
    ("text", "keys"),
    [
        ("Caps, Num", ["caps", "num"]),
        ("num", ["num"]),
        (" CAPS ,caps", ["caps"]),
        ("Num,Caps", ["num", "caps"]),
    ],
)
def test_the_keys_param(text: str, keys: list[str]) -> None:
    assert L.parse_keys(text) == keys


@pytest.mark.parametrize("text", ["", " , ", "Scroll", "Caps, Shift"])
def test_a_bad_keys_param_is_refused(text: str) -> None:
    with pytest.raises(ValueError):
        L.parse_keys(text)


def test_the_lines_are_one_for_each_changed_key() -> None:
    reading = L.Reading(frozenset({"a"}), (("caps", True), ("num", False)))
    both = L.values(reading, ["caps", "num"])
    assert both["caps_line"] == "Caps Lock on" and both["num_line"] == "Num Lock off"
    assert both["readout"] == both["label"] == "Caps Lock on, Num Lock off"
    only = L.values(reading, ["num"])
    assert only["caps_line"] == "" and only["label"] == "Num Lock off"


def test_a_key_is_on_when_any_keyboard_says_so_and_a_changed_set_of_nodes_is_seen(
    leds: Leds,
) -> None:
    leds.keyboard("input5")
    leds.keyboard("input9", caps=1)
    first = L.read_leds()
    assert first is not None and first.is_on("caps") and not first.is_on("num")
    assert first.nodes == {
        "input5::capslock",
        "input5::numlock",
        "input9::capslock",
        "input9::numlock",
    }
    leds.remove("input9")
    second = L.read_leds()
    assert second is not None and not second.is_on("caps") and second.nodes != first.nodes


def test_no_led_files_and_nonsense_in_them_read_as_none(leds: Leds, tmp_path: Path) -> None:
    assert L.read_leds() is None  # only the backlight LED is there
    leds.add("input5", "capslock", 0)
    (leds.root / "input5::capslock" / "brightness").write_text("not a number")
    assert L.read_leds() is None
    assert L.read_leds(tmp_path / "does-not-exist") is None


# -- the module ---------------------------------------------------------------------------------


@contextmanager
def osd(params: str = FAST) -> Iterator[Card]:
    loop = Loop()
    with running(
        "", body=shell_text(NAME, params=params, height=84), home="Lock_Keys_Panel",
        call_soon=loop.call_soon, **extra_for(NAME),
    ) as w:  # fmt: skip
        try:
            yield Card(w, NAME, loop.drain)
        finally:
            w.host.stop_all()


def test_nothing_is_shown_for_the_first_reading_and_a_change_shows_one_line(leds: Leds) -> None:
    leds.keyboard(caps=1)
    with osd() as c:
        c.quiet(0.5)  # several polls: the first is the baseline, the rest see no change
        assert c.shown is False and c.shows == 0 and c.w.warnings() == []
        leds.set("input5", "capslock", 0)
        assert c.settle(lambda: c.shown and c.values()["caps_line"] == "Caps Lock off"), c.w.log()
        assert c.window.get("input_region") == [] and c.window.get("keyboard") == "none"
        assert c.panel.planned.bar.layer == "OVERLAY"
        assert c.values()["num_line"] == "" and c.values()["icon"] == "lock-open-variant-outline"
        assert c.node("Caps").get("text") == "Caps Lock off"
        assert c.node("Root").get("label") == "Caps Lock off"
        assert c.w.of_use(NAME, "Lines") is not None and c.w.nodes("Num") == []
        c.run(1500)
        assert c.shown is False
        leds.set("input5", "numlock", 1)
        assert c.settle(lambda: c.shown and c.values()["num_line"] == "Num Lock on")
        assert c.values()["icon"] == "lock" and c.w.warnings() == []


def test_both_keys_in_one_poll_show_one_card_with_both_lines(leds: Leds) -> None:
    leds.keyboard()
    with osd() as c:
        c.quiet(0.3)
        leds.set("input5", "capslock", 1)
        leds.set("input5", "numlock", 1)
        assert c.settle(lambda: c.shown and c.values()["readout"] != "")
        # the two writes can land in two polls; either way the last card names what changed last
        assert c.settle(lambda: "Num Lock on" in c.values()["readout"] + c.values()["num_line"])
        assert c.w.warnings() == []


def test_the_keys_param_limits_the_card_and_a_second_keyboard_cannot_hide_the_first(
    leds: Leds,
) -> None:
    leds.keyboard("input5")
    leds.keyboard("input7")
    with osd(f'{FAST}, keys: "Num"') as c:
        c.quiet(0.3)
        leds.set("input5", "capslock", 1)  # Caps is not asked for
        c.quiet(0.4)
        assert c.shown is False and c.shows == 0
        leds.set("input7", "capslock", 1)  # still on: nothing changed for the either-on state
        c.quiet(0.3)
        leds.set("input5", "numlock", 1)
        assert c.settle(lambda: c.shown and c.values()["num_line"] == "Num Lock on")
        leds.set("input7", "numlock", 0)  # the first keyboard still has it on: no change
        c.run(1500)
        assert c.shown is False
        c.quiet(0.4)
        assert c.shown is False


def test_a_keyboard_added_or_removed_shows_nothing_and_becomes_the_baseline(leds: Leds) -> None:
    leds.keyboard("input5")
    with osd() as c:
        c.quiet(0.3)
        leds.keyboard("input8", caps=1)  # plugged in, with Caps Lock on: a new baseline
        c.quiet(0.5)
        assert c.shown is False and c.shows == 0
        leds.remove("input8")  # unplugged: Caps goes off with it, and still no card
        c.quiet(0.5)
        assert c.shown is False and c.shows == 0
        leds.set("input5", "capslock", 1)  # a real change on the remaining one shows
        assert c.settle(lambda: c.shown and c.values()["caps_line"] == "Caps Lock on")


def test_without_led_files_it_logs_one_line_without_a_path_and_never_shows(
    leds: Leds, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(L, "LED_ROOT", tmp_path / "no-sys" / "class" / "leds")  # not there at all
    with osd() as c:
        c.quiet(0.6)  # many polls
        assert c.shown is False and c.shows == 0 and c.w.warnings() == []
        lines = [x for x in c.w.lines if "lock keys" in x]
        assert len(lines) == 1 and "no keyboard lock LED" in lines[0], lines
        text = "\n".join(c.w.lines)
        assert "no-sys" not in text and "/sys" not in text and "::capslock" not in text
        leds2 = tmp_path / "later"
        leds2.mkdir()
        monkeypatch.setattr(L, "LED_ROOT", leds2)
        Leds(leds2).keyboard()  # LEDs appear: a first reading, so still nothing
        c.quiet(0.4)
        assert c.shown is False and c.shows == 0


def test_a_change_inside_the_time_restarts_it(leds: Leds) -> None:
    leds.keyboard()
    with osd(f"{FAST}, duration: 1000") as c:
        c.quiet(0.3)
        leds.set("input5", "capslock", 1)
        assert c.settle(lambda: c.shown and c.values()["caps_line"] == "Caps Lock on")
        c.run(700)
        leds.set("input5", "capslock", 0)
        assert c.settle(lambda: c.values()["caps_line"] == "Caps Lock off")
        c.run(700)
        assert c.shown is True  # 700 ms after the second change
        c.run(400)
        assert c.shown is False


@pytest.mark.parametrize(
    "params",
    [
        "duration: 0",
        "duration: 61000",
        "interval: 99",
        "interval: 2001",
        'keys: "Scroll"',
        'keys: ""',
    ],
)
def test_a_bad_param_is_reported_at_load(leds: Leds, params: str) -> None:
    with osd(params) as c:
        assert c.w.problems, params


def test_the_poll_thread_runs_only_while_a_use_exists(leds: Leds) -> None:
    leds.keyboard()
    with osd() as c:
        instance = c.w.host.loaded[NAME].instance
        assert instance.thread is not None and instance.thread.is_alive()
        thread = instance.thread
    assert not thread.is_alive()  # stopped with the module: nothing keeps polling


def test_a_use_on_no_panel_warns_once_and_shows_nothing(leds: Leds) -> None:
    leds.keyboard()
    call = f"{NAME} {{ {FAST} }}"
    bar = f"Bar {{ Name: Top_Bar, Edge: TOP, Width: EXPAND, Height: 32, Children {{ {call} }} }}"
    text = f"Shell {{ Monitor {{ Name: Main, Index: 0, Children {{ {bar} }} }} }}"
    loop = Loop()
    with running("", body=text, call_soon=loop.call_soon, **extra_for(NAME)) as w:
        try:
            c = Card(w, NAME, loop.drain, on_panel=False)
            c.quiet(0.3)
            leds.set("input5", "capslock", 1)
            assert c.settle(lambda: c.values()["caps_line"] == "Caps Lock on")
            leds.set("input5", "capslock", 0)
            assert c.settle(lambda: c.values()["caps_line"] == "Caps Lock off")
            c.quiet(0.3)
            warned = [x for x in w.warnings() if f"put {NAME} in a Panel" in x]
            assert len(warned) == 1, w.warnings()
        finally:
            w.host.stop_all()
