"""The Power Menu (Power Menu Module): a button that opens a menu of session and power actions,
asking logind what the machine can do. The work is in ``tess_shell.modules.power``."""

from __future__ import annotations

from typing import TYPE_CHECKING

from tess_shell import Module, action
from tess_shell.modules.power import PowerMixin

if TYPE_CHECKING:
    from tess_shell.module import Event


class Power_Menu(PowerMixin, Module):
    @action
    def open(self, event: Event) -> None:
        """Open the menu (or close it when it is open)."""
        self.do_open(event)

    @action
    def choose(self, event: Event, id: str) -> None:
        """An entry of the menu: runs it, or asks first for the ones that confirm."""
        self.do_choose(event, id)

    @action
    def confirm(self, event: Event) -> None:
        """Yes, do the action that asked."""
        self.do_confirm(event)

    @action
    def cancel(self, event: Event) -> None:
        """No: back to the list."""
        self.do_cancel(event)
