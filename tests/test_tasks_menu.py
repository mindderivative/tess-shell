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
        )
        self.m.state_file = tmp_path / "tesserae-shell" / "tasks.json"
        self.m.name = lambda app: app.title()  # type: ignore[method-assign]
        self.m.icon = lambda app, size: f"icon:{app}"  # type: ignore[method-assign]
        self.m.rows(use, tuple(windows))  # builds the groups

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
    assert rig.items() == ["window:w1", "window:w2", "rule", "unpin", "close"]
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


def test_closing_several_windows_asks_first_and_cancel_goes_back(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    rig = Rig(tmp_path, monkeypatch, [win("w1"), win("w2"), win("w3")])
    rig.m.menu(rig.event(), "w1")
    rig.m.menu_choose(rig.event(), "close")
    assert not [c for c in rig.calls if c[0] == "close"] and rig.popup_open
    shown = [c for c in rig.calls if c[0] == "update"][-1][1]
    assert shown["state"] == "CONFIRM" and "3 windows" in shown["question"]
    rig.m.menu_cancel(rig.event())
    assert [c for c in rig.calls if c[0] == "update"][-1][1]["state"] == "LIST"
    rig.m.menu_choose(rig.event(), "close")
    rig.m.menu_confirm(rig.event())
    assert [c[1] for c in rig.calls if c[0] == "close"] == ["w1", "w2", "w3"]
    rig.m.menu_confirm(rig.event())  # nothing is pending any more
    assert len([c for c in rig.calls if c[0] == "close"]) == 3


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
