"""Every shipped module's tooltip shows its text, readable, on a card of a usable size. A real
KWin run found the meters' tooltips blank and 18 by 24 pixels: the text was a param the call gave
as a slot, which the tooltip's own tree did not see."""

from __future__ import annotations

import re
import time
from pathlib import Path
from typing import Any

import pytest

from tests.launcher_rig import Loop
from tests.widgets_live import SHIPPED, running

LOOP = Loop()

# the shipped module layouts with a Tooltip: the text inside it is the inverse color of the plain
# tooltip card, never the surface's own (light on a light card is a blank card)
TDL = sorted(SHIPPED.glob("*/*_Module.tdl"))


@pytest.mark.parametrize("path", TDL, ids=[p.parent.name for p in TDL])
def test_the_text_of_a_shipped_tooltip_has_the_inverse_color(path: Any) -> None:
    text = path.read_text()
    for match in re.finditer(r"\bTooltip \{", text):
        depth, i = 0, match.end() - 1
        while True:
            depth += text[i] == "{"
            depth -= text[i] == "}"
            if depth == 0:
                break
            i += 1
        block = text[match.start() : i]
        if "Text {" in block or "Text:" in block:
            assert "Foreground: $color.inverse_on_surface" in block, (path.parent.name, block[:80])


@pytest.mark.parametrize("path", TDL, ids=[p.parent.name for p in TDL])
def test_no_shipped_tooltip_has_a_literal_blank_text(path: Any) -> None:
    """A tooltip whose text is empty or blank is not shown (``tests/test_blank_tooltip.py`` proves
    the gate); a shipped layout never writes one on purpose, so the only blank text a tooltip can
    have is a slot that is empty at run time, which the gate catches."""
    text = path.read_text()
    for match in re.finditer(r"\bTooltip \{", text):
        depth, i = 0, match.end() - 1
        while True:
            depth += text[i] == "{"
            depth -= text[i] == "}"
            if depth == 0:
                break
            i += 1
        block = text[match.start() : i]
        assert not re.search(r'Text:\s*"\s*"', block), (path.parent.name, block[:80])


def luma(c: Any) -> float:
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def hover(w: Any, key: str) -> Any:
    node = w.view.nodes[key]
    w.window.simulate("pointer_enter", node=node)
    w.window.advance(700)
    for _ in range(10):
        LOOP.drain()
        w.flush()
        w.window.advance(30)
        time.sleep(0.01)
    return w.manager.popups.current


def nodes(node: Any) -> list[Any]:
    return [node, *(x for c in node.children() for x in nodes(c))]


FIXTURE = Path(__file__).parent / "fixtures" / "monitor" / "status.json"

CASES = [
    (  # a field that reads fine has a tooltip too: value, status, last read, source
        f'Monitor {{ Source: "{FIXTURE}", Source_Path: "/cpu/percent", Label: "CPU" }}',
        "Monitor@",
        "/Box_Ok",
        "CPU: ",
    ),
    ("CPU { Interval: 0.5 }", "Meter_Face@", "/Root", "CPU "),
    ("Memory { Interval: 0.5 }", "Meter_Face@", "/Root", "Memory "),
    ("Disk { Interval: 0.5 }", "Meter_Face@", "/Root", "Disk "),
    ("Clock { }", "Clock@", "/#0", ""),
    (
        'Monitor { Source: "/nonexistent.json", Label: "Gone", Interval: 1 }',
        "Monitor@",
        "/Box_Info",
        "Gone: no value\nStatus: Offline",
    ),
    (
        'Monitor { Source: "http://192.168.4.202:9100/x.json", Label: "Up", Interval: 1 }',
        "Monitor@",
        "/Label_Box",
        "Up: no value\nStatus: Offline",
    ),
]


@pytest.mark.parametrize(
    ("call", "prefix", "suffix", "starts"), CASES, ids=[c[0][:12] for c in CASES]
)
def test_a_module_tooltip_opens_with_its_text_readable_on_a_card_of_a_usable_size(
    call: str, prefix: str, suffix: str, starts: str
) -> None:
    with running(call, call_soon=LOOP.call_soon) as w:
        for _ in range(60):  # the first reading
            LOOP.drain()
            w.flush()
            w.advance(30)
            time.sleep(0.02)
        key = next(k for k in w.view.nodes if k.startswith(prefix) and k.endswith(suffix))
        op = hover(w, key)
        assert op is not None, (call, w.log()[-800:])
        found = nodes(op.window.root)
        texts = [n for n in found if n.get("kind") == "text"]
        assert texts and all(str(t.get("text")).strip() for t in texts), (
            call,
            [t.get("text") for t in texts],
        )
        assert str(texts[0].get("text")).startswith(starts), texts[0].get("text")
        card = [n.get("fill") for n in found if n.get("kind") == "box" and n.get("fill")]
        assert card and abs(luma(texts[0].get("fill")) - luma(card[0])) > 100, (
            call,
            texts[0].get("fill"),
            card,
        )
        assert float(op.window.root.get("layout_width")) > 40  # not the 18 by 24 of a blank card
        assert float(op.window.root.get("layout_height")) >= 24
        w.host.stop_all()
