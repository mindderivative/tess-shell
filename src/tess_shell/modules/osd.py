"""What the on-screen-display modules share (More OSD Modules, Build Batch 1): the ``duration``
param check and the rule for showing the card. The Mic_OSD, Layout_OSD and Lock_Keys_OSD modules
use it; the older Volume_OSD and Brightness_OSD carry their own copy of it.

A card is the Panel that holds the module. It is shown with ``ctx.surface.show(use, hide_after=)``
for the use's ``duration`` milliseconds; a change in that time shows it again, which starts the
time again. A use that is on no Panel is said once in the log and left alone.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from tess_shell.modules.context import UseRecord

DEFAULT_DURATION = 1500.0  # milliseconds, the param's default
MAX_DURATION = 60_000  # milliseconds: a minute is longer than any OSD should stay


def check_duration(params: Any) -> None:
    """Reject a use's bad ``duration`` at load (``ValueError``)."""
    duration = params.get("duration")
    if isinstance(duration, int | float) and not 0 < duration <= MAX_DURATION:
        raise ValueError(
            f"duration is {duration}; it must be above 0 and at most {MAX_DURATION} (milliseconds)"
        )


class OsdMixin:
    """Showing the card of each use. ``NAME`` is the module's name, for the one warning."""

    ctx: Any
    NAME = ""

    def __init__(self) -> None:
        self.refused: set[str] = set()  # uses that are on no Panel: said once, then left alone

    def validate_use(self, use: UseRecord) -> None:
        check_duration(use.params)

    def use_added(self, use: UseRecord) -> None:
        self.refused.discard(use.key)

    def use_removed(self, use: UseRecord) -> None:
        self.refused.discard(use.key)

    def reveal(self, uses: Iterable[UseRecord] | None = None) -> None:
        """Show the Panel of each use (or of the given ones), for that use's ``duration``. Loop
        thread."""
        for use in list(self.ctx.uses.values() if uses is None else uses):
            if use.key in self.refused:
                continue
            duration = float(use.params.get("duration") or DEFAULT_DURATION)
            if not self.ctx.surface.show(use, hide_after=duration):
                self.refused.add(use.key)
                self.ctx.log.warning(
                    f"{use.key} is not on a Panel: put {self.NAME} in a Panel that starts hidden"
                )
