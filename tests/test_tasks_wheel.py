"""Tasks parity, the wheel over a group (Tasks Parity > SH-2 Leftovers): one step to the next or
the previous window of an entry in list order, folded to one step in 150 ms, the wrap, ``scroll:
NONE``, the keyboard twin (``cycle``), the first step into an inactive entry, and that no title is
announced."""

from __future__ import annotations

import importlib.util
import inspect
from types import SimpleNamespace
from typing import Any

import pytest

from tess_shell.module import Event
from tests.widgets_live import SHIPPED

spec = importlib.util.spec_from_file_location(
    "shipped_tasks_wheel", SHIPPED / "Tasks" / "Tasks_Module.py"
)
assert spec is not None and spec.loader is not None
T = importlib.util.module_from_spec(spec)
spec.loader.exec_module(T)

TITLE = "PRIVATE-TITLE"


def win(wid: str, app: str = "firefox", **flags: Any) -> Any:
    base = {
        "id": wid, "title": TITLE, "app": app, "output": "M", "desktops": (),
        "active": False, "minimized": False, "attention": False,
    }  # fmt: skip
    base.update(flags)
    return SimpleNamespace(**base)


class Rig:
    def __init__(self, windows: list[Any], **params: Any) -> None:
        self.windows = windows
        self.activated: list[str] = []
        self.said: list[str] = []
        self.m = T.Tasks()
        self.use = SimpleNamespace(
            key="Tasks@u1",
            monitor="M",
            params={"monitor": "ALL", "desktop": "ALL", "Group": "APP", **params},
        )
        self.m.ctx = SimpleNamespace(  # type: ignore[assignment]
            uses={"Tasks@u1": self.use},
            windows=SimpleNamespace(
                list=lambda: tuple(self.windows),
                activate=lambda i: self.activated.append(i),
            ),
            announce=lambda text, politeness="polite", use=None: self.said.append(text),
        )
        self.m.name = lambda app: app.title()  # type: ignore[method-assign]
        self.m.icon = lambda app, size: "i"  # type: ignore[method-assign]
        self.refresh()

    def refresh(self) -> None:
        self.m.all_ids = {w.id for w in self.windows}
        self.m.note_active(tuple(self.windows))
        rows = self.m.rows(self.use, tuple(self.windows))
        self.m.shown[self.use.key] = [r["id"] for r in rows]

    def wheel(self, delta: float, at: float, entry: str = "w1") -> None:
        self.m.scroll(Event("scroll", "Tasks@u1", time=at, delta=delta), entry, delta)

    def key(self, key: str, **k: Any) -> None:
        self.m.key(Event("key_down", "Tasks@u1", key=key, **k), "w1")


THREE = ["w1", "w2", "w3"]


def three(active: str = "w2") -> list[Any]:
    return [win(w, active=(w == active)) for w in THREE]


def test_a_step_down_activates_the_next_window_and_a_step_up_the_previous_in_list_order() -> None:
    rig = Rig(three())
    rig.wheel(1, 10.0)
    rig.wheel(-1, 10.5)
    assert rig.activated == ["w3", "w1"]


def test_five_fast_events_are_one_step_and_a_later_one_is_another() -> None:
    rig = Rig(three())
    for n in range(5):
        rig.wheel(1, 10.0 + n * 0.02)  # 80 ms in all
    assert rig.activated == ["w3"]
    rig.wheel(1, 10.2)
    assert rig.activated == ["w3", "w3"]  # the list did not change: the same window again


def test_a_wheel_that_sends_fractions_makes_one_step_for_a_notch() -> None:
    rig = Rig(three())
    for n in range(3):
        rig.wheel(0.25, 10.0 + n)
    assert rig.activated == []
    rig.wheel(0.25, 14.0)
    rig.wheel(0.25, 15.0)
    assert rig.activated == ["w3"]


def test_the_ends_wrap_by_default_and_stop_with_scroll_wrap_false() -> None:
    rig = Rig(three("w3"))
    rig.wheel(1, 10.0)
    assert rig.activated == ["w1"]
    rig = Rig(three("w1"))
    rig.wheel(-1, 10.0)
    assert rig.activated == ["w3"]
    rig = Rig(three("w3"), scroll_wrap=False)
    rig.wheel(1, 10.0)
    assert rig.activated == []
    rig.wheel(-1, 11.0)
    assert rig.activated == ["w2"]


def test_scroll_none_and_one_window_do_nothing_and_scroll_reverse_flips() -> None:
    rig = Rig(three(), scroll="NONE")
    rig.wheel(1, 10.0)
    assert rig.activated == []
    one = Rig([win("w1", active=True)])
    one.wheel(1, 10.0)
    pinned = Rig(three())
    pinned.wheel(1, 10.0, entry="kate")  # not an entry of the row
    assert one.activated == [] and pinned.activated == []
    flipped = Rig(three(), scroll_reverse=True)
    flipped.wheel(1, 10.0)
    assert flipped.activated == ["w1"]


