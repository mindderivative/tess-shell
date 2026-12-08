"""The Weather (Weather Module): the condition and the temperature of one place, from Open-Meteo,
with a popup of the next hours and days. The work is in ``tess_shell.modules.weather``."""

from __future__ import annotations

from typing import TYPE_CHECKING

from tess_shell import Module, action
from tess_shell.modules.weather import WeatherMixin

if TYPE_CHECKING:
    from tess_shell.module import Event


class Weather(WeatherMixin, Module):
    @action
    def open(self, event: Event) -> None:
        """Open the popup (or close it when it is open). Sends no request."""
        self.do_open(event)

    @action
    def close(self, event: Event) -> None:
        """Close the popup."""
        self.do_close(event)

    @action
    def refresh(self, event: Event) -> None:
        """Ask for the forecast now (at most one request in flight, 10 seconds apart)."""
        self.do_refresh(event)

    @action
    def open_attribution(self, event: Event) -> None:
        """Open the provider's page in the system browser."""
        self.do_open_attribution(event)
