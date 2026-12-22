"""The menu of a Tasks button (Tasks Parity > Context menu): what it lists for a window, a group
and a pinned launcher, that it acts only on its own rows (checked again at the choice), the
question before several windows close, and the keys that open it."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from tess_shell.module import Event
from tests.widgets_live import SHIPPED

spec = importlib.util.spec_from_file_location(
    "shipped_tasks_menu", SHIPPED / "Tasks" / "Tasks_Module.py"
)
assert spec is not None and spec.loader is not None
T = importlib.util.module_from_spec(spec)
spec.loader.exec_module(T)


def win(wid: str, app: str = "firefox", title: str = "T") -> Any:
    return SimpleNamespace(
        id=wid, app=app, title=title, active=False, minimized=False, attention=False,
        output="M", desktops=(),
    )  # fmt: skip


class Rig:
    def __init__(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, windows: list[Any], pinned: str = ""
    ) -> None:
        monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
        self.windows = windows
        self.calls: list[tuple[Any, ...]] = []
        self.popup_open = False
        self.said: list[str] = []
        self.launched: list[str] = []
        self.ticks: list[Any] = []
        self.m = T.Tasks()
        use = SimpleNamespace(
            key="Tasks@u1",
            monitor="M",
            params={
                "Pinned": pinned,
                "icon_size": 18,
                "Group": "APP",
                "monitor": "ALL",
                "desktop": "ALL",
            },
        )
        self.use = use

        def popup(name: str, data: Any = None, use: Any = None, anchor: Any = None) -> None:
            self.calls.append(("popup", name, data, anchor))
            self.popup_open = True

        def close_popup(name: Any = None) -> None:
            self.calls.append(("close_popup",))
            self.popup_open = False

        self.m.ctx = SimpleNamespace(  # type: ignore[assignment]
            apps=SimpleNamespace(
                ready=True,
                get=lambda a: object() if a != "ghost" else None,
                launch=lambda app, **k: self.launched.append(app),
                on_changed=lambda cb: SimpleNamespace(cancel=lambda: None),
            ),
            uses={"Tasks@u1": use},
            windows=SimpleNamespace(
                list=lambda: tuple(self.windows),
                activate=lambda i: self.calls.append(("activate", i)),
                close_window=lambda i: self.calls.append(("close", i)),
                close_windows=lambda ids: self.calls.append(("close_many", list(ids))),
                minimize=lambda i: None,
                ready=True,
                available=True,
            ),
            log=SimpleNamespace(warning=lambda t: None),
            announce=lambda text, politeness="polite", use=None: self.said.append(text),
            popup=popup,
            close_popup=close_popup,
            is_popup_open=lambda name: self.popup_open,
            update_popup=lambda name, data: self.calls.append(("update", data)) or True,
            send=lambda *a, **k: None,
            call_soon=lambda f: f(),
            on_tick=self.on_tick,
        )
        self.m.state_file = tmp_path / "tesserae-shell" / "tasks.json"
        self.m.name = lambda app: app.title()  # type: ignore[method-assign]
        self.m.icon = lambda app, size: f"icon:{app}"  # type: ignore[method-assign]
        self.m.rows(use, tuple(windows))  # builds the groups

    def on_tick(self, unit: str, fn: Any) -> Any:
        self.ticks.append(fn)
        return SimpleNamespace(cancel=lambda: self.ticks.remove(fn) if fn in self.ticks else None)

    def event(self, **k: Any) -> Event:
        return Event("click", "Tasks@u1", rect=(10.0, 0.0, 20.0, 30.0), **k)

    def items(self) -> list[str]:
        popup = next(c for c in self.calls if c[0] == "popup")
        return [i["id"] for i in popup[2]["items"]]


def test_a_single_window_menu_has_pin_and_close(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    rig = Rig(tmp_path, monkeypatch, [win("w1")])
    rig.m.menu(rig.event(), "w1")
    assert rig.items() == ["pin", "close"]
    assert rig.calls[0][1] == "Tasks_Menu_Popup" and rig.calls[0][3] == (10.0, 0.0, 20.0, 30.0)
    rig.m.menu_choose(rig.event(), "close")
    assert ("close", "w1") in rig.calls and rig.popup_open is False


def test_a_group_lists_its_windows_and_a_choice_activates_only_a_listed_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    rig = Rig(tmp_path, monkeypatch, [win("w1", title="one"), win("w2", title="two")], "firefox")
    rig.m.menu(rig.event(), "w1")
    assert rig.items() == ["window:w1", "window:w2", "rule", "unpin", "close_all"]
    rig.m.menu_choose(rig.event(), "window:w9")  # not a row of this menu
    rig.m.menu_choose(rig.event(), "start")  # not a row either
    assert not [c for c in rig.calls if c[0] in ("activate", "close")]
    rig.m.menu_choose(rig.event(), "window:w2")
    assert ("activate", "w2") in rig.calls and rig.popup_open is False


def test_a_window_that_is_gone_when_chosen_is_skipped(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    rig = Rig(tmp_path, monkeypatch, [win("w1"), win("w2")])
    rig.m.menu(rig.event(), "w1")
    rig.windows[:] = [win("w1")]
    rig.m.menu_choose(rig.event(), "window:w2")
    assert not [c for c in rig.calls if c[0] == "activate"]


def test_closing_several_windows_asks_first_and_cancel_closes_the_menu_and_sends_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    rig = Rig(tmp_path, monkeypatch, [win("w1"), win("w2"), win("w3")])
    rig.m.menu(rig.event(), "w1")
    assert rig.items()[-1] == "close_all"
    rig.m.menu_choose(rig.event(), "close_all")
    assert not [c for c in rig.calls if c[0] in ("close", "close_many")] and rig.popup_open
    shown = [c for c in rig.calls if c[0] == "update"][-1][1]
    assert shown["state"] == "CONFIRM" and shown["question"] == "Close 3 windows of Firefox?"
    rig.m.menu_cancel(rig.event())
    assert rig.popup_open is False and rig.m.menu_state is None
    assert not [c for c in rig.calls if c[0] in ("close", "close_many")]
    rig.m.menu_confirm(rig.event())  # nothing is pending any more
    assert not [c for c in rig.calls if c[0] in ("close", "close_many")]


def test_confirming_sends_one_script_with_exactly_the_counted_windows_and_no_title(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    secret = "SECRET-TITLE"
    rig = Rig(
        tmp_path, monkeypatch,
        [win("w1", title=secret), win("w2", title=secret), win("w3", title=secret)],
    )  # fmt: skip
    rig.m.menu(rig.event(), "w1")
    rig.m.menu_choose(rig.event(), "close_all")
    # w3 closes by itself and a new window opens between the question and the answer
    rig.windows[:] = [win("w1", title=secret), win("w2", title=secret), win("w9", title=secret)]
    rig.m.rows(rig.use, tuple(rig.windows))  # the entry now holds w9 too
    rig.m.menu_confirm(rig.event())
    sent = [c for c in rig.calls if c[0] in ("close", "close_many")]
    assert sent == [("close_many", ["w1", "w2"])]  # counted and still open; never w9
    asked = [c[1] for c in rig.calls if c[0] == "update"]
    assert asked and all(secret not in f"{d['question']}{d['confirm_text']}" for d in asked)
    assert all(secret not in text for text in rig.said)


def test_the_result_of_a_group_close_is_said_once_with_the_count_and_never_a_title(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    rig = Rig(
        tmp_path, monkeypatch, [win("w1", title="Draft"), win("w2", title="Draft"), win("w3")]
    )
    rig.m.menu(rig.event(), "w1")
    rig.m.menu_choose(rig.event(), "close_all")
    rig.m.menu_confirm(rig.event())
    (tick,) = rig.ticks
    tick()  # all three still open and the settle time has not passed: nothing yet
    assert not [t for t in rig.said if "asked to close" in t]
    rig.windows[:] = [win("w2", title="Draft")]  # two closed, one asked to save and stays
    rig.m.closing["at"] -= 10  # type: ignore[index]  # the settle time has passed
    tick()
    assert rig.said[-1] == "3 windows asked to close; 1 is still open"
    assert rig.ticks == [] and rig.m.closing is None
    assert all("Draft" not in t for t in rig.said)


def test_a_group_close_that_worked_says_how_many_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    rig = Rig(tmp_path, monkeypatch, [win("w1"), win("w2")])
    rig.m.menu(rig.event(), "w1")
    rig.m.menu_choose(rig.event(), "close_all")
    rig.m.menu_confirm(rig.event())
    rig.windows[:] = []
    rig.ticks[0]()
    assert rig.said[-1] == "2 windows closed"


def test_a_pinned_launcher_menu_starts_or_unpins_and_only_for_a_pinned_id(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    rig = Rig(tmp_path, monkeypatch, [], "firefox, ghost")
    rig.m.menu(rig.event(), "kate", pinned=True)  # not on the list
    assert not rig.calls
    rig.m.menu(rig.event(), "firefox", pinned=True)
    assert rig.items() == ["start", "move_right", "unpin"]
    rig.m.menu_choose(rig.event(), "start")
    assert rig.launched == ["firefox"]
    rig.calls.clear()
    rig.m.menu(rig.event(), "ghost", pinned=True)  # not installed: no Start row
    assert rig.items() == ["move_left", "unpin"]
    rig.m.menu_choose(rig.event(), "unpin")
    assert rig.m.pinned_ids(rig.use) == ["firefox"]


def test_pin_from_the_menu_saves_the_pin_and_a_second_secondary_click_closes_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    rig = Rig(tmp_path, monkeypatch, [win("w1")])
    rig.m.menu(rig.event(), "w1")
    rig.m.menu(rig.event(), "w1")  # open: this one closes it
    assert rig.popup_open is False and rig.m.menu_state is None
    rig.m.menu(rig.event(), "w1")
    rig.m.menu_choose(rig.event(), "pin")
    assert rig.m.pinned_ids(rig.use) == ["firefox"]
    assert (tmp_path / "tesserae-shell" / "tasks.json").exists()


def test_the_menu_key_and_shift_f10_open_it_and_other_keys_do_not(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    rig = Rig(tmp_path, monkeypatch, [win("w1")])
    rig.m.key(rig.event(key="a"), "w1")
    rig.m.key(rig.event(key="f10"), "w1")
    assert not rig.calls
    rig.m.key(rig.event(key="f10", shift=True), "w1")
    assert rig.popup_open
    rig.m.menu_close()
    rig.m.key(rig.event(key="context_menu"), "w1")
    assert rig.popup_open
