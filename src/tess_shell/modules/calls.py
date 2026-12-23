"""Which use an action of a popup module works for, when nothing was clicked.

A control call (``tesserae-shell call``) and a shortcut have no calling block: ``Event.use`` is
empty. Such a call opens the popup beside the module's first use, and closes it wherever it is.
"""

from __future__ import annotations

from typing import Any


def caller_use(ctx: Any, event: Any) -> Any:
    """The use that called, or the module's first use for a call with no caller; ``None`` when
    there is none."""
    if event.use:
        return ctx.uses.get(event.use)
    return next(iter(ctx.uses.values()), None)


def toggle_off(ctx: Any, event: Any, use: Any, popup: str) -> None:
    """``open`` while ``popup`` is open. A press closes it, or moves it to the block pressed; a
    call with no caller closes it, whichever use it is open beside."""
    if event.use:
        ctx.popup(popup, use=use)
    else:
        ctx.close_popup(popup)
