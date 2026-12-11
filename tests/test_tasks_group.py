"""Tasks parity, grouping by application (Tasks Parity): one entry for the windows of one
application, its count and states, and a press that shows the windows one after the other."""

from __future__ import annotations

import importlib.util
from types import ModuleType, SimpleNamespace
from typing import Any

import pytest

from tess_shell.module import Event
from tests.widgets_live import SHIPPED


def load() -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "shipped_tasks_group", SHIPPED / "Tasks" / "Tasks_Module.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


T = load()


def window(id: str, app: str, **flags: Any) -> Any:
    base = {
        "id": id, "title": f"title {id}", "app": app, "output": "M", "desktops": (),
        "active": False, "minimized": False, "attention": False,
    }  # fmt: skip
    base.update(flags)
    return SimpleNamespace(**base)


class Windows:
    def __init__(self, items: list[Any]) -> None:
        self.items = items
        self.activated: list[str] = []
        self.minimized: list[str] = []
        self.closed: list[str] = []

    def list(self) -> tuple[Any, ...]:
        return tuple(self.items)

    def activate(self, id: str) -> None:
        self.activated.append(id)

    def minimize(self, id: str) -> None:
        self.minimized.append(id)

    def close_window(self, id: str) -> None:
        self.closed.append(id)


def tasks(items: list[Any], **params: Any) -> tuple[Any, Any, Windows]:
    instance = T.Tasks()
    windows = Windows(items)
    use = SimpleNamespace(
        key="Tasks@u1", monitor="M", params={"monitor": "ALL", "desktop": "ALL", **params}
    )
    instance.ctx = SimpleNamespace(  # type: ignore[assignment]
        windows=windows, uses={"Tasks@u1": use}, announce=lambda *a, **k: None
    )
    instance.name = lambda app: app.title()  # type: ignore[method-assign]
    instance.icon = lambda app, size: f"icon:{app}"  # type: ignore[method-assign]
    return instance, use, windows


ITEMS = [
    window("a1", "firefox"),
    window("k1", "kate"),
    window("a2", "firefox", active=True, attention=True),
    window("x1", ""),
    window("x2", ""),
]


def test_group_none_is_one_button_per_window_as_before() -> None:
    instance, use, _ = tasks(ITEMS, Group="NONE")
    rows = instance.rows(use, tuple(ITEMS))
    assert [r["id"] for r in rows] == ["a1", "k1", "a2", "x1", "x2"]
    assert all(r["count"] == 1 for r in rows)


def test_group_app_joins_the_windows_of_an_application_and_keeps_the_ones_with_no_app_apart() -> (
    None
):
    instance, use, _ = tasks(ITEMS, Group="APP")
    rows = instance.rows(use, tuple(ITEMS))
    assert [(r["id"], r["count"]) for r in rows] == [("a1", 2), ("k1", 1), ("x1", 1), ("x2", 1)]
    entry = rows[0]
    assert entry["title"] == "Firefox" and entry["active"] and entry["attention"]
    assert entry["minimized"] is False
    assert entry["label"] == "Firefox, 2 windows, active, wants attention"
    assert rows[1]["title"] == "title k1"  # a single window keeps its own title


def test_a_group_is_minimized_only_when_every_window_is() -> None:
    items = [window("a", "app", minimized=True), window("b", "app", minimized=True)]
    instance, use, _ = tasks(items, Group="APP")
    (entry,) = instance.rows(use, tuple(items))
    assert entry["minimized"] is True and "minimized" in entry["label"]


def test_presses_on_a_group_walk_its_windows_round() -> None:
    items = [window("a", "app"), window("b", "app"), window("c", "app")]
    instance, use, windows = tasks(items, Group="APP")
    instance.rows(use, tuple(items))
    event = Event("click", "Tasks@u1")
    instance.activate(event, "a")  # none active: the first
    assert windows.activated == ["a"]
    items[0].active = True
    instance.activate(event, "a")  # the first is active: the next
    items[0].active, items[1].active = False, True
    instance.activate(event, "a")
    items[1].active, items[2].active = False, True
    instance.activate(event, "a")  # round the end
    assert windows.activated == ["a", "b", "c", "a"] and windows.minimized == []


def test_a_single_window_still_minimizes_when_active_and_a_group_is_never_closed_by_one_click() -> (
    None
):
    items = [window("a", "app", active=True), window("b", "other"), window("c", "other")]
    instance, use, windows = tasks(items, Group="APP")
    instance.rows(use, tuple(items))
    event = Event("click", "Tasks@u1")
    instance.activate(event, "a")
    assert windows.minimized == ["a"]
    instance.close(event, "b")  # a group of two: closing all needs a question (not built)
    assert windows.closed == []
    instance.close(event, "a")
    assert windows.closed == ["a"]


def test_group_must_be_none_or_app() -> None:
    instance, use, _ = tasks([], Group="TREE")
    with pytest.raises(ValueError, match="Group"):
        instance.validate_use(use)
