"""The Timer (Stopwatch and Timer Modules): counts down from ``Duration``; at zero it announces,
and with ``Notify`` sends a desktop notification. The counting is in
``tess_shell.modules.countdown``."""

from __future__ import annotations

from typing import TYPE_CHECKING

from tess_shell import Module, action
from tess_shell.modules.countdown import CountingMixin

if TYPE_CHECKING:
    from tess_shell.module import Event


class Timer(CountingMixin, Module):
    KIND = "timer"

    @action
    def toggle(self, event: Event) -> None:
        """Start, pause or resume; from the finished state it starts again."""
        self.do_toggle(event)

    @action
    def reset(self, event: Event) -> None:
        """Back to the full duration."""
        self.do_reset(event)

    @action
    def set_duration(self, event: Event, seconds: float) -> None:
        """A new duration in seconds (1 to 359999); ignored while it runs."""
        self.do_set_duration(event, seconds)
