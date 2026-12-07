"""Module events from a module in a process (Module Events, item 8): ``ctx.emit`` crosses the pipe
as one fire-and-forget message and the shell delivers it as it does for a module in the shell
itself: declared names only, plain data, in order with the module's other calls. The process is
real; the surfaces behind are a fake."""

from __future__ import annotations

import dataclasses
from pathlib import Path
from typing import Any

import pytest

from tests.modproc_rig import ProcRig
from tests.test_modproc_services import Shell, rig_fixture  # noqa: F401  (the fixture)
from tests.test_module_host import definition

CODE = """
from tess_shell import Module, action

class Ev(Module):
    @action
    def go(self, event):
        self.ctx.emit("Finished", use="Ev@u1", data={"n": 1, "tags": ["a", "b"]})
        self.ctx.emit("Finished", data={"n": 2})
        for bad in ("Nope", ("Finished", {"x": object()}), ("Finished", {"x": "a" * 5000})):
            try:
                if isinstance(bad, tuple):
                    self.ctx.emit(bad[0], data=bad[1])
                else:
                    self.ctx.emit(bad)
            except ValueError as exc:
                self.ctx.send("errors", self.ctx.uses["Ev@u1"].params.get("seen", 0) + 1)
                self.ctx.log.info(str(exc))
        self.ctx.send("done", True)
"""


@pytest.fixture
def shell(rig: ProcRig) -> Shell:
    return Shell(rig)


def load(shell: Shell, name: str, code: str) -> Any:
    rig = shell.rig
    py = rig.tmp / f"{name}_Module.py"
    py.write_text(code)
    rig.store.add_use(name, f"{name}@u1")
    from tests.test_module_host import use

    found, findings = rig.host.load(
        dataclasses.replace(definition(name), events={"Finished": "done"}),
        py,
        f"uid-{name}",
        [use(name, 1)],
    )
    assert found is not None and findings == [], findings
    assert rig.host.start(found) == []
    return found


def test_an_event_of_a_module_in_a_process_reaches_the_shell_with_the_same_rules(
    shell: Shell, tmp_path: Path
) -> None:
    load(shell, "Ev", CODE)
    result = shell.rig.host.call_action("Ev", "go", [])
    shell.rig.pump(result.done)
    shell.rig.wait_value("Ev@u1", "done")
    # the events hop to the process's loop after the action, then cross the pipe
    shell.rig.pump(lambda: len([c for c in shell.surfaces.calls if c[0] == "emit"]) >= 2)
    emitted = [c for c in shell.surfaces.calls if c[0] == "emit"]
    # one for the use named, one for every use of the module; in the order they were raised; the
    # three bad calls (undeclared, not plain, over 4 KB) raised in the process and sent nothing
    assert emitted == [
        ("emit", "Ev@u1", "Finished", {"n": 1, "tags": ["a", "b"]}),
        ("emit", "Ev@u1", "Finished", {"n": 2}),
    ]
