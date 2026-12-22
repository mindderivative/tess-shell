"""The Mic_OSD: the microphone on-screen display (SH-12). It follows the sound server through
``ctx.audio`` itself (the Audio module need not be used anywhere) and, when the default input's
mute changes, shows the Panel that holds it for ``duration`` milliseconds (``ctx.surface.show``;
the Panel's own ``Hide_After`` is replaced by it for that show).

Nothing is shown for the first reading of the server, for the first reading after the server came
back, for a microphone that appears or goes away, or for a change of the output (volume, mute or
list): only the default input's mute is compared while an input exists on both readings. The
module says nothing aloud; a screen reader hears the Panel's group name when it is shown.

``AudioState`` names no input, only whether there is one and whether it is muted, so a switch of
the default input to one with the other mute state shows the card (the card is true: the
microphone that is in use is now muted or on).

Keys sent: ``muted``, ``readout`` (``"Microphone muted"`` or ``"Microphone on"``), ``icon`` and
``label`` (the accessible name of the group).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from tess_shell import Module
from tess_shell.modules.osd import OsdMixin

if TYPE_CHECKING:
    from tess_shell.services.api import AudioState, Subscription

# every icon the module can send; a test checks each against the shipped ``mdi`` set
ICONS = frozenset({"microphone", "microphone-off"})


def values(muted: bool) -> dict[str, Any]:
    """What the card shows: the crossed microphone when muted (the shape says it, and the text)."""
    text = "Microphone muted" if muted else "Microphone on"
    return {
        "muted": muted,
        "readout": text,
        "icon": "microphone-off" if muted else "microphone",
        "label": text,
    }


class Mic_OSD(OsdMixin, Module):
    NAME = "Mic_OSD"

    def __init__(self) -> None:
        super().__init__()
        # the default input's mute of the last state; None before the first reading, while there is
        # no server and while there is no input. Only the service thread reads and writes it.
        self.baseline: bool | None = None
        self.subscription: Subscription | None = None

    def start(self) -> None:
        # defaults, so a layout reading any key has a value before the server has answered
        self.ctx.send("muted", False)
        self.ctx.send("readout", "Microphone")
        self.ctx.send("icon", "microphone")
        self.ctx.send("label", "Microphone")
        self.subscription = self.ctx.audio.on_changed(self.changed)

    def stop(self) -> None:
        if self.subscription is not None:
            self.subscription.cancel()
            self.subscription = None

    # -- the server's state (service thread) ------------------------------------------------------

    def changed(self, state: AudioState | None) -> None:
        if state is None or not state.has_mic:
            self.baseline = None  # the next reading is a first reading again: nothing is shown
            return
        before, self.baseline = self.baseline, state.mic_muted
        for key, value in values(state.mic_muted).items():  # the values first, then the Panel
            self.ctx.send(key, value)
        if before is not None and before != state.mic_muted:
            self.ctx.call_soon(self.reveal)
