"""The Temperature meter: one ``temp*_input`` of a hwmon chip, in degrees (System Monitor
Modules). The chip is found by the name it reports each start, never by its ``hwmonN`` number (it
changes between boots)."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from tess_shell import Module
from tess_shell.modules.meter import MeterMixin, Range, round_half_up, sanitize
from tess_shell.modules.sampling import celsius, find_temperature, to_fahrenheit

if TYPE_CHECKING:
    from tess_shell.modules.context import UseRecord

HWMON = Path("/sys/class/hwmon")
DEFAULT_RANGE = (0.0, 110.0)  # degrees Celsius: the bar
DEFAULT_LEVELS = (75.0, 90.0)


class Temperature(MeterMixin, Module):
    default_label = "Temp"
    unit = "°C"
    maximum = 110.0

    def __init__(self) -> None:
        super().__init__()
        self._found: dict[str, tuple[Path, str, str] | None] = {}
        self._said: set[str] = set()  # uses whose missing sensor was logged

    def validate_use(self, use: UseRecord) -> None:
        super().validate_use(use)
        unit = use.params.get("Unit")
        if unit not in (None, "C", "F"):
            raise ValueError(f"Unit is {unit!r}; it is C or F")
        channel = use.params.get("Channel")
        if channel is not None and (
            isinstance(channel, bool) or not isinstance(channel, int | float) or channel < 1
        ):
            raise ValueError("Channel is the number of the tempN file, 1 or more")

    def fahrenheit(self, use: UseRecord) -> bool:
        return use.params.get("Unit") == "F"

    def unit_of(self, use: UseRecord) -> str:
        return "°F" if self.fahrenheit(use) else "°C"

    def range_of(self, use: UseRecord) -> Range:
        """The thresholds and the bar are in the chosen unit. The documented defaults (75 and 90,
        0 and 110) are degrees Celsius: with Unit F, a value left at its default is converted."""

        def number(key: str, default: float, celsius_default: float) -> float:
            value = use.params.get(key)
            if not isinstance(value, int | float) or isinstance(value, bool):
                value = celsius_default
            if self.fahrenheit(use) and value == celsius_default:
                return to_fahrenheit(celsius_default)
            return float(value)

        return sanitize(
            number("Min", DEFAULT_RANGE[0], DEFAULT_RANGE[0]),
            number("Max", DEFAULT_RANGE[1], DEFAULT_RANGE[1]),
            number("Warn_At", DEFAULT_LEVELS[0], DEFAULT_LEVELS[0]),
            number("Critical_At", DEFAULT_LEVELS[1], DEFAULT_LEVELS[1]),
        )

    def sensor(self, use: UseRecord) -> tuple[Path, str, str] | None:
        found = self._found.get(use.key)
        if found is None:
            channel = use.params.get("Channel")
            number = int(channel) if isinstance(channel, int | float) else 1
            found = find_temperature(HWMON, str(use.params.get("Sensor") or ""), number)
            self._found[use.key] = found
            if found is None and use.key not in self._said:
                self._said.add(use.key)
                self.ctx.log.warning(f"{use.key}: no temperature sensor found under {HWMON}")
        return found

    def read(self, use: UseRecord) -> float | None:
        found = self.sensor(use)
        if found is None:
            self._found.pop(use.key, None)  # look again next time: it may appear
            return None
        try:
            degrees = celsius(found[0].read_text(encoding="ascii"))
        except OSError, ValueError:
            self._found.pop(use.key, None)  # the chip moved or went away: find it by name again
            return None
        return to_fahrenheit(degrees) if self.fahrenheit(use) else degrees

    def value_texts(self, use: UseRecord, value: float) -> tuple[str, str, str]:
        unit = self.unit_of(use)
        word = "Fahrenheit" if unit == "°F" else "Celsius"
        number = round_half_up(value)
        shown = f"{number} {unit}"
        found = self._found.get(use.key)
        where = ""
        if found is not None:
            where = f" ({found[1]}{', ' + found[2] if found[2] else ''})"
        exact = f"{value:.1f} {unit}{where}"
        return shown, f"{number} degrees {word}", exact
