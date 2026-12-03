"""``Tooltip_When_Cut: true`` on a block with a Tooltip (TSH-008): the tooltip opens only while a
Text inside the block is cut short, that is, wider at its own width than the width it was given.
A Text raises no pointer events, so the key goes on the block around it."""

from __future__ import annotations

from tests.test_popup import rig

LONG = "a very long text that does not fit in sixty pixels"


def block(text: str, flag: str = "Tooltip_When_Cut: true,") -> str:
    return (
        f'FlexBox {{ Name: Tip, Width: 60, Tooltip: "whole", {flag} Children {{ '
        f'Text {{ Text: "{text}", Width: 60, Wrap: NONE, Font_Size: 14 }} }} }}'
    )


def hovered(children: str) -> list[tuple[bool, str]]:
    (r,) = list(rig("", children=children))
    node = r.bar.view.nodes["Tip"]
    r.bar.window.simulate("pointer_enter", node=node)
    r.advance(501)
    return list(r.popups.tooltip_log)


def test_a_cut_text_opens_the_tooltip() -> None:
    assert hovered(block(LONG)) == [(True, "hover")]


def test_a_text_that_fits_opens_none() -> None:
    assert hovered(block("ok")) == []


def test_without_the_key_a_text_that_fits_still_opens_it() -> None:
    assert hovered(block("ok", flag="")) == [(True, "hover")]
