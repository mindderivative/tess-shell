"""A png icon given to a Button or as an Image's Placeholder is drawn as a picture: ``SVG`` alone
refused it (``node property svg is not a valid SVG``) and the surface's content did not bind."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from tests.icon_theme import png_bytes
from tests.widgets_live import Widgets, running


def drawn(w: Widgets, name: str) -> list[Any]:
    return [n for k, n in w.view.nodes.items() if k.split("/")[-1] == name]


def test_a_button_and_a_placeholder_draw_a_png_icon(tmp_path: Path) -> None:
    png = tmp_path / "logo.png"
    png.write_bytes(png_bytes(32, 32, (200, 0, 0, 255)))
    children = (
        f'Button {{ Icon: "{png}", Label: "Picture" }} '
        'Button { Icon: "mdi:home", Label: "Home" } '
        f'Image {{ Placeholder: "{png}" }}'
    )
    with running(children) as w:
        assert w.problems == [] and w.warnings() == [], (w.problems, w.warnings())
        assert len(drawn(w, "Glyph")) == 1  # the named icon stays an SVG
        assert len(drawn(w, "Picture")) == 1
        assert len(drawn(w, "Placeholder_Picture")) == 1
