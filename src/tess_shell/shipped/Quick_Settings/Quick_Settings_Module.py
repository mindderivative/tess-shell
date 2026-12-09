"""The Quick Settings button (Quick Settings Module): a status cluster of network, sound and
battery, and a panel with switches and sliders. A front for the system services; the work is in
``tess_shell.modules.quick_settings``."""

from __future__ import annotations

from typing import TYPE_CHECKING

from tess_shell import Module, action
from tess_shell.modules.quick_settings import QuickMixin

if TYPE_CHECKING:
    from tess_shell.module import Event


class Quick_Settings(QuickMixin, Module):
    @action
    def open(self, event: Event) -> None:
        """Open the panel (or close it when it is open)."""
        self.do_open(event)

    @action
    def close(self, event: Event) -> None:
        """Close the panel."""
        self.do_close(event)

    @action
    def toggle(self, event: Event, tile: str) -> None:
        """Switch a tile: Wifi, Bluetooth, Night_Light or Airplane."""
        self.do_toggle(event, tile)

    @action
    def set_profile(self, event: Event, name: str) -> None:
        """Choose the power profile: power-saver, balanced or performance."""
        self.do_set_profile(event, name)

    @action
    def set_volume(self, event: Event, n: float, final: bool = False) -> None:
        """Set the volume, 0 to 100 (at most 20 writes a second; the last one is sent with
        ``final``)."""
        self.do_set_volume(event, n, final)

    @action
    def set_mute(self, event: Event, on: bool) -> None:
        """Mute or unmute the default output."""
        self.do_set_mute(event, on)

    @action
    def set_brightness(self, event: Event, n: float, final: bool = False) -> None:
        """Set the screen brightness, 0 to 100, never below the safe minimum (at most 20 writes a
        second; the last one is sent with ``final``)."""
        self.do_set_brightness(event, n, final)

    @action
    def set_slider(self, event: Event, name: str, n: float, final: bool = False) -> None:
        """A slider of the panel moved: ``name`` is Volume or Brightness."""
        if name == "Volume":
            self.do_set_volume(event, n, final)
        elif name == "Brightness":
            self.do_set_brightness(event, n, final)

    @action
    def show_outputs(self, event: Event) -> None:
        """Open or close the list of sound outputs in the panel."""
        self.do_show_outputs(event)

    @action
    def set_output(self, event: Event, id: str) -> None:
        """Make a listed sound output the default."""
        self.do_set_output(event, id)
