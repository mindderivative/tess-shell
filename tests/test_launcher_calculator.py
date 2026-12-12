"""The launcher's calculator provider (Launcher Extras): the parser, and the Applications module
with ``providers: "Applications, Calculator"`` on a stub context (nothing is started)."""

from __future__ import annotations

import ast
import importlib.util
import threading
import time
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any

import pytest

from tess_shell.module import Event
from tess_shell.modules import calculator as C
from tests.widgets_live import SHIPPED


@pytest.mark.parametrize(
    ("text", "shown"),
    [
        ("2*(3+4)", "14"), ("1+2*3", "7"), ("(1+2)*3", "9"), ("-2^2", "-4"), ("2^3^2", "512"),
        ("10%3", "1"), ("7/2", "3.5"), ("0.1+0.2", "0.3"), ("sqrt(16)+abs(-3)", "7"),
        ("min(3,1,2)", "1"), ("max(3, 1, 2)", "3"), ("round(2.6)", "3"), ("floor(2.9)", "2"),
        ("ceil(2.1)", "3"), ("pi", "3.14159265359"), ("2*PI", "6.28318530718"), ("- -3", "3"),
        ("1/3", "0.333333333333"), (" 12 ", "12"), (".5+.5", "1"),
    ],
)  # fmt: skip
def test_expressions_have_their_value(text: str, shown: str) -> None:
    result = C.evaluate(text)
    assert result.value is not None and C.show(result.value) == shown


@pytest.mark.parametrize("text", ["2/0", "1%0", "sqrt(-1)", "10^10000000", "2^-100000"])
def test_an_expression_with_no_number_is_a_result_with_no_value(text: str) -> None:
    assert C.evaluate(text).value is None


@pytest.mark.parametrize(
    "text",
    [
        "", "   ", "(", "(((", "2 3", "1,5", "2+", "*3", "foo", "foo(1)", "sqrt()", "sqrt(1,2)",
        "__import__('os')", "open('x')", "[1]", "1;2", "a.b", "2**3", "x=1", "pi(2)",
        "1" * 201, "(" * 50 + "1" + ")" * 50, "min(" + ",".join("1" for _ in range(40)) + ")",
    ],
)  # fmt: skip
def test_text_that_is_not_an_expression_is_refused(text: str) -> None:
    with pytest.raises(C.CalcError):
        C.evaluate(text)


def test_digits_are_held_and_a_negative_zero_is_zero() -> None:
    assert C.show(1 / 3, 6) == "0.333333" and C.show(1 / 3, 99) == C.show(1 / 3, 15)
    assert C.show(-0.0) == "0" and C.show(1e20) == "1e+20" and C.show(100.0) == "100"


