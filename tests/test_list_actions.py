"""``ShellCommands.list_actions`` (IPC and CLI > Listing Actions): the actions of the running
modules and their argument NAMES, the surfaces, and nothing of a value or a default."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

from tess_shell import Module, action
from tess_shell.commands import ShellCommands


class Power(Module):
    @action
    def open(self, event: Any) -> None: ...

    @action
    def choose(self, event: Any, id: str, secret: str = "hunter2") -> None: ...

    def helper(self) -> None: ...  # not an action


def commands(loaded: dict[str, Any], infos: list[Any]) -> ShellCommands:
    c = ShellCommands.__new__(ShellCommands)
    c.host = SimpleNamespace(loaded=loaded)  # type: ignore[assignment]
    c.manager = SimpleNamespace(surface_infos=lambda: infos)  # type: ignore[assignment]
    return c


def test_actions_and_argument_names_of_running_modules_and_the_surfaces_only() -> None:
    loaded = {
        "Power_Menu": SimpleNamespace(state="running", instance=Power()),
        "Broken": SimpleNamespace(state="failed", instance=Power()),
    }
    infos = [
        SimpleNamespace(name="Launcher", kind="panel"),
        SimpleNamespace(name="Top", kind="bar"),
        SimpleNamespace(name="Top", kind="bar"),  # the same Bar on a second monitor
    ]
    got = commands(loaded, infos).list_actions()
    assert got["modules"] == [
        {
            "name": "Power_Menu",
            "module": "Power_Menu",
            "actions": [
                {"name": "choose", "args": ["id", "secret"]},
                {"name": "open", "args": []},
            ],
        }
    ]
    assert got["surfaces"] == [
        {"name": "Launcher", "kind": "panel"},
        {"name": "Top", "kind": "bar"},
    ]
    assert "hunter2" not in repr(got)  # a default is never listed
