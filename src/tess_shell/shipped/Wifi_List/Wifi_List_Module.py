"""The Wi-Fi List button (Wifi List Module): the Wi-Fi switch, the networks in range and a join of
the ones NetworkManager has saved. The work is in ``tess_shell.modules.wifi``."""

from __future__ import annotations

from typing import TYPE_CHECKING

from tess_shell import Module, action
from tess_shell.modules.wifi import WifiMixin

if TYPE_CHECKING:
    from tess_shell.module import Event


class Wifi_List(WifiMixin, Module):
    @action
    def open(self, event: Event) -> None:
        """Open the popup (or close it when it is open); it asks for a scan."""
        self.do_open(event)

    @action
    def close(self, event: Event) -> None:
        """Close the popup."""
        self.do_close(event)

    @action
    def set_enabled(self, event: Event, on: bool) -> None:
        """Switch Wi-Fi on or off."""
        self.do_set_enabled(event, on)

    @action
    def join(self, event: Event, id: str) -> None:
        """Join a saved network the popup lists. It never asks for a password."""
        self.do_join(event, id)

    @action
    def disconnect(self, event: Event) -> None:
        """Disconnect the connected network."""
        self.do_disconnect(event)

    @action
    def rescan(self, event: Event) -> None:
        """Ask for a scan (at most one every ten seconds)."""
        self.do_rescan(event)

    @action
    def open_settings(self, event: Event) -> None:
        """Start the system's network settings."""
        self.do_open_settings(event)