def test_the_calculator_never_runs_the_text_as_code() -> None:
    tree = ast.parse(Path(C.__file__).read_text())
    called = {
        n.func.id
        for n in ast.walk(tree)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
    }
    imported = {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    assert not called & {"eval", "exec", "compile", "__import__", "getattr", "open"}
    assert imported <= {"math", "re"}


# -- the module -----------------------------------------------------------------------------------


def load() -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "shipped_applications_calc", SHIPPED / "Applications" / "Applications_Module.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


A = load()


class Ctx:
    def __init__(self, params: dict[str, Any], clipboard: Any) -> None:
        self.use = SimpleNamespace(key="Apps@1", params=params)
        self.uses = {"Apps@1": self.use}
        self.sent: dict[str, Any] = {}
        self.said: list[str] = []
        self.hidden = 0
        self.queue: list[Any] = []
        self.lock = threading.Lock()
        self.searches: list[str] = []
        self.clipboard = clipboard
        self.apps = SimpleNamespace(
            ready=True,
            search=lambda q, n: self.searches.append(q) or [],
            refresh=lambda: None,
            get=lambda entry: None,
            on_changed=lambda cb: SimpleNamespace(cancel=lambda: None),
        )
        self.surface = SimpleNamespace(
            hide=lambda use=None: setattr(self, "hidden", self.hidden + 1),
            on_shown=lambda cb: SimpleNamespace(cancel=lambda: None),
            focus=lambda *a, **k: None,
        )
        self.icons = SimpleNamespace(
            on_theme_changed=lambda cb: SimpleNamespace(cancel=lambda: None),
            app_icon=lambda app, size: "x",
        )
        self.log = SimpleNamespace(debug=lambda m: None, warning=lambda m: None)

    def send(self, key: str, value: Any, use: Any = None) -> None:
        self.sent[key] = value

    def call_soon(self, fn: Any) -> None:
        with self.lock:
            self.queue.append(fn)

    def drain(self, until: Any = None, seconds: float = 3.0) -> bool:
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            with self.lock:
                todo, self.queue = self.queue, []
            for fn in todo:
                fn()
            if until is None or until():
                return True
            time.sleep(0.01)
        return False

    def announce(self, text: str, *, politeness: str = "polite", use: Any = None) -> None:
        self.said.append(text)

    def on_tick(self, unit: str, fn: Any) -> Any:
        return SimpleNamespace(cancel=lambda: None)


class Clip:
    def __init__(self, available: bool = True, ok: bool = True) -> None:
        self.available, self.ok, self.reason = available, ok, "no clipboard"
        self.written: list[str] = []

    def write_text(self, text: str) -> bool:
        self.written.append(text)
        return self.ok


def module(clip: Clip | None = None, **params: Any) -> tuple[Any, Ctx, Event]:
    params.setdefault("providers", "Applications, Calculator")
    ctx = Ctx(params, clip or Clip())
    m = A.Applications()
    m.ctx = ctx
    m.start()
    return m, ctx, Event("click", "Apps@1")


def type_query(m: Any, ctx: Ctx, event: Event, text: str) -> None:
    m.search(event, text)
    ctx.drain()


def test_the_providers_param_names_only_built_ones() -> None:
    assert A.providers_of("Applications, Calculator") == ["Applications", "Calculator"]
    assert A.providers_of("") == ["Applications"]
    with pytest.raises(ValueError, match="not built yet"):
        A.providers_of("Applications, Command")
    with pytest.raises(ValueError, match="unknown provider"):
        A.providers_of("Telepathy")
    m = A.Applications()
    use = SimpleNamespace(
        params={"max_results": 8, "icon_size": 24, "providers": "Applications", "calc_digits": 4}
    )
    with pytest.raises(ValueError, match="calc_digits"):
        m.validate_use(use)


def test_a_query_with_equals_shows_one_row_with_the_result_and_mode_calc() -> None:
    m, ctx, event = module()
    try:
        type_query(m, ctx, event, "=2*(3+4)")
        (row,) = ctx.sent["results"]
        assert (row["name"], row["comment"], row["kind"]) == ("14", "2*(3+4)", "CALC")
        assert ctx.sent["mode"] == "CALC" and ctx.sent["selected_id"] == A.CALC_ID
        assert ctx.sent["has_results"] is True and ctx.sent["message"] == ""
        assert "=2*(3+4)" not in ctx.searches  # the applications are not searched for it
        type_query(m, ctx, event, "fire")
        assert ctx.sent["mode"] == "SEARCH" and ctx.searches[-1] == "fire"
    finally:
        m.stop()


def test_with_the_default_providers_equals_is_an_ordinary_query() -> None:
    m, ctx, event = module(providers="Applications")
    try:
        type_query(m, ctx, event, "=2+2")
        assert ctx.sent["mode"] == "SEARCH" and ctx.searches[-1] == "=2+2"
    finally:
        m.stop()


def test_no_number_is_not_a_number_and_enter_copies_nothing() -> None:
    clip = Clip()
    m, ctx, event = module(clip)
    try:
        type_query(m, ctx, event, "=2/0")
        assert ctx.sent["results"][0]["name"] == "Not a number"
        m.launch_selected(event)
        ctx.drain()
        assert clip.written == [] and ctx.hidden == 0
    finally:
        m.stop()


def test_text_that_is_not_an_expression_has_no_row() -> None:
    m, ctx, event = module()
    try:
        type_query(m, ctx, event, "=__import__('os')")
        assert ctx.sent["results"] == [] and ctx.sent["has_results"] is False
        assert ctx.sent["message"] == "No results" and ctx.sent["mode"] == "SEARCH"
    finally:
        m.stop()


def test_enter_copies_the_result_as_text_clears_the_field_and_hides_the_panel() -> None:
    clip = Clip()
    m, ctx, event = module(clip)
    try:
        type_query(m, ctx, event, "=2*(3+4)")
        m.launch_selected(event)
        assert ctx.drain(lambda: ctx.hidden == 1)
        assert clip.written == ["14"] and ctx.sent["query"] == ""
        type_query(m, ctx, event, "=1/4")
        m.launch(event, A.CALC_ID)  # a click on the row does the same
        assert ctx.drain(lambda: ctx.hidden == 2) and clip.written == ["14", "0.25"]
    finally:
        m.stop()


def test_a_missing_clipboard_or_a_refused_write_says_so_and_keeps_the_panel() -> None:
    for clip in (Clip(available=False), Clip(ok=False)):
        m, ctx, event = module(clip)
        try:
            type_query(m, ctx, event, "=1+1")
            m.launch_selected(event)
            assert ctx.drain(lambda c=ctx: c.sent.get("message") == "Could not copy the result")
            assert ctx.hidden == 0
        finally:
            m.stop()


def test_calc_digits_limit_the_shown_result() -> None:
    m, ctx, event = module(calc_digits=6)
    try:
        type_query(m, ctx, event, "=1/3")
        assert ctx.sent["results"][0]["name"] == "0.333333"
    finally:
        m.stop()


# -- the Pinned provider --------------------------------------------------------------------------


def apps_module(
    params: dict[str, Any], installed: list[str], ranked: list[str]
) -> tuple[Any, Ctx, Event]:
    """The module over an index of ``installed`` applications, ``ranked`` being the order the
    index gives an empty query."""
    infos = {
        i: SimpleNamespace(id=i, name=i.title(), generic_name="", comment="") for i in installed
    }
    m, ctx, event = module(**params)
    log: list[str] = []
    ctx.log = SimpleNamespace(debug=log.append, warning=lambda m: None)
    ctx.debug_log = log  # type: ignore[attr-defined]
    ctx.apps.search = lambda q, n: [infos[r] for r in ranked][:n]
    ctx.apps.get = lambda entry: infos.get(entry.removesuffix(".desktop"))
    return m, ctx, event


def test_pinned_apps_come_first_on_an_empty_query_in_the_users_order() -> None:
    m, ctx, event = apps_module(
        {"providers": "Applications, Pinned", "pinned": "kate.desktop, firefox, ghost, kate"},
        ["a", "b", "firefox", "kate"],
        ["a", "b", "firefox", "kate"],
    )
    try:
        type_query(m, ctx, event, "")
        assert [r["id"] for r in ctx.sent["results"]] == ["kate", "firefox", "a", "b"]
        assert any("ghost matches no application" in line for line in ctx.debug_log)  # type: ignore[attr-defined]
        type_query(m, ctx, event, "a")  # a query: the index's own ranking, no pins first
        assert [r["id"] for r in ctx.sent["results"]][0] == "a"
    finally:
        m.stop()


def test_the_pinned_list_is_cut_to_the_rows_shown_and_off_by_default() -> None:
    m, ctx, event = apps_module(
        {"providers": "Applications, Pinned", "pinned": "d, c", "max_results": 3},
        ["a", "b", "c", "d"],
        ["a", "b", "c", "d"],
    )
    try:
        type_query(m, ctx, event, "")
        assert [r["id"] for r in ctx.sent["results"]] == ["d", "c", "a"]
    finally:
        m.stop()
    plain, pctx, pevent = apps_module({"pinned": "d"}, ["a", "d"], ["a", "d"])
    try:
        type_query(plain, pctx, pevent, "")
        assert [r["id"] for r in pctx.sent["results"]] == ["a", "d"]  # no provider: as built
    finally:
        plain.stop()


def test_bad_pinned_ids_are_never_looked_up() -> None:
    assert A.pinned_of("a, b.desktop, rm -rf /, $(x), a/b, , a") == ["a", "b.desktop"]
    assert len(A.pinned_of(",".join(f"app{i}" for i in range(50)))) == A.PINNED_MAX
    m, ctx, event = apps_module(
        {"providers": "Applications, Pinned", "pinned": "../../etc/passwd, ok"},
        ["ok", "z"],
        ["z", "ok"],
    )
    looked: list[str] = []
    real = ctx.apps.get
    ctx.apps.get = lambda entry: looked.append(entry) or real(entry)
    try:
        type_query(m, ctx, event, "")
        assert set(looked) == {"ok"} and [r["id"] for r in ctx.sent["results"]] == ["ok", "z"]
    finally:
        m.stop()
