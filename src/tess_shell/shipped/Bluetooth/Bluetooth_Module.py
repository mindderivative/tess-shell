"""The Bluetooth button (Bluetooth Module): the adapter's state and the connected devices, with a
popup to switch the adapter and to connect or disconnect paired devices. A front for BlueZ; the
work is in ``tess_shell.modules.bluetooth``."""

from __future__ import annotations

from typing import TYPE_CHECKING

from tess_shell import Module, action
from tess_shell.modules.bluetooth import BluetoothMixin

if TYPE_CHECKING:
    from tess_shell.module import Event


class Bluetooth(BluetoothMixin, Module):
    @action
    def open(self, event: Event) -> None:
        """Open the popup (or close it when it is open)."""
        self.do_open(event)

    @action
    def close(self, event: Event) -> None:
        """Close the popup."""
        self.do_close(event)

    @action
    def set_power(self, event: Event, on: bool) -> None:
        """Switch the adapter on or off."""
        self.do_set_power(event, on)

    @action
    def connect(self, event: Event, id: str) -> None:
        """Connect a paired device the popup lists."""
        self.do_connect(event, id)

    @action
    def disconnect(self, event: Event, id: str) -> None:
        """Disconnect a device, or cancel a connect that is running."""
        self.do_disconnect(event, id)

    @action
    def open_settings(self, event: Event) -> None:
        """Start the system's Bluetooth settings."""
        self.do_open_settings(event)

    @action
    def key(
        self, event: Event, key: str, ctrl: bool = False, alt: bool = False, meta: bool = False
    ) -> None:
        """A key on the list of devices: Up, Down, Home, End, a letter, Enter."""
        self.do_key(event, key, ctrl, alt, meta)
