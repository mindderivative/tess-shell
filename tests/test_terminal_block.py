"""The Terminal block: the engine's terminal emulator as a block (a grid of cells, the user's login
shell by default, no Width or Height). The terminal starts a real shell, as the engine does."""

from __future__ import annotations

import os
import time

import pytest

from tests.widgets_live import running


def settle(w: object) -> None:
    for _ in range(10):
        w.flush()  # type: ignore[attr-defined]
        w.advance(30)  # type: ignore[attr-defined]
        time.sleep(0.02)


def test_a_terminal_is_a_grid_of_cells_that_runs_a_shell() -> None:
    with running('Terminal { Name: Term, Cols: 40, Rows: 8, Shell: "/bin/sh" }') as w:
        settle(w)
        node = w.view.nodes["Term"]
        assert node.get("kind") == "terminal"
        assert (node.get("cols"), node.get("rows")) == (40, 8)
        assert node.get("layout_width") > 100 and node.get("layout_height") > 40  # its grid
        assert not [x for x in w.warnings() if "Terminal" in x], w.warnings()
        w.host.stop_all()


def test_the_default_grid_is_80_by_24_and_the_default_shell_is_the_login_shell() -> None:
    from tess_shell.binder.tables import BLOCKS

    row = BLOCKS["Terminal"]
    assert (row.defaults["cols"], row.defaults["rows"]) == (80, 24)
    assert row.defaults["shell"] == (os.environ.get("SHELL") or "/bin/sh")
    with running("Terminal { Name: Term }") as w:
        settle(w)
        node = w.view.nodes["Term"]
        assert (node.get("cols"), node.get("rows")) == (80, 24)
        w.host.stop_all()


@pytest.mark.parametrize("key", ["Width: 100", "Height: 50"])
def test_a_terminal_is_sized_by_its_grid_not_by_width_or_height(key: str) -> None:
    from tests.test_popup import SHELL, read

    shell, findings = read(SHELL % (f"Terminal {{ {key} }}", ""))
    assert shell is None or any(f.severity == "error" for f in findings)
    assert any("Width" in f.message or "Height" in f.message for f in findings), findings