def test_junk_deltas_and_ids_do_nothing() -> None:
    rig = Rig(three())
    for delta in (0, True, float("nan"), "1", None):
        rig.m.scroll(Event("scroll", "Tasks@u1", time=10.0), "w1", delta)  # type: ignore[arg-type]
    rig.m.scroll(Event("scroll", "Tasks@u1", time=10.0), 5, 1)  # type: ignore[arg-type]
    rig.m.scroll(Event("scroll", "Nope", time=10.0), "w1", 1)
    assert rig.activated == []


def test_the_first_step_into_an_inactive_entry_goes_to_its_most_recent_window_either_way() -> None:
    items = [*three(), win("k1", "kate", active=False)]
    rig = Rig(items)
    # w2 was active, then w3, then the user went to kate: the entry has no active window
    for active in ("w2", "w3", "k1"):
        for w in items:
            w.active = w.id == active
        rig.refresh()
    rig.wheel(-1, 10.0)  # a step up: still the most recent, not the previous
    assert rig.activated == ["w3"]
    items[2].active, items[3].active = True, False
    rig.refresh()
    rig.wheel(1, 11.0)  # now it goes on from w3
    assert rig.activated == ["w3", "w1"]


def test_cycle_and_the_up_and_down_keys_give_the_same_steps_as_the_wheel() -> None:
    wheel = Rig(three())
    wheel.wheel(1, 10.0)
    wheel.wheel(-1, 11.0)
    keys = Rig(three())
    keys.key("arrow_down")
    keys.key("arrow_up")
    action = Rig(three())
    action.m.cycle(Event("click", "Tasks@u1"), "w1", 1)
    action.m.cycle(Event("click", "Tasks@u1"), "w1", -1)
    assert wheel.activated == keys.activated == action.activated == ["w3", "w1"]
    other = Rig(three())
    other.key("arrow_down", shift=True)
    other.key("arrow_up", ctrl=True)
    assert other.activated == []


def test_cycle_ignores_a_bad_step_and_a_single_window_and_works_with_scroll_none() -> None:
    rig = Rig(three(), scroll="NONE")
    for step in (0, True, "1", None, float("nan")):
        rig.m.cycle(Event("click", "Tasks@u1"), "w1", step)  # type: ignore[arg-type]
    assert rig.activated == []
    rig.m.cycle(Event("click", "Tasks@u1"), "w1", 1)  # the keyboard path is not the wheel's switch
    assert rig.activated == ["w3"]
    one = Rig([win("w1", active=True)])
    one.m.cycle(Event("click", "Tasks@u1"), "w1", 1)
    assert one.activated == []


def test_a_step_is_announced_with_the_application_and_the_place_never_a_title() -> None:
    rig = Rig(three(), announce=True)
    rig.wheel(1, 10.0)
    assert rig.said == ["Firefox, window 3 of 3"]
    quiet = Rig(three())
    quiet.wheel(1, 10.0)
    assert quiet.said == []
    assert not any(TITLE in text for text in rig.said)


def test_the_module_never_signals_a_process_or_looks_one_up_by_name() -> None:
    text = inspect.getsource(T)
    for banned in ("os.kill", "killpg", "pkill", "pgrep", "signal.", "subprocess", "Popen"):
        assert banned not in text


def test_scroll_must_be_cycle_or_none() -> None:
    rig = Rig([], scroll="SPIN")
    with pytest.raises(ValueError, match="scroll"):
        rig.m.validate_use(
            SimpleNamespace(params={"monitor": "THIS", "desktop": "CURRENT", "scroll": "SPIN"})  # type: ignore[arg-type]
        )


def test_with_group_none_the_wheel_goes_round_the_row_with_no_fold_and_wraps() -> None:
    items = [win("w1", "a"), win("w2", "b", active=True), win("w3", "c")]
    rig = Rig(items, Group="NONE")
    rig.wheel(1, 10.0, entry="w2")
    rig.wheel(-1, 10.01, entry="w2")  # inside 150 ms: not folded, as before
    assert rig.activated == ["w3", "w1"]
    items[1].active, items[2].active = False, True
    rig.refresh()
    rig.wheel(1, 11.0, entry="w3")
    assert rig.activated[-1] == "w1"  # wraps
    items[2].active = False
    rig.refresh()
    rig.wheel(1, 12.0, entry="w1")  # none active: a step down goes to the first
    rig.wheel(-1, 12.0, entry="w1")  # and a step up to the last
    assert rig.activated[-2:] == ["w1", "w3"]


def test_the_row_wheel_obeys_scroll_none_and_does_nothing_in_a_grouped_row() -> None:
    items = [win("w1", "a"), win("w2", "b", active=True)]
    off = Rig(items, Group="NONE", scroll="NONE")
    off.wheel(1, 10.0, entry="w1")
    assert off.activated == []
    grouped = Rig(items, Group="APP")
    grouped.m.row_scroll(Event("scroll", "Tasks@u1", time=10.0, delta=1), 1)
    grouped.wheel(1, 11.0, entry="w1")  # a one-window entry
    assert grouped.activated == []
    for delta in (0, True, float("nan"), None):
        off.m.row_scroll(Event("scroll", "Tasks@u1"), delta)  # type: ignore[arg-type]
    plain = Rig(items, Group="NONE")
    for delta in (0, True, float("nan"), "1", None):
        plain.m.row_scroll(Event("scroll", "Tasks@u1"), delta)  # type: ignore[arg-type]
    assert plain.activated == []
