"""The launcher's web search provider (Launcher Extras): the engines, the row, and that the address
goes to the opener once, on Enter, and never while typing (a fake opener; nothing is opened)."""

from __future__ import annotations

import ast
from pathlib import Path
from typing import Any

import pytest

from tess_shell.modules import web_search as W
from tests.test_launcher_calculator import A, Ctx, module, type_query

ENGINES = "g=https://duckduckgo.com/?q={q}, w=https://en.wikipedia.org/w/index.php?search={q}"


def test_engines_are_parsed_and_every_bad_pair_names_itself() -> None:
    engines = W.parse_engines(ENGINES)
    assert set(engines) == {"g", "w"} and engines["g"].host == "duckduckgo.com"
    assert W.parse_engines("") == {} and W.parse_engines(None) == {}
    for bad, word in [
        ("g=http://x.org/?q={q}", "not https"),
        ("g=https://x.org/", "{q}"),
        ("g=https://x.org/?q={q}&r={q}", "{q}"),
        ("=https://x.org/{q}", "keyword"),
        ("https://x.org/{q}", "keyword"),
        ("g=https://u:p@x.org/{q}", "user name"),
        ("g=https:///{q}", "no host"),
        ("g=https://x.org/{q}, g=https://y.org/{q}", "twice"),
        ("g=HTTPS://x.org/?q={q}", "not https"),
        ("g=https://x.org/?q={q}\u00e9", "not https"),
        ("g=https://x.org/?q={q}\\evil", "not https"),
        ("g=https://x.org/a b?q={q}", "not https"),
        ("g=https://x.org/\t?q={q}", "not https"),
        ("g=https://{q}.evil.org/", "host, port or user"),
        ("g=https://x.org:{q}/", "host, port or user"),
        ("g=https://{q}@x.org/", "host, port or user"),
        ("g=https://user@x.org/?q={q}", "user name"),
        ("g=ftp://x.org/{q}", "not https"),
        ("g=javascript:alert({q})", "not https"),
        ("a b=https://x.org/{q}", "keyword"),
    ]:
        with pytest.raises(ValueError, match=word):
            W.parse_engines(bad)
    with pytest.raises(ValueError, match="more than"):
        W.parse_engines(",".join(f"k{i}=https://x{i}.org/{{q}}" for i in range(30)))


def test_the_text_is_percent_encoded_and_cannot_change_the_shape_of_the_address() -> None:
    engines = W.parse_engines(ENGINES)
    found = W.match("g cats & dogs/x?=#%", engines)
    assert found is not None
    assert W.url_of(*found) == "https://duckduckgo.com/?q=cats%20%26%20dogs%2Fx%3F%3D%23%25"
    nasty = W.match("g ../../x\u202e@evil.example", engines)
    assert nasty is not None and "evil.example" not in W.url_of(*nasty).split("?q=")[0]
    assert W.url_of(*nasty).startswith("https://duckduckgo.com/?q=")


def test_only_a_keyword_then_text_is_a_search() -> None:
    engines = W.parse_engines(ENGINES)
    for query in (
        "g",
        "g ",
        "x cats",
        "gcats",
        "",
        "G cats",
        " g cats",
        "g \x00",
        "g " + "a" * 201,
    ):
        assert W.match(query, engines) is None
    assert W.match("g  cats ", engines) is not None


