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


def test_an_icon_set_file_is_parsed_once_until_it_changes(tmp_path: Any) -> None:
    import json

    from tess_shell.files import icons as I

    path = tmp_path / "x.json"
    path.write_text(json.dumps({"prefix": "x", "icons": {"a": {"body": "<path/>"}}}))
    first = I.IconSets([tmp_path]).lookup("x:a")
    second_sets = I.IconSets([tmp_path])  # a scan makes new sets: the parse is kept
    assert second_sets.lookup("x:a") == first
    kept = I._PARSED[str(path)][2][1]
    assert I.IconSets([tmp_path])._load(I._Set(path)).icons is kept
    path.write_text(
        json.dumps({"prefix": "x", "icons": {"b": {"body": "<g/>"}, "a": {"body": "<p/>"}}})
    )
    assert I.IconSets([tmp_path]).lookup("x:b") is not None  # a changed file is read again


def test_a_message_is_one_line_and_a_single_queued_line_is_sent_as_it_is() -> None:
    from tess_shell.modproc import wire

    line = wire.encode({"t": "s", "v": (1, b"x")})
    assert line.endswith(b"\n") and line.count(b"\n") == 1
    assert wire.decode(line)["v"] == (1, b"x")
    assert wire.encode_plain({"t": "s", "v": [1, {"a": None}]}) == b'{"t":"s","v":[1,{"a":null}]}\n'


def test_a_shipped_modules_python_comes_from_the_bytecode_cache_and_a_users_is_always_compiled(
    tmp_path: Any, monkeypatch: Any
) -> None:
    from tess_shell.modules import host as H
    from tests.test_module_host import Rig, use  # noqa: F401

    code = "from tess_shell import Module\nclass Good(Module):\n    pass\n"
    compiled: list[str] = []
    real = compile
    monkeypatch.setattr(
        H, "compile", lambda *a, **k: compiled.append(a[1]) or real(*a, **k), raising=False
    )
    rig = Rig(tmp_path)
    rig.host.is_shipped = lambda path: True  # type: ignore[method-assign]
    for _ in range(2):  # the second load finds the .pyc the first one wrote
        loaded, findings = rig.load("Good", code)
        assert loaded is not None and findings == []
    assert compiled == [] and list((tmp_path / "__pycache__").glob("Good_Module*.pyc"))
    rig.host.is_shipped = lambda path: False  # type: ignore[method-assign]
    loaded, _ = rig.load("Good", code)
    assert loaded is not None and len(compiled) == 1  # a user's file: from the source


def test_a_module_process_does_not_send_a_value_the_shell_already_has_for_a_use() -> None:
    import json
    import mmap
    import socket

    from tess_shell.modproc.child import Child

    a, b = socket.socketpair()
    child = Child(a, mmap.mmap(-1, 4096))
    child._shutdown = True  # the end of the test closes the pipe: that is not the shell leaving
    child.channel.start()
    b.settimeout(2)

    def lines() -> list[dict[str, Any]]:
        import time

        time.sleep(0.2)
        b.setblocking(False)
        try:
            data = b.recv(65536)
        except BlockingIOError:
            data = b""
        b.settimeout(2)
        return [json.loads(x) for x in data.splitlines()]

    try:
        for _ in range(3):
            child.send_value("M@u1", "n", 5)
        child.send_value("M@u1", "n", 6)
        items = ["a"]
        child.send_value("M@u1", "l", items)
        items.append("b")  # changed in place after the send: the same object, a new value
        child.send_value("M@u1", "l", items)
        child.send_value(None, "all", 1)
        child.send_value(None, "all", 1)  # for every use: always sent (a later use needs it)
        got = [(m["u"], m["k"], m["v"]) for m in lines()]
        assert got == [
            ("M@u1", "n", 5), ("M@u1", "n", 6), ("M@u1", "l", ["a"]), ("M@u1", "l", ["a", "b"]),
            (None, "all", 1), (None, "all", 1),
        ]  # fmt: skip
        child._forget_sent("M@u1")  # the use was set again or removed: the shell holds nothing
        child.send_value("M@u1", "n", 6)
        assert [(m["k"], m["v"]) for m in lines()] == [("n", 6)]
    finally:
        child.channel.close("test")
        b.close()


def test_the_store_queue_holds_the_latest_value_of_each_key_in_the_order_of_the_last_send() -> None:
    from tess_shell.model.store import ValueStore

    store = ValueStore()
    store.add_use("M", "M@1")
    store.add_use("M", "M@2")
    for n in range(1000):  # a loop between two turns of the loop
        store.send("M", "M@1", "n", n)
    assert len(store._queue) == 1
    # the writers of one key keep their order: the last send wins for each use
    store.send("M", None, "k", 1)
    store.send("M", "M@1", "k", 2)
    store.send("M", None, "k", 3)
    store.send("M", "M@1", "k", 4)
    changes = {(c.use, c.key) for c in store.flush()}
    assert store.values["M@1"] == {"n": 999, "k": 4} and store.values["M@2"] == {"k": 3}
    assert ("M@1", "n") in changes and ("M@2", "k") in changes and not store._queue


def test_a_very_long_queue_warns_once_and_drops_nothing(monkeypatch: Any) -> None:
    from tess_shell.model import store as S

    warnings: list[str] = []
    monkeypatch.setattr(S.logger, "warning", warnings.append)
    monkeypatch.setattr(S, "QUEUE_WARN", 5)
    store = S.ValueStore()
    store.add_use("M", "M@1")
    for n in range(20):
        store.send("M", "M@1", f"k{n}", n)
    assert len(warnings) == 1 and len(store._queue) == 20
    store.flush()
    assert len(store.values["M@1"]) == 20
