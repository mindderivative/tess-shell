"""The Terminal block: the engine's terminal emulator as a block (a grid of cells, the user's login
shell by default, no Width or Height). The terminal starts a real shell, as the engine does."""

from __future__ import annotations

import time

import pytest

from tests.widgets_live import running


def settle(w: object) -> None:
    for _ in range(10):
        w.flush()  # type: ignore[attr-defined]
        w.advance(30)  # type: ignore[attr-defined]
        time.sleep(0.02)


def test_a_terminal_is_a_grid_of_cells_that_runs_a_shell() -> None:
    with running('Terminal { Name: Term, Cols: 40, Rows: 8, Shell: "$SHELL" }') as w:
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
    from tess_shell.binder.convert import login_shell

    assert row.defaults["shell"] == login_shell()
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


def test_the_leave_chord_hides_the_panel_that_holds_the_terminal() -> None:
    """Owner's KWin check: Ctrl+Shift+Escape did not leave a drop-down terminal (the engine only
    moves the focus, and a Panel with just the terminal has nowhere to move it to)."""
    body = (
        "Shell { Monitor { Name: Main, Index: 0, Children { "
        "Bar { Name: Top_Bar, Edge: TOP, Width: EXPAND, Height: 32, Children { Spacer { } } } "
        "Panel { Name: Term, Layer: OVERLAY, Anchor: [TOP], Keyboard: EXCLUSIVE, Width: AUTO, "
        'Height: AUTO, Children { Terminal { Name: T, Cols: 40, Rows: 8, Shell: "$SHELL" } } } '
        "} } }"
    )
    with running("", body=body, home="Term") as w:
        settle(w)
        assert w.surface("Term").hidden is False
        w.view.nodes["T"].focus()
        w.window.simulate("key_down", key="escape", ctrl=True, shift=True)
        settle(w)
        assert w.surface("Term").hidden is True
        w.host.stop_all()


def terminal_findings(shell_key: str) -> list[str]:
    import tess_dl

    from tess_shell.schema.shell import read_shell
    from tests.shell_samples import HEADER

    body = (
        "Shell { Monitor { Name: Main, Index: 0, Children { Bar { Name: Top_Bar, Edge: TOP, "
        f"Width: EXPAND, Height: 32, Children {{ FlexBox {{ Children {{ Terminal {{ {shell_key} }} "
        "} } } } } } }"
    )
    result = tess_dl.parse(HEADER + body, path="Shells/Main_Shell.tdl")
    assert not result.errors and result.document is not None
    _, findings = read_shell(result.document, "Shells/Main_Shell.tdl", lambda p: "")
    return [f"{f.severity}: {f.message}" for f in findings if f.severity == "error"]


def test_shell_selects_the_login_shell_and_nothing_else() -> None:
    from tess_shell.binder.convert import login_shell

    assert terminal_findings("") == []
    assert terminal_findings('Shell: "$SHELL"') == []
    assert terminal_shell('Shell: "$SHELL"') == login_shell()  # the engine gets a real path
    assert terminal_findings(f'Shell: "{login_shell()}"') == []
    for other in ('Shell: "/usr/bin/python3"', 'Shell: "/bin/sh -c id"', "Shell: 3"):
        assert any("Shell selects the login shell only" in m for m in terminal_findings(other)), (
            other
        )


def terminal_shell(shell_key: str) -> str:
    import tess_dl

    from tess_shell.schema.shell import read_shell
    from tests.shell_samples import HEADER

    body = (
        "Shell { Monitor { Name: Main, Index: 0, Children { Bar { Name: Top_Bar, Edge: TOP, "
        f"Width: EXPAND, Height: 32, Children {{ FlexBox {{ Children {{ Terminal {{ {shell_key} }} "
        "} } } } } } }"
    )
    result = tess_dl.parse(HEADER + body, path="Shells/Main_Shell.tdl")
    assert result.document is not None
    shell, _ = read_shell(result.document, "Shells/Main_Shell.tdl", lambda p: "")
    assert shell is not None
    node = shell.monitors[0].surfaces[0].children[0].children[0]
    return str(node.props["Shell"].value)
