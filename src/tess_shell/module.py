"""What a module author imports: ``from tess_shell import Module, action`` (Module Contract).

Standard library only. The shell sets ``self.ctx`` before :meth:`Module.start`; there are no
constructor arguments.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from tess_shell.modules.context import ModuleContext, UseRecord


@dataclass(frozen=True, slots=True)
class Event:
    """What an ``@action`` receives (Events and Actions > Python Contract): the event, where it
    happened and when, the handler's named arguments and, for a click, the pointer position."""

    name: str  # "click"
    use: str  # the key of the module use whose block raised it
    args: Mapping[str, object] = field(default_factory=dict)
    time: float = field(default_factory=time.monotonic)
    x: float | None = None  # pointer position in the window
    y: float | None = None
    button: str | None = None  # "primary", "secondary", ...
    # a text field's ``On_Changed``: the text before and after the user's edit; its
    # ``On_Text_Commit``: the text that was committed (typed, pasted or from an input method). A
    # control's ``On_Changed`` (Toggle, Checkbox: true or false; Slider: a number; List: the
    # chosen entry's key) has the same ``old`` and ``new`` and ``value`` (the new one); a
    # Slider's ``On_Released`` has ``old``, the value when the press began, and ``new`` and
    # ``value``, the final one
    old: str | bool | float | None = None
    new: str | bool | float | None = None
    text: str | None = None
    value: str | bool | float | None = None
    # ``On_Scroll``: one wheel step, +1 scrolling down and -1 scrolling up (``On_Secondary_Click``
    # has ``button == "secondary"``)
    delta: float | None = None
    # the pointer events (``On_Click``, ``On_Secondary_Click``, ``On_Middle_Click``,
    # ``On_Scroll``): the block the handler is on, ``(x, y, width, height)`` in the OUTPUT's
    # coordinates (the compositor's: what ``ctx.popup(..., anchor=event.rect)`` and the
    # StatusNotifier ``Activate`` take). ``None`` for a block inside a Popup, where the shell
    # does not know the Popup's place, and for an event that is not a pointer event
    rect: tuple[float, float, float, float] | None = None
    # ``On_Key_Down`` (a text field): the key as tre names it (``"arrow_down"``, ``"escape"``, or
    # the character a character key makes) and the modifiers held
    key: str | None = None
    ctrl: bool = False
    shift: bool = False
    alt: bool = False
    meta: bool = False
    repeat: bool = False
    # ``On_Reorder``: the row's place among the list's rows when the move began and the place it
    # goes to (0 is the first), how many rows the list has, and what moved it (``"pointer"`` or
    # ``"keyboard"``). The engine moves nothing: the module changes its own list
    from_index: int | None = None
    to_index: int | None = None
    count: int | None = None
    reason: str | None = None
    # the tre event, for ``stop``
    _raw: Any = field(default=None, repr=False, compare=False)

    def stop(self) -> None:
        """Keep the event from going further up the tree: the surface does not hear it (a Panel's
        Escape that hides it, the keys of shortcut mode). Only while the handler runs. For an
        ``On_Key_Down`` of a text field the key reaches the module before the field acts, and the
        field acts on it whatever the module does: a stop cannot veto an edit."""
        stop = getattr(self._raw, "stop", None)
        if callable(stop):
            stop()


class Module:
    """Base class of a module's Python. One instance serves every use of the module."""

    ctx: ModuleContext

    def start(self) -> None:
        """Called once, after the model is built, on the loop thread. Return quickly."""

    def stop(self) -> None:
        """Called on quit or before a code reload. Stop threads and close connections."""

    def reload(self) -> None:
        """The module's TDL file changed and the Python did not; re-read ``self.ctx.config``."""

    def validate_use(self, use: UseRecord) -> None:
        """Raise ``ValueError`` with a message to reject a use's params."""

    def use_added(self, use: UseRecord) -> None:
        """A surface showing this module appeared."""

    def use_removed(self, use: UseRecord) -> None:
        """A surface showing this module went away."""

    def on_service_lost(self, name: str) -> None:
        """A well-known name this module made a proxy for lost its owner (``ctx.dbus``): show the
        empty state. Called on the loop thread; ``available`` was sent as false just before."""

    def on_service_found(self, name: str) -> None:
        """A well-known name this module made a proxy for has an owner again: its properties were
        read again (``on_property_changed`` callbacks got them). Called on the loop thread."""


def action[F: Callable[..., Any]](fn: F) -> F:
    """Mark a method as an action: ``On_Click: name`` calls it with an :class:`Event`."""
    fn.__tess_action__ = True  # type: ignore[attr-defined]
    return fn
