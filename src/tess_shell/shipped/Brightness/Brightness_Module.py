"""The Brightness button (Brightness Module): the work is in ``tess_shell.modules.brightness``."""

from __future__ import annotations

from typing import TYPE_CHECKING

from tess_shell import Module, action
from tess_shell.modules.brightness import BrightnessMixin

if TYPE_CHECKING:
    from tess_shell.module import Event


class Brightness(BrightnessMixin, Module):
    @action
    def open(self, event: Event) -> None:
        """Open the slider popup (or close it when it is open)."""
        self.do_open(event)

    @action
    def close(self, event: Event) -> None:
        """Close the popup."""
        self.do_close(event)

    @action
    def set_percent(self, event: Event, percent: float, final: bool = False) -> None:
        """Ask for a brightness level, never below `Minimum`; the display follows the desktop."""
        self.do_set_percent(event, percent, final)

    @action
    def step(self, event: Event, delta: float) -> None:
        """Raise (delta above 0) or lower (below 0) the brightness by `Step` percent."""
        self.do_step(event, delta)

    @action
    def scroll(self, event: Event, delta: float = 0) -> None:
        """The wheel over the button: a step down of the wheel lowers the brightness."""
        self.do_scroll(event, delta)
