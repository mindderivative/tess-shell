"""Dmenu mode (IPC and CLI > Dmenu): the Applications module shows a caller's lines, the shell's
command waits for the answer, and the client checks the limits. Nothing is started."""

from __future__ import annotations

import io
from types import SimpleNamespace
from typing import Any

import pytest

from tess_shell.client import DMENU_LINES, DMENU_WIDTH, Failure, read_dmenu_lines
from tess_shell.commands import CommandError, check_dmenu_lines
from tess_shell.module import Event
from tests.test_launcher_calculator import module, type_query

LINES = ["Shutdown now", "Reboot", "Suspend to RAM", "Log out"]


def opened(prompt: str = "Power") -> tuple[Any, Any, Event, list[Any], list[str]]:
    m, ctx, event = module()
    logged: list[str] = []
    ctx.log = SimpleNamespace(debug=logged.append, warning=logged.append)
    answers: list[Any] = []
    assert m.dmenu_open("Apps@1", list(LINES), prompt, answers.append)
    ctx.drain()
    return m, ctx, event, answers, logged


def test_the_lines_replace_the_applications_and_the_prompt_is_the_hint() -> None:
    m, ctx, event, _, _ = opened("Power")
    try:
        assert ctx.sent["mode"] == "DMENU" and ctx.sent["prompt"] == "Power"
        assert [r["name"] for r in ctx.sent["results"]] == LINES
        assert {r["kind"] for r in ctx.sent["results"]} == {"LINE"}
        type_query(m, ctx, event, "r")  # start of a word ranks before the middle of one
        assert [r["name"] for r in ctx.sent["results"]] == ["Reboot", "Suspend to RAM"]
        assert "r" not in ctx.searches  # the applications were not asked
    finally:
        m.stop()


def test_enter_answers_with_the_line_and_hides_the_panel() -> None:
    m, ctx, event, answers, _ = opened()
    try:
        type_query(m, ctx, event, "log")
        m.launch_selected(event)
        ctx.drain()
        assert answers == ["Log out"] and ctx.hidden == 1
        assert ctx.sent["mode"] == "SEARCH"  # the applications are back
    finally:
        m.stop()


def test_escape_answers_with_nothing_even_with_text_typed() -> None:
    m, ctx, event, answers, _ = opened()
    try:
        type_query(m, ctx, event, "re")
        m.key(Event("key", "Apps@1", key="escape"))
        ctx.drain()
        assert answers == [None] and ctx.hidden == 1
    finally:
        m.stop()


def test_a_second_session_is_refused_and_ending_one_does_not_answer() -> None:
    m, ctx, _, answers, _ = opened()
    try:
        assert not m.dmenu_open("Apps@1", ["x"], "", answers.append)
        m.dmenu_end("Apps@1")
        ctx.drain()
        assert answers == [] and ctx.sent["mode"] == "SEARCH"
        assert m.dmenu_open("Apps@1", ["x"], "", answers.append)
    finally:
        m.stop()


def test_no_line_and_no_query_is_logged() -> None:
    m, ctx, event, _, logged = opened()
    try:
        type_query(m, ctx, event, "shutdown")
        m.launch_selected(event)
        ctx.drain()
        assert not [m for m in logged if "hutdown" in m or "Reboot" in m]
    finally:
        m.stop()


def test_the_shell_checks_the_limits_too() -> None:
    assert check_dmenu_lines(["a"]) == ["a"]
    for bad in ([], ["a"] * 2001, ["x" * 201], ["a\0b"], [1], "text"):
        with pytest.raises(CommandError) as info:
            check_dmenu_lines(bad)
        assert info.value.name == "BadArguments"


def test_the_client_reads_lines_and_refuses_bad_input_before_showing_anything() -> None:
    assert read_dmenu_lines(io.StringIO("a\nb\r\n\nc\n")) == ["a", "b", "", "c"]
    assert read_dmenu_lines(io.StringIO("no newline")) == ["no newline"]
    assert len(read_dmenu_lines(io.StringIO("\n".join(["a"] * DMENU_LINES)))) == DMENU_LINES
    for text in ("", "a\n" * (DMENU_LINES + 1), "x" * (DMENU_WIDTH + 1), "a\0b"):
        with pytest.raises(Failure) as info:
            read_dmenu_lines(io.StringIO(text))
        assert int(info.value.code) == 2
