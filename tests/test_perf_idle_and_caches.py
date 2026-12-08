"""Work that must not repeat or pile up: the layout listener of an attached Panel, the shipped
Popups, the tick subscriptions of a module that arms and cancels."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

from tess_shell.binder.build import View
from tess_shell.modules.context import ModuleContext
from tess_shell.modules.ticks import TimeSource
from tess_shell.schema import default_popups as DP
from tess_shell.surfaces.manager import SurfaceManager


class Node:
    def __init__(self) -> None:
        self.listeners: list[Any] = []

    def on(self, event: str, fn: Any) -> None:
        self.listeners.append((event, fn))


def test_a_rebuild_that_keeps_the_node_does_not_add_another_layout_listener() -> None:
    node = Node()
    view = SimpleNamespace(nodes={"S.M.B.Clock/Root": node}, layout_watched={})
    planned = SimpleNamespace(
        group="Cal", expanded=SimpleNamespace(targets={"Clock": "S.M.B.Clock/Root"})
    )
    manager = SimpleNamespace(_relayout_attached=lambda g: None)
    for _ in range(5):  # every rebuild, apply and open runs it
        SurfaceManager._watch_targets(manager, view, planned)  # type: ignore[arg-type]
    assert [e for e, _ in node.listeners] == ["layout"]
    fresh = Node()  # a node made again under the same id is a new node: it gets its own
    view.nodes["S.M.B.Clock/Root"] = fresh
    SurfaceManager._watch_targets(manager, view, planned)  # type: ignore[arg-type]
    assert [e for e, _ in fresh.listeners] == ["layout"]
    assert View.__dataclass_fields__["layout_watched"] is not None


def test_the_shipped_popups_are_read_once_per_set_of_module_definitions(
    monkeypatch: Any,
) -> None:
    calls: list[int] = []
    real = DP.read_default_popups
    monkeypatch.setattr(DP, "read_default_popups", lambda m: calls.append(1) or real(m))
    DP._last = None
    modules: dict[str, Any] = {}
    first = DP.default_popups(modules)
    assert DP.default_popups(modules) is first and len(calls) == 1
    DP.default_popups({})  # another mapping (a new scan) is read again
    assert len(calls) == 2


def test_a_module_that_arms_and_cancels_ticks_leaves_no_dead_subscriptions() -> None:
    ctx = ModuleContext("Stopwatch", "u", {}, {}, lambda *a: None, TimeSource())
    for _ in range(50):
        ctx.on_tick("second", lambda: None).cancel()
    live = ctx.on_tick("second", lambda: None)
    assert len(ctx._subscriptions) <= 2 and live in ctx._subscriptions


def test_a_progress_value_does_not_walk_the_whole_tree_but_a_checked_flag_does(
    monkeypatch: Any,
) -> None:
    from tests.widgets_live import running

    driver = (
        "Module { FlexBox { Children { ProgressBar { Name: P, Value: <| v |> } "
        "Checkbox { Name: C, Checked: <| c |> } } } }"
    )
    code = (
        "from tess_shell import Module\nclass Driver(Module):\n    def start(self):\n"
        "        self.ctx.send('v', 0)\n        self.ctx.send('c', False)\n"
    )
    with running("Driver { }", driver=driver, driver_py=code) as w:
        walks: list[int] = []
        real = View._sync

        def counted(self: View, entries: Any, *a: Any, **kw: Any) -> None:
            if entries is self.entries:  # the call that starts at the top
                walks.append(1)
            real(self, entries, *a, **kw)

        monkeypatch.setattr(View, "_sync", counted)
        for n in (10, 20, 30):
            w.send("v", n)
            w.advance(16)
        assert w.of_use("ProgressBar", "Root").get("value") == 30
        assert walks == []  # a value reaches its control, not the tree
        w.send("c", True)
        w.advance(16)
        assert walks, "a checked flag reaches the blocks below it: the tree is walked"
