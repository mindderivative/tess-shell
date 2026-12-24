"""The Clipboard History button (Clipboard History Module): the recent plain text you copied, with a
popup to copy one back, pin, delete or clear. The work is in
``tess_shell.modules.clipboard_history``."""

from __future__ import annotations

from typing import TYPE_CHECKING

from tess_shell import Module, action
from tess_shell.modules.clipboard_history import ClipMixin

if TYPE_CHECKING:
    from tess_shell.module import Event


class Clipboard_History(ClipMixin, Module):
    @action
    def open(self, event: Event) -> None:
        """Open the popup (or close it when it is open)."""
        self.do_open(event)

    @action
    def close(self, event: Event) -> None:
        """Close the popup."""
        self.do_close(event)

    @action
    def copy(self, event: Event, id: int) -> None:
        """Put an entry back on the clipboard as plain text. It does not paste."""
        self.do_copy(event, id)

    @action
    def pin(self, event: Event, id: int) -> None:
        """Pin an entry, or unpin it: a pinned entry stays through the limit and Clear."""
        self.do_pin(event, id)

    @action
    def delete(self, event: Event, id: int) -> None:
        """Remove one entry."""
        self.do_delete(event, id)

    @action
    def clear(self, event: Event) -> None:
        """Ask to remove every entry that is not pinned (the popup asks first)."""
        self.do_clear(event)

    @action
    def confirm_clear(self, event: Event) -> None:
        """Remove every entry that is not pinned, after the question."""
        self.do_confirm_clear(event)

    @action
    def cancel_clear(self, event: Event) -> None:
        """Drop the question; nothing is removed."""
        self.do_cancel_clear(event)

    @action
    def search(self, event: Event, text: str) -> None:
        """Typing in the popup's search field: only the matching entries are listed."""
        self.do_search(event, text)

    @action
    def copy_first(self, event: Event) -> None:
        """Enter in the search field: copy the first listed entry."""
        self.do_copy_first(event)

    @action
    def row_key(self, event: Event, id: int) -> None:
        """A key on an entry's button: Delete removes the entry."""
        self.do_row_key(event, id)

    @action
    def set_recording(self, event: Event, on: bool) -> None:
        """Pause or resume recording; what was copied while paused is never recorded."""
        self.do_set_recording(event, on)