def test_the_opener_is_started_with_an_exact_argv_and_no_shell(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[tuple[Any, dict[str, Any]]] = []

    def spy(argv: Any, **kwargs: Any) -> None:
        calls.append((argv, kwargs))

    monkeypatch.setattr(A.subprocess, "Popen", spy)
    A.open_url("https://duckduckgo.com/?q=--help")
    ((argv, kwargs),) = calls
    assert argv == ["xdg-open", "--", "https://duckduckgo.com/?q=--help"]
    assert not kwargs.get("shell") and kwargs["start_new_session"] is True
    tree = ast.parse(Path(W.__file__).read_text())
    imported = {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    assert imported <= {"re"}  # the engine module has no network or process module at all


def test_a_lone_surrogate_in_the_text_cannot_break_the_address() -> None:
    engines = W.parse_engines(ENGINES)
    found = W.match("g bad\ud800text", engines)
    assert found is not None
    url = W.url_of(*found)
    assert url.startswith("https://duckduckgo.com/?q=bad") and url.isascii()


def web_module(**params: Any) -> tuple[Any, Ctx, Any, list[str]]:
    opened: list[str] = []
    params.setdefault("providers", "Applications, Web")
    m, ctx, event = module(web_engines=ENGINES, **params)
    m.opener = opened.append
    m.opener_there = True
    return m, ctx, event, opened


def test_a_search_shows_one_row_and_nothing_is_opened_while_typing() -> None:
    m, ctx, event, opened = web_module()
    try:
        for text in ("g", "g c", "g ca", "g cats"):
            type_query(m, ctx, event, text)
        (row,) = ctx.sent["results"]
        assert row["kind"] == "WEB" and row["name"] == "Search duckduckgo.com for cats"
        assert ctx.sent["mode"] == "WEB" and ctx.sent["selected_id"] == A.WEB_ID
        assert opened == []  # typing makes no request
        type_query(m, ctx, event, "x cats")  # not an engine: the applications
        assert ctx.sent["mode"] == "SEARCH"
    finally:
        m.stop()


def test_enter_opens_the_address_once_clears_the_field_and_hides_the_panel() -> None:
    m, ctx, event, opened = web_module()
    try:
        type_query(m, ctx, event, "g cats & dogs")
        m.launch_selected(event)
        assert ctx.drain(lambda: ctx.hidden == 1)
        assert opened == ["https://duckduckgo.com/?q=cats%20%26%20dogs"]
        assert ctx.sent["query"] == ""
        type_query(m, ctx, event, "w rust")
        m.launch(event, A.WEB_ID)  # a click on the row does the same
        assert ctx.drain(lambda: ctx.hidden == 2) and len(opened) == 2
        assert opened[1].startswith("https://en.wikipedia.org/w/index.php?search=rust")
    finally:
        m.stop()


def test_a_second_enter_while_the_address_is_on_its_way_opens_nothing_more() -> None:
    import threading

    gate = threading.Event()
    m, ctx, event, opened = web_module()

    def slow(url: str) -> None:
        gate.wait(3)
        opened.append(url)

    m.opener = slow
    try:
        type_query(m, ctx, event, "g cats")
        m.launch_selected(event)
        m.launch_selected(event)  # Enter again before the first finished
        m.launch(event, A.WEB_ID)
        gate.set()
        assert ctx.drain(lambda: ctx.hidden >= 1)
        assert len(opened) == 1
        type_query(m, ctx, event, "g dogs")  # and a later search works again
        m.launch_selected(event)
        assert ctx.drain(lambda: len(opened) == 2)
    finally:
        m.stop()


def test_the_address_is_built_on_enter_and_the_engines_are_parsed_once_per_param(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    built: list[str] = []
    parsed: list[str] = []
    real_url, real_parse = W.url_of, W.parse_engines
    monkeypatch.setattr(W, "url_of", lambda e, t: built.append(t) or real_url(e, t))
    monkeypatch.setattr(W, "parse_engines", lambda raw: parsed.append(str(raw)) or real_parse(raw))
    m, ctx, event, opened = web_module()
    try:
        parsed.clear()
        for text in ("g c", "g ca", "g cat", "g cats"):
            type_query(m, ctx, event, text)
        assert built == [] and len(parsed) <= 1  # typing builds no address, parses nothing again
        m.launch_selected(event)
        assert ctx.drain(lambda: len(opened) == 1) and built == ["cats"]
    finally:
        m.stop()


def test_a_failed_open_says_so_and_keeps_the_panel() -> None:
    m, ctx, event, _ = web_module()

    def broken(url: str) -> None:
        raise OSError("no opener")

    m.opener = broken
    try:
        type_query(m, ctx, event, "g cats")
        m.launch_selected(event)
        assert ctx.drain(lambda: ctx.sent.get("message") == "Could not open the web browser")
        assert ctx.hidden == 0
    finally:
        m.stop()


def test_without_the_opener_or_the_provider_there_is_no_row() -> None:
    m, ctx, event, _ = web_module()
    m.opener_there = False
    try:
        type_query(m, ctx, event, "g cats")
        assert ctx.sent["mode"] == "SEARCH" and ctx.sent["results"] == []
    finally:
        m.stop()
    plain, pctx, pevent = module(web_engines=ENGINES)  # Web is not in providers
    try:
        type_query(plain, pctx, pevent, "g cats")
        assert pctx.sent["mode"] == "SEARCH"
    finally:
        plain.stop()


def test_a_bad_engine_is_an_error_at_load_and_web_must_name_an_engine_to_show_a_row() -> None:
    from types import SimpleNamespace

    m = A.Applications()
    base = {"max_results": 8, "icon_size": 24, "providers": "Applications, Web", "calc_digits": 12}
    with pytest.raises(ValueError, match="not https"):
        m.validate_use(SimpleNamespace(params={**base, "web_engines": "g=http://x.org/{q}"}))
    m.validate_use(
        SimpleNamespace(params={**base, "web_engines": ""})
    )  # no engine: no row, no error


def test_the_text_of_a_web_search_or_a_calculation_is_not_logged() -> None:
    m, ctx, event, opened = web_module(providers="Applications, Web, Calculator")
    lines: list[str] = []
    ctx.log.debug = ctx.log.warning = lines.append
    try:
        type_query(m, ctx, event, "g my-secret-topic")
        type_query(m, ctx, event, "=12345*6789")
        type_query(m, ctx, event, "plain words")
        assert not any("secret" in line or "12345" in line for line in lines)
        assert any("plain words" in line for line in lines)  # an ordinary search still is
    finally:
        m.stop()
