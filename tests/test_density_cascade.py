"""Density on every block (Spacing and Density, ADR-0029): a block's own ``Density`` picks the
``density.*`` tokens it and the blocks under it read; absent, the nearest ancestor's, else the
surface's, else the app density (``Appearance.Density``). A number written on a block wins."""

from __future__ import annotations

from tess_shell.appearance import Appearance
from tests.test_popup import SHELL, read
from tests.widgets_live import Widgets, running

TALL = "Height: $density.control_height"  # 40 at DEFAULT, 32 at COMPACT, 28 at DENSE


def heights(w: Widgets, *names: str) -> dict[str, float]:
    out: dict[str, float] = {}
    for key, node in w.view.nodes.items():
        last = key.split("/")[-1]
        if last in names:
            out[last] = float(node.get("height"))
    return out


def test_a_block_with_no_density_reads_the_app_density() -> None:
    with running(f"FlexBox {{ Name: A, Width: 10, {TALL} }}") as w:
        assert heights(w, "A") == {"A": 32.0}  # the app density is COMPACT
    with running(
        f"FlexBox {{ Name: A, Width: 10, {TALL} }}", appearance=Appearance(density="dense")
    ) as w:
        assert heights(w, "A") == {"A": 28.0}


def test_own_density_beats_the_ancestors_which_beats_the_apps_and_a_number_beats_all() -> None:
    body = f"""FlexBox {{ Name: A, Width: 10, {TALL}, Children {{
        FlexBox {{ Name: B, Density: DENSE, Width: 10, {TALL}, Children {{
            FlexBox {{ Name: C, Width: 10, {TALL} }}
            FlexBox {{ Name: D, Density: DEFAULT, Width: 10, {TALL} }}
            FlexBox {{ Name: E, Density: DENSE, Width: 10, Height: 99 }}
        }} }} }} }}"""
    with running(body) as w:
        assert w.warnings() == [], w.warnings()
        assert heights(w, "A", "B", "C", "D", "E") == {
            "A": 32.0,  # the app density
            "B": 28.0,  # its own
            "C": 28.0,  # the nearest ancestor's
            "D": 40.0,  # its own again
            "E": 99.0,  # a number written on the block
        }


def test_a_stylesheet_rule_can_give_a_kind_of_block_its_density() -> None:
    sheet = (
        "---\nTDL: 0.2\nName: Mine\n---\n"
        'Stylesheet { Rule { Selector: ".tight", Density: DENSE } }\n'
    )
    body = (
        f"FlexBox {{ Name: A, Class: tight, Width: 10, {TALL}, Children {{ "
        f"FlexBox {{ Name: B, Width: 10, {TALL} }} }} }} FlexBox {{ Name: C, Width: 10, {TALL} }}"
    )
    with running(body, extra_sheet=sheet) as w:
        assert w.warnings() == [], w.warnings()
        assert heights(w, "A", "B", "C") == {"A": 28.0, "B": 28.0, "C": 32.0}


def test_a_density_word_that_is_not_a_level_is_an_error_at_its_place() -> None:
    shell, findings = read(SHELL % ("FlexBox { Density: ROOMY }", ""))
    assert shell is None
    (f,) = [f for f in findings if f.severity == "error"]
    assert f.rule == "bad-value" and "DEFAULT" in f.message + f.hint and f.line > 0


def test_a_module_follows_the_density_of_the_block_its_call_is_written_in() -> None:
    """The slots of a module (`Height: <| density.control_height |>` of a Button) read the level of
    the place of its call, or of its own `Density`, not only the surface's."""
    body = (
        'Button { Text: "a" } '
        'FlexBox { Density: DENSE, Children { Button { Text: "b" } '
        'Button { Text: "c", Density: DEFAULT } } }'
    )
    with running(body) as w:
        assert w.warnings() == [], w.warnings()
        assert [float(w.of_use("Button", "Root", i).get("height")) for i in range(3)] == [
            32.0,  # the app density
            28.0,  # inherited from the DENSE block it stands in
            40.0,  # its own, over the block's
        ]


def opened_density(btn: str, popup_keys: str = "", children: str = "Btn { Name: Btn_One }") -> str:
    """The density level the tokens of a Popup's content are read at."""
    from tests.test_popup import rig

    popups = f"Popup {{ Name: Menu, {popup_keys} Children {{ FlexBox {{ Name: Probe }} }} }}"
    (r,) = list(rig(popups, children, btn=btn))
    op = r.call()
    assert op is not None and op.live.look is not None
    return str(op.live.look.appearance.density)


def test_a_popup_takes_the_density_of_the_block_that_opened_it() -> None:
    """ADR-0029: the Popup's own Density, else its opener's effective density, else the app's."""
    plain = "Module { FlexBox { Name: Root, Width: 60, Height: 20 } }"
    dense = "Module { FlexBox { Name: Root, Density: DENSE, Width: 60, Height: 20 } }"
    inside = "Module { FlexBox { Density: DENSE, Children { FlexBox { Name: Root, Width: 60 } } } }"
    assert opened_density(plain) == "compact"  # no Density anywhere: the app density
    assert opened_density(dense) == "dense"  # the opener's own
    assert opened_density(inside) == "dense"  # inherited by the opener from a block above it
    assert opened_density(dense, "Density: DEFAULT,") == "default"  # the Popup's own wins
    assert opened_density(plain, "Density: DENSE,") == "dense"


def test_a_tooltip_takes_the_density_of_its_block_too() -> None:
    from tests.test_popup import rig

    btn = (
        "Module { FlexBox { Name: Root, Density: DENSE, Width: 60, Height: 20, "
        'Tooltip { Children { Text { Text: "note", Width: AUTO, Height: AUTO } } } } }'
    )
    (r,) = list(rig("", btn=btn))
    r.bar.window.simulate("pointer_enter", node=r.root_of())
    r.advance(501)
    op = r.popups.current
    assert op is not None and op.live.look is not None
    assert op.live.look.appearance.density == "dense"
