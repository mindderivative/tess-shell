"""The Stopwatch (Stopwatch and Timer Modules): counts up; a press starts and pauses it. The
counting is in ``tess_shell.modules.countdown``."""

from __future__ import annotations

from typing import TYPE_CHECKING

from tess_shell import Module, action
from tess_shell.modules.countdown import CountingMixin

if TYPE_CHECKING:
    from tess_shell.module import Event


class Stopwatch(CountingMixin, Module):
    KIND = "stopwatch"

    @action
    def toggle(self, event: Event) -> None:
        """Start, pause or resume."""
        self.do_toggle(event)

    @action
    def reset(self, event: Event) -> None:
        """Back to 00:00."""
        self.do_reset(event)
