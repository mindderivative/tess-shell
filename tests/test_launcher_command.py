"""The launcher's Command provider (Launcher Extras > Command): ``> line`` is split by quoting
alone, found on the path, and started through ``ctx.apps.run`` only on Enter. Nothing here starts
a process."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from tess_shell.services.api import AppInfo
from tests.test_launcher_calculator import A, Event, module, type_query


def command_module(**params: Any) -> tuple[Any, Any, Event, list[list[str]]]:
    params.setdefault("providers", "Applications, Command")
    m, ctx, event = module(**params)
    ran: list[list[str]] = []
    ctx.apps.run = lambda argv: ran.append(list(argv))
    return m, ctx, event, ran


def row(ctx: Any) -> dict[str, Any]:
    (only,) = ctx.sent["results"]
    return only


def test_a_command_row_shows_the_line_and_nothing_is_started_while_typing() -> None:
    m, ctx, event, ran = command_module()
    for text in (">", "> s", "> sh", "> sh -c 'echo hi'"):
        type_query(m, ctx, event, text)
    assert row(ctx)["name"] == "Run: sh -c 'echo hi'"
    assert row(ctx)["kind"] == "COMMAND" and ctx.sent["mode"] == "COMMAND"
    assert ran == []
    assert set(ctx.searches) <= {"", ">"}  # a row shows only itself: no search for the line


def test_enter_starts_the_words_as_written_once_clears_the_field_and_hides_the_panel() -> None:
    m, ctx, event, ran = command_module()
    type_query(m, ctx, event, "> sh -c 'echo $HOME ~ | cat; x'  \"a b\"")
    m.launch_selected(event)
    assert ran == [["sh", "-c", "echo $HOME ~ | cat; x", "a b"]]  # quoting only, no expansion
    assert ctx.sent["query"] == "" and ctx.hidden == 1
    m.launch_selected(event)  # the field is empty now
    assert len(ran) == 1


def test_a_click_on_the_row_starts_it_too() -> None:
    m, ctx, event, ran = command_module()
    type_query(m, ctx, event, "> sh -c true")
    m.launch(event, A.CMD_ID)
    assert ran == [["sh", "-c", "true"]]


def test_a_program_that_is_not_found_says_so_and_enter_does_nothing(tmp_path: Path) -> None:
    m, ctx, event, ran = command_module()
    for text in ("> no-such-program-xyz --x", f"> {tmp_path}/missing", "> ./sh", "> bin/sh"):
        type_query(m, ctx, event, text)
        assert row(ctx)["name"].startswith("Not found: ")
        m.launch_selected(event)
        m.launch(event, A.CMD_ID)
    assert ran == [] and ctx.hidden == 0
    plain = tmp_path / "plain"
    plain.write_text("x")
    type_query(m, ctx, event, f"> {plain}")  # a file that is not executable
    assert row(ctx)["name"].startswith("Not found")
    plain.chmod(0o755)
    m.found.clear()  # the lookup of a program is remembered for a few seconds
    type_query(m, ctx, event, f"> {plain} arg")
    assert row(ctx)["name"] == f"Run: {plain} arg"


@pytest.mark.parametrize(
    "text", [">", ">   ", "> 'unclosed", "> sh\x07", "> " + "a" * 600, "> \u202esh"]
)
def test_a_line_that_is_empty_unclosed_unprintable_or_too_long_has_no_row(text: str) -> None:
    m, ctx, event, ran = command_module()
    type_query(m, ctx, event, text)
    assert ctx.sent["results"] == []
    m.launch_selected(event)
    assert ran == []


def test_without_the_provider_a_leading_arrow_is_an_ordinary_search() -> None:
    m, ctx, event, ran = command_module(providers="Applications")
    type_query(m, ctx, event, "> sh")
    assert ctx.searches[-1] == "> sh" and ran == []


def test_the_command_is_never_logged() -> None:
    m, ctx, event, ran = command_module()
    lines: list[str] = []
    ctx.log.debug = ctx.log.warning = lines.append
    type_query(m, ctx, event, "> sh -c 'secret-token'")
    m.launch_selected(event)
    assert ran and not any("secret-token" in line for line in lines)


def test_typed_character_keys_are_not_logged_but_named_keys_are() -> None:
    m, ctx, event, ran = command_module()
    lines: list[str] = []
    ctx.log.debug = ctx.log.warning = lines.append
    type_query(m, ctx, event, "> sh -c 'zq'")
    for char in "zq-secret":
        m.key(Event("key", "Apps@1", key=char))
    m.key(Event("key", "Apps@1", key="arrow_down"))
    assert not any(c in line for line in lines for c in ("zq", "secret"))
    assert any("key arrow_down" in line for line in lines)


def test_a_key_repeat_right_after_the_command_started_launches_no_application() -> None:
    m, ctx, event, ran = command_module()
    launched: list[Any] = []
    ctx.apps.search = lambda q, n: [AppInfo("first.desktop", "First", "", "", "x", (), False, "/x")]
    ctx.apps.launch = lambda app, **k: launched.append(app)
    type_query(m, ctx, event, "> sh -c true")
    m.launch_selected(event)
    m.launch_selected(event)  # a queued second Enter: the field is empty, the list shows apps
    assert len(ran) == 1 and launched == []
    ran_at = m.states["Apps@1"].ran_at
    m.states["Apps@1"].ran_at = ran_at - 1  # a moment later an Enter starts the first one again
    m.launch_selected(event)
    assert launched == ["first.desktop"]


def test_the_program_lookup_is_remembered_while_typing(monkeypatch: pytest.MonkeyPatch) -> None:
    looked: list[str] = []
    monkeypatch.setattr(A.shutil, "which", lambda p: looked.append(p) or "/bin/" + p)
    m, ctx, event, ran = command_module()
    for text in ("> sh", "> sh -", "> sh -c", "> sh -c x"):
        type_query(m, ctx, event, text)
    assert [p for p in looked if p != "xdg-open"] == ["sh"]
