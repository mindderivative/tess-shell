"""What the tests of the Mic_OSD, Layout_OSD, Lock_Keys_OSD and Media_OSD modules share: the Panel
that holds the card, in the headless shell of ``tests/widgets_live.py``. The new modules are not in
its STANDARD list; they are loaded through ``extra`` and ``extra_py``. Time is the Panel window's
own clock, so no test sleeps for a card to go away."""

from __future__ import annotations

import importlib.util
import time
from collections.abc import Callable
from types import ModuleType
from typing import Any

from tests.widgets_live import SHIPPED, Widgets

BAR = "Bar { Name: Top_Bar, Edge: TOP, Width: EXPAND, Height: 32, Children { %s } }"


def shipped_module(name: str) -> ModuleType:
    """The module's Python, imported once to read its constants and pure functions."""
    path = SHIPPED / name / f"{name}_Module.py"
    spec = importlib.util.spec_from_file_location(f"shipped_{name.lower()}", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def extra_for(name: str) -> dict[str, dict[str, str]]:
    """``extra`` and ``extra_py`` for ``running`` that load the shipped module ``name``."""
    return {
        "extra": {name: (SHIPPED / name / f"{name}_Module.tdl").read_text()},
        "extra_py": {name: (SHIPPED / name / f"{name}_Module.py").read_text()},
    }


def shell_text(name: str, panel: str = "", params: str = "", height: int = 64) -> str:
    stem = name.removesuffix("_OSD")
    card = (
        f"Panel {{ Name: {stem}_Panel, Layer: OVERLAY, Keyboard: NONE, Input_Region: [], "
        f"Visible: false, Anchor: [BOTTOM], Inset: [0, 0, 0, 80], Width: 260, Height: {height}, "
        f"{panel} Children {{ {name} {{ {params} }} }} }}"
    )
    bar = BAR % "Rectangle { Width: 4, Height: 4 }"
    return f"Shell {{ Monitor {{ Name: Main, Index: 0, Children {{ {bar} {card} }} }} }}"


class Card:
    """The Panel of one OSD module in a running shell."""

    def __init__(
        self, w: Widgets, name: str, drain: Callable[[], object], *, on_panel: bool = True
    ) -> None:
        self.w, self.name, self.drain, self.on_panel = w, name, drain, on_panel
        self.panel_name = f"{name.removesuffix('_OSD')}_Panel"

    @property
    def panel(self) -> Any:
        return self.w.surface(self.panel_name)

    @property
    def window(self) -> Any:
        return self.panel.window

    @property
    def shown(self) -> bool:
        return not self.panel.hidden

    @property
    def shows(self) -> int:
        """How many times the Panel was shown (its own log line), even if it went away again."""
        return sum(1 for x in self.w.lines if f"Panel {self.panel_name}" in x and " shown (" in x)

    def values(self) -> dict[str, Any]:
        (key,) = [u for u in self.w.uses if u.startswith(f"{self.name}@")]
        return dict(self.w.store.values[key])

    def node(self, suffix: str) -> Any:
        return self.w.of_use(self.name, suffix)

    def settle(self, predicate: Callable[[], object], timeout: float = 5.0) -> bool:
        """Be the loop until ``predicate`` holds: drain what other threads handed over, flush the
        values and draw. The Panel's clock moves one millisecond a round, never a fixed wait."""
        deadline = time.monotonic() + timeout
        while True:
            self.drain()
            self.w.flush()
            if self.on_panel:
                self.window.advance(1)
            if predicate():
                return True
            if time.monotonic() > deadline:
                return False
            time.sleep(0.004)

    def quiet(self, seconds: float = 0.4) -> None:
        """Let other threads run for a while (and handle what they hand over)."""
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            self.drain()
            time.sleep(0.01)
        self.drain()
        self.w.flush()

    def run(self, ms: float) -> None:
        """Let ``ms`` of the Panel's own time pass (its hide timer runs on it)."""
        self.drain()
        self.window.advance(ms)
        self.w.flush()
