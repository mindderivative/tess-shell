"""The Processes button (Processes Module): a popup of the busiest processes, and ending one of
the user's own by its PID after a question. The work is in ``tess_shell.modules.processes``."""

from __future__ import annotations

from typing import TYPE_CHECKING

from tess_shell import Module, action
from tess_shell.modules.processes import ProcessesMixin

if TYPE_CHECKING:
    from tess_shell.module import Event


class Processes(ProcessesMixin, Module):
    @action
    def open(self, event: Event) -> None:
        """Open the list of processes (or close it when it is open)."""
        self.do_open(event)

    @action
    def close(self, event: Event) -> None:
        """Close the list."""
        self.do_close(event)

    @action
    def end(self, event: Event, pid: int) -> None:
        """Ask whether to end the process with this PID (a row of the list)."""
        self.do_end(event, int(pid))

    @action
    def confirm(self, event: Event) -> None:
        """Yes, ask that process to end (one SIGTERM, if it is still the one listed)."""
        self.do_confirm(event)

    @action
    def cancel(self, event: Event) -> None:
        """No: back to the list."""
        self.do_cancel(event)
