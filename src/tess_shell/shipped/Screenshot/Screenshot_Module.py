"""The Screenshot button (Screenshot Module): a capture through the desktop's screenshot portal,
with an optional countdown, saved to a folder. The work is in ``tess_shell.modules.screenshot``."""

from __future__ import annotations

from typing import TYPE_CHECKING

from tess_shell import Module, action
from tess_shell.modules.screenshot import ScreenshotMixin

if TYPE_CHECKING:
    from tess_shell.module import Event


class Screenshot(ScreenshotMixin, Module):
    @action
    def capture(self, event: Event) -> None:
        """Take a screenshot with the module's Mode, or cancel the one that is running."""
        self.do_capture(event)

    @action
    def capture_full(self, event: Event) -> None:
        """Take a screenshot of the whole screen."""
        self.do_capture(event, "FULL")

    @action
    def capture_window(self, event: Event) -> None:
        """Take a screenshot of a window."""
        self.do_capture(event, "WINDOW")

    @action
    def capture_region(self, event: Event) -> None:
        """Take a screenshot of a region."""
        self.do_capture(event, "REGION")

    @action
    def cancel(self, event: Event) -> None:
        """End the countdown or the wait for the portal; nothing is saved."""
        self.do_cancel(event)
