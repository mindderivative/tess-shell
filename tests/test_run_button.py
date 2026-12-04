"""The Run_Button module: the words of a command (no shell), the states and the glyphs, and the
module on a headless Bar with real small programs (true, false and one that is not there)."""

from __future__ import annotations

import importlib.util
import time
from types import ModuleType
from typing import Any

import pytest

from tess_shell.module import Event
from tests.launcher_rig import Loop
from tests.widgets_live import SHIPPED, running


def load() -> ModuleType:
    path = SHIPPED / "Run_Button" / "Run_Button_Module.py"
    spec = importlib.util.spec_from_file_location("shipped_run_button", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


R = load()


def test_a_command_is_split_by_quoting_and_nothing_is_expanded() -> None:
    assert R.words_of('backup --to "my disk" $HOME ~ * ; echo') == [
        "backup",
        "--to",
        "my disk",
        "$HOME",
        "~",
        "*",
        ";",
        "echo",
    ]
    for bad in ("", "   ", 'echo "open'):
        with pytest.raises(ValueError):
            R.words_of(bad)


def test_the_four_states_have_a_glyph_a_tooltip_and_a_name_with_words() -> None:
    idle = R.derive("Backup", "backup --quiet", "IDLE", "", False)
    assert (idle["glyph"], idle["hint"], idle["name"]) == ("", "backup --quiet", "Backup")
    run = R.derive("Backup", "backup", "RUNNING", "", False)
    assert (run["running"], run["glyph"], run["name"]) == (
        True,
        "mdi:clock-outline",
        "Backup, running",
    )
    ok = R.derive("Backup", "backup", "RESULT_OK", "", False)
    assert (ok["glyph"], ok["hint"], ok["name"]) == ("mdi:check", "Done", "Backup, done")
    err = R.derive("Backup", "backup", "RESULT_ERROR", "Exited with code 3", False)
    assert (err["glyph"], err["hint"], err["name"]) == (
        "mdi:alert-circle",
        "Exited with code 3",
        "Backup, failed",
    )
    assert len({idle["glyph"], run["glyph"], ok["glyph"], err["glyph"]}) == 4  # four shapes


LOOP = Loop()


def button(params: str) -> Any:
    return running(f"Run_Button {{ {params} }}", call_soon=LOOP.call_soon)


def values(w: Any) -> dict[str, Any]:
    (key,) = [u for u in w.uses if u.startswith("Run_Button@")]
    return dict(w.store.values.get(key, {}))


def wait(w: Any, predicate: Any, seconds: float = 6.0) -> bool:
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        LOOP.drain()
        w.flush()
        w.advance(16)
        if predicate():
            return True
        time.sleep(0.01)
    return False


def click(w: Any, which: str) -> None:
    """Click the Button called ``which`` of the module (its root node)."""
    nodes = [
        n for k, n in w.view.nodes.items() if k.split("/")[0].startswith("Button@") and which in k
    ]
    (node,) = nodes[:1]
    w.window.simulate("click", node=node)


def test_a_press_runs_the_command_and_shows_ok_then_goes_back_to_idle() -> None:
    with button('Label: "Check", Command: "true"') as w:
        assert values(w)["state"] == "IDLE"
        instance = w.host.loaded["Run_Button"].instance
        (use,) = list(w.host.loaded["Run_Button"].ctx.uses.values())
        instance.press(Event("click", use.key))
        assert wait(w, lambda: values(w)["state"] == "RESULT_OK"), values(w)
        assert values(w)["glyph"] == "mdi:check"
        instance.until[use.key] = time.monotonic() - 1  # the three seconds have passed
        instance.expire()
        assert wait(w, lambda: values(w)["state"] == "IDLE")
        w.host.stop_all()


def test_a_failing_command_and_a_missing_program_say_why() -> None:
    with button('Label: "Check", Command: "false"') as w:
        instance = w.host.loaded["Run_Button"].instance
        (use,) = list(w.host.loaded["Run_Button"].ctx.uses.values())
        instance.press(Event("click", use.key))
        assert wait(w, lambda: values(w)["state"] == "RESULT_ERROR"), values(w)
        assert values(w)["hint"] == "Exited with code 1"
        w.host.stop_all()
    with button('Command: "no-such-program-here --x"') as w:
        instance = w.host.loaded["Run_Button"].instance
        (use,) = list(w.host.loaded["Run_Button"].ctx.uses.values())
        instance.press(Event("click", use.key))
        assert wait(w, lambda: values(w)["state"] == "RESULT_ERROR")
        assert values(w)["hint"].startswith("Could not start no-such-program-here")
        w.host.stop_all()


def test_with_confirm_the_first_press_asks_and_only_run_starts_it(tmp_path: Any) -> None:
    marker = tmp_path / "ran"
    with button(f'Confirm: true, Confirm_Text: "Really?", Command: "touch {marker}"') as w:
        instance = w.host.loaded["Run_Button"].instance
        (use,) = list(w.host.loaded["Run_Button"].ctx.uses.values())
        instance.press(Event("click", use.key))
        assert wait(w, lambda: values(w)["asking"] is True)
        assert w.of_use("Run_Button", "Asking").get("visible") is True
        assert w.of_use("Run_Button", "Idle").get("visible") is False
        assert not marker.exists() and values(w)["state"] == "IDLE"
        instance.cancel(Event("click", use.key))
        assert wait(w, lambda: values(w)["asking"] is False) and not marker.exists()
        instance.press(Event("click", use.key))
        instance.confirm(Event("click", use.key))
        assert wait(w, lambda: values(w)["state"] == "RESULT_OK") and marker.exists()
        w.host.stop_all()


def test_an_empty_or_unclosed_command_is_reported_at_load() -> None:
    for params in ('Command: ""', 'Command: "echo \\"open"'):
        with button(params) as w:
            assert [f.message for f in w.problems if "Command" in f.message], w.problems
            w.host.stop_all()
