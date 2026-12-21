"""The Peripherals button (Peripherals Module): the work is in
``tess_shell.modules.peripherals``."""

from __future__ import annotations

from typing import TYPE_CHECKING

from tess_shell import Module, action
from tess_shell.modules.peripherals import PeripheralsMixin

if TYPE_CHECKING:
    from tess_shell.module import Event


class Peripherals(PeripheralsMixin, Module):
    @action
    def open(self, event: Event) -> None:
        """Open the list of devices (or close it when it is open)."""
        self.do_open(event)

    @action
    def close(self, event: Event) -> None:
        """Close the list."""
        self.do_close(event)
