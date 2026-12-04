"""The ``Run`` action: ``Command: [...]`` written in a config file starts a program as it is (no
shell, no expansion), in its own scope. The reading of the key, the command it makes, and the
service that starts it on a recorder; nothing in a test starts a process."""

from __future__ import annotations

from pathlib import Path

import pytest
from loguru import logger

from tess_shell.binder import model as m
from tess_shell.services.apps import LaunchError, build_run
from tests.launcher_rig import FakeRunner
from tests.test_apps import folder_with, service, settle
from tests.test_popup import SHELL, read


def handler_of(action: str) -> tuple[m.Handler | None, list[str]]:
    """The handler of a FlexBox's On_Click written ``action``, and the messages of the errors."""
    button = f"FlexBox {{ On_Click {{ {action} }} }}"
    shell, findings = read(SHELL % (button, ""))
    messages = [f.message for f in findings if f.severity == "error"]
    if shell is None:
        return None, messages
    bar = shell.monitors[0].surfaces[0]

    def walk(node: object) -> m.Handler | None:
        handlers = getattr(node, "handlers", {})
        if "On_Click" in handlers:
            found: m.Handler = handlers["On_Click"]
            return found
        for child in getattr(node, "children", ()):
            hit = walk(child)
            if hit is not None:
                return hit
        return None

    return walk(bar), messages


def test_a_command_is_a_list_of_words_and_stays_one() -> None:
    handler, errors = handler_of('Action: Run, Command: ["notify-send", "Hello world", "$HOME"]')
    assert errors == [] and handler is not None
    assert handler.builtin and handler.action == "Run"
    assert handler.args["Command"] == ("notify-send", "Hello world", "$HOME")


@pytest.mark.parametrize(
    ("action", "words"),
    [
        ("Action: Run", "needs a Command"),
        ('Action: Run, Command: "ls -l"', "needs a Command"),  # a string is not a command
        ("Action: Run, Command: []", "needs a Command"),
        ('Action: Run, Command: [""]', "empty"),
        ('Action: Run, Command: ["ls"], Shell: true', "takes Command"),
        ('Action: Run, Command: ["ls"], Working_Directory: 3', "folder name"),
    ],
)
def test_a_command_that_is_not_a_list_of_words_is_refused(action: str, words: str) -> None:
    handler, errors = handler_of(action)
    assert handler is None, errors
    assert any(words in e for e in errors), errors


def test_a_slot_is_refused_so_nothing_made_at_run_time_reaches_a_command() -> None:
    handler, errors = handler_of('Action: Run, Command: ["echo"], Working_Directory: <| "/tmp" |>')
    assert handler is None
    assert any("literal" in e for e in errors), errors


# -- the command ---------------------------------------------------------------------------------


def test_the_words_reach_the_program_unchanged_in_a_scope() -> None:
    runner = FakeRunner(programs={"notify-send"})
    words = ["notify-send", "Hello world", "$HOME; rm -rf *", "~"]
    spec = build_run(words, None, runner, {"A": "b"}, "/home/x", True)
    assert spec.argv[:3] == ("systemd-run", "--user", "--scope")
    assert spec.argv[-4:] == tuple(words)
    assert spec.scope is not None and spec.scope.startswith("run-notify-send-")
    assert spec.cwd == "/home/x"
    plain = build_run(["notify-send", "a b"], None, runner, {}, "/home/x", False)
    assert plain.argv == ("notify-send", "a b") and plain.scope is None


def test_a_program_that_is_not_there_and_a_folder_that_is_not_are_refused(tmp_path: Path) -> None:
    runner = FakeRunner(programs={"ls"})
    with pytest.raises(LaunchError, match="not on the path"):
        build_run(["nope"], None, runner, {}, "/h", False)
    with pytest.raises(LaunchError, match="not an executable"):
        build_run([str(tmp_path / "missing")], None, runner, {}, "/h", False)
    with pytest.raises(LaunchError, match="no folder"):
        build_run(["ls"], str(tmp_path / "missing"), runner, {}, "/h", False)
    assert build_run(["ls"], str(tmp_path), runner, {}, "/h", False).cwd == str(tmp_path)


def test_the_service_starts_the_command_in_a_scope_and_says_why_it_cannot(tmp_path: Path) -> None:
    seen: list[str] = []
    sink = logger.add(lambda message: seen.append(str(message)), level="INFO")
    try:
        runner = FakeRunner(programs={"fake-app"})
        folder = folder_with(tmp_path, {"X": {"Exec": "fake-app"}})
        with service([folder], runner=runner) as (apps, loop, _):
            apps.run(["fake-app", "--flag", "two words"], None, "Main_Shell.tdl:3")
            assert settle(loop, lambda: len(runner.started) == 1)
            spec = runner.started[0]
            assert spec.argv[-3:] == ("fake-app", "--flag", "two words")
            assert spec.scope is not None
            apps.run(["no-such-program"], None, "Main_Shell.tdl:9")
            assert settle(loop, lambda: any("not on the path" in line for line in seen))
            assert any("Main_Shell.tdl:9" in line and "Run:" in line for line in seen)
            assert len(runner.started) == 1  # nothing was started for it
    finally:
        logger.remove(sink)


def test_a_run_button_in_a_popup_starts_the_command_and_closes_the_popup() -> None:
    """The confirmation pattern of the guide: the Popup's own button runs the command."""
    from tests.test_popup import rig

    run = 'On_Click { Action: Run, Command: ["backup-home", "--quiet"] }'
    item = f"FlexBox {{ Name: Item, Width: 50, Height: 20, {run} }}"
    (r,) = list(rig(f"Popup {{ Name: Menu, Children {{ {item} }} }}"))
    sent: list[m.Handler] = []
    r.manager.sink = lambda handler, key, raw: sent.append(handler)
    op = r.call()
    op.window.simulate("click", op.view.nodes["Item"])
    assert [h.args["Command"] for h in sent] == [("backup-home", "--quiet")]
    assert r.popups.current is None and op.closing


def test_a_run_button_in_a_bar_binds_and_hands_the_command_to_the_shell() -> None:
    """A Run has no Target: a Bar whose button runs a command must bind (the kit of the owner
    found it did not) and the click must reach the sink with the command."""
    from tests.widgets_live import running

    run = 'On_Click { Action: Run, Command: ["echo", "hi there"], Working_Directory: "/var/tmp" }'
    with running(f"FlexBox {{ Name: Go, Width: 40, Height: 20, {run} }}") as w:
        sent: list[m.Handler] = []
        w.manager.sink = lambda handler, key, raw: sent.append(handler)
        assert not [x for x in w.lines if "| ERROR " in x], w.lines
        w.window.simulate("click", node=w.view.nodes["Go"])
        assert [(h.action, h.args["Command"], h.args["Working_Directory"]) for h in sent] == [
            ("Run", ("echo", "hi there"), "/var/tmp")
        ]
        w.host.stop_all()
