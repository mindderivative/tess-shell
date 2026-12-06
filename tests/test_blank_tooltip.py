"""A tooltip whose text is empty or only white space is not shown at all: no card opens (owner
rule; AC-TIP-24, and AC-RMT-19, AC-MON-21, AC-RUN-13 for the modules). A real text still shows.
The one gate is in ``Popups.open`` for every tooltip: a module's own, one made from an unset
param, a Marquee's, a ``Tooltip_When_Cut`` one."""

from __future__ import annotations

import time
from typing import Any

import pytest

from tess_shell.binder import model as m
from tess_shell.surfaces.popup import is_blank, tooltip_is_blank
from tests.launcher_rig import Loop
from tests.test_module_tooltips import hover
from tests.widgets_live import running

LOOP = Loop()

DRIVER = """
Module {
    Params { Tip { Type: string, Default: "" } }
    FlexBox {
        Name: Root
        Width: 80
        Height: 24
        Tooltip {
            Children {
                FlexBox {
                    Padding: [8, 4, 8, 4]
                    Children { Text { Text: <| params.Tip |>, Width: AUTO, Height: AUTO } }
                }
            }
        }
    }
}
"""


def opened(tip: str) -> bool:
    tip = tip.replace("\t", "\\t").replace("\n", "\\n")  # written as TDL escapes
    with running(f'Driver {{ Tip: "{tip}" }}', driver=DRIVER, call_soon=LOOP.call_soon) as w:
        for _ in range(20):
            LOOP.drain()
            w.flush()
            w.advance(30)
            time.sleep(0.01)
        key = next(k for k in w.view.nodes if k.startswith("Driver@") and k.endswith("/Root"))
        shown = hover(w, key) is not None
        w.host.stop_all()
        return shown


@pytest.mark.parametrize(
    "tip",
    ["", "   ", "\t\n", "\n \t", "\u00a0", "\u200b \u00a0"],
    ids=["empty", "spaces", "tab-newline", "mixed", "nbsp", "zero-width"],
)
def test_a_tooltip_with_no_text_opens_no_card(tip: str) -> None:
    assert opened(tip) is False


def test_a_tooltip_with_a_real_text_still_opens() -> None:
    assert opened("Save the file") is True
    assert opened(" padded ") is True


def test_blank_means_nothing_visible() -> None:
    assert all(is_blank(t) for t in ("", " ", "\t", "\n\r", "\u00a0", "\u200b", "\u2003"))
    assert not any(is_blank(t) for t in ("a", " a ", "0", "-"))


def text(value: str, kind: str = "Text") -> Any:
    return m.Node(kind, props={"Text": m.Text(value)} if kind == "Text" else {})


def test_a_picture_in_the_tooltip_makes_it_content_even_with_a_blank_text() -> None:
    box = m.Node("FlexBox", children=(text(" "), text("", "SVG")))
    assert tooltip_is_blank([box]) is False
    assert tooltip_is_blank([m.Node("FlexBox", children=(text(" "), text("\n")))]) is True
    assert tooltip_is_blank([m.Node("FlexBox", children=(text(" "), text("x")))]) is False
    assert tooltip_is_blank([m.Node("FlexBox")]) is False  # no Text at all: not judged


DESCRIBED = DRIVER.replace("Name: Root", "Name: Root\n        Description: <| params.Tip |>")


@pytest.mark.parametrize(
    ("tip", "expected"),
    [("", ""), ("   ", ""), ("\\t\\n", ""), ("Save the file", "Save the file")],
    ids=["empty", "spaces", "tab-newline", "text"],
)
def test_a_blank_description_is_not_given_to_the_toolkit(tip: str, expected: str) -> None:
    """The text of a tooltip is also its trigger's accessible description (AC-TIP-24): blank, it
    is nothing, so a screen reader hears no empty description."""
    with running(f'Driver {{ Tip: "{tip}" }}', driver=DESCRIBED, call_soon=LOOP.call_soon) as w:
        for _ in range(10):
            LOOP.drain()
            w.flush()
            w.advance(30)
        key = next(k for k in w.view.nodes if k.startswith("Driver@") and k.endswith("/Root"))
        got = w.view.nodes[key].get("description")
        w.host.stop_all()
    assert (got or "") == expected


SENT = DRIVER.replace("<| params.Tip |>", "<| tip |>")


def test_a_text_that_changes_is_tested_again_on_every_hover() -> None:
    """AC-TIP-24: a value the module sends later (a reading that arrives, a label that is set)
    decides at the next hover; the tooltip is not judged once."""
    with running("Driver { }", driver=SENT, call_soon=LOOP.call_soon) as w:
        key = next(k for k in w.view.nodes if k.startswith("Driver@") and k.endswith("/Root"))

        def shows(text: str) -> bool:
            w.send("tip", text)
            current = hover(w, key)
            shown = current is not None
            w.window.simulate("pointer_leave", node=w.view.nodes[key])
            w.window.advance(700)
            for _ in range(10):
                LOOP.drain()
                w.flush()
                w.window.advance(30)
            return shown

        assert [shows(t) for t in ("  ", "Save", "\u00a0", "Save", "")] == [
            False,
            True,
            False,
            True,
            False,
        ]
        w.host.stop_all()
