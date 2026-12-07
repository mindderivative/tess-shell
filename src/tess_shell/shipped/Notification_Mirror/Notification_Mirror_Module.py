"""The Notification Mirror (Notification Mirror Module): a button with the unread count that opens
the list of what the desktop notified. It only reads; the work is in
``tess_shell.modules.notification_mirror``."""

from __future__ import annotations

from typing import TYPE_CHECKING

from tess_shell import Module, action
from tess_shell.modules.notification_mirror import MirrorMixin

if TYPE_CHECKING:
    from tess_shell.module import Event


class Notification_Mirror(MirrorMixin, Module):
    @action
    def open(self, event: Event) -> None:
        """Open the list (or close it when it is open): everything in it counts as read."""
        self.do_open(event)

    @action
    def dismiss(self, event: Event, key: int) -> None:
        """Remove one entry from the shell's list (and close it on the server when it is known)."""
        self.do_dismiss(event, key)

    @action
    def clear(self, event: Event) -> None:
        """Empty the shell's list; nothing is called."""
        self.do_clear(event)

    @action
    def mark_read(self, event: Event) -> None:
        """Count everything as read."""
        self.do_mark_read(event)
