"""The Keep Awake button (Keep Awake Module): the work is in ``tess_shell.modules.keep_awake``."""

from __future__ import annotations

from typing import TYPE_CHECKING

from tess_shell import Module, action
from tess_shell.modules.keep_awake import KeepAwakeMixin

if TYPE_CHECKING:
    from tess_shell.module import Event


class Keep_Awake(KeepAwakeMixin, Module):
    @action
    def toggle(self, event: Event) -> None:
        """Turn Keep Awake on (for `Duration` minutes, if set) or off."""
        self.do_toggle(event)

    @action
    def on(self, event: Event) -> None:
        """Turn Keep Awake on; nothing when it is on."""
        self.do_on(event)

    @action
    def off(self, event: Event) -> None:
        """Turn Keep Awake off; nothing when it is off."""
        self.do_off(event)
