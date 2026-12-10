"""The Keyboard Layout button (Keyboard Layout Module): the work is in
``tess_shell.modules.keyboard_layout``."""

from __future__ import annotations

from typing import TYPE_CHECKING

from tess_shell import Module, action
from tess_shell.modules.keyboard_layout import KeyboardLayoutMixin

if TYPE_CHECKING:
    from tess_shell.module import Event


class Keyboard_Layout(KeyboardLayoutMixin, Module):
    @action
    def activate(self, event: Event) -> None:
        """A press: open the menu (with `Menu`) or switch to the next layout."""
        self.do_activate(event)

    @action
    def next(self, event: Event) -> None:
        """Switch to the next layout; the label follows when the desktop says it changed."""
        self.do_next(event)

    @action
    def previous(self, event: Event) -> None:
        """Switch to the previous layout."""
        self.do_previous(event)

    @action
    def choose(self, event: Event, index: int) -> None:
        """Switch to the layout at this place of the list."""
        self.do_choose(event, index)

    @action
    def scroll(self, event: Event, delta: float = 0) -> None:
        """The wheel over the button: next for a step down, previous for a step up (`Scroll`)."""
        self.do_scroll(event, delta)

    @action
    def open(self, event: Event) -> None:
        """Open the list of layouts."""
        self.do_open(event)

    @action
    def close(self, event: Event) -> None:
        """Close the list."""
        self.do_close(event)
