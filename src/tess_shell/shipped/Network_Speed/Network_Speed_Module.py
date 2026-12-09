"""The Network_Speed meter: bytes a second received and sent, from two reads of ``/proc/net/dev``
(System Monitor Modules). The unit changes with the speed, so its texts are its own; the level is
off unless ``Warn_At`` or ``Critical_At`` is set."""

from __future__ import annotations

import math
import time
from pathlib import Path
from typing import TYPE_CHECKING

from tess_shell import Module
from tess_shell.modules.meter import MeterMixin, Range, sanitize
from tess_shell.modules.sampling import human_speed, parse_net_dev, physical_interfaces, speed

if TYPE_CHECKING:
    from tess_shell.modules.context import UseRecord

NET_DEV = Path("/proc/net/dev")
SYS_NET = "/sys/class/net"
DEFAULT_MAX = 100_000_000.0  # bytes a second at which a bar is full: 100 MB/s
DIRECTIONS = ("DOWN", "UP", "BOTH")


class Network_Speed(MeterMixin, Module):
    default_label = "Network"
    unit = "B/s"
    maximum = DEFAULT_MAX

    def __init__(self) -> None:
        super().__init__()
        # by use; only that use's thread touches its own entry
        self._before: dict[str, tuple[float, int, int]] = {}
        self._rates: dict[str, tuple[float, float]] = {}

    def validate_use(self, use: UseRecord) -> None:
        super().validate_use(use)
        direction = use.params.get("Direction")
        if direction not in (None, *DIRECTIONS):
            raise ValueError(f"Direction is {direction!r}; it is DOWN, UP or BOTH")

    def range_of(self, use: UseRecord) -> Range:
        """A speed has no natural 100 and a high one is not bad: without ``Warn_At`` or
        ``Critical_At`` (both 0, the default) there is no level, the item is always OK."""
        found = sanitize(
            0.0,
            self._number(use, "Max", DEFAULT_MAX),
            self._number(use, "Warn_At", 0.0),
            self._number(use, "Critical_At", 0.0),
        )
        if found.warn == 0 and found.critical == 0:
            return Range(found.minimum, found.maximum, math.inf, math.inf, found.problems)
        return found

    @staticmethod
    def _number(use: UseRecord, key: str, default: float) -> float:
        value = use.params.get(key)
        return float(value) if isinstance(value, int | float) else default

    def counters(self, use: UseRecord) -> tuple[int, int] | None:
        """Bytes received and sent so far by the interface asked for, or by every physical one;
        ``None`` when the interface asked for is not there."""
        table = parse_net_dev(NET_DEV.read_text(encoding="ascii"))
        wanted = str(use.params.get("Interface") or "")
        if wanted:
            if wanted not in table:
                return None
            names = [wanted]
        else:
            names = physical_interfaces(list(table), SYS_NET)
        return sum(table[n][0] for n in names), sum(table[n][1] for n in names)

    def read(self, use: UseRecord) -> float | None:
        at = time.monotonic()
        found = self.counters(use)
        if found is None:  # the interface went away: no value until it returns
            self._before.pop(use.key, None)
            self._rates.pop(use.key, None)
            return None
        down, up = found
        before = self._before.get(use.key)
        self._before[use.key] = (at, down, up)
        if before is None:
            return None
        seconds = at - before[0]
        rx, tx = speed(before[1], down, seconds), speed(before[2], up, seconds)
        if rx is None or tx is None:  # a counter went down: this sample is dropped
            self._rates.pop(use.key, None)
            return None
        self._rates[use.key] = (rx, tx)
        direction = str(use.params.get("Direction") or "DOWN")
        return {"DOWN": rx, "UP": tx}.get(direction, max(rx, tx))

    def value_texts(self, use: UseRecord, value: float) -> tuple[str, str, str]:
        rx, tx = self._rates.get(use.key, (value, value))
        direction = str(use.params.get("Direction") or "DOWN")
        if direction == "BOTH":
            shown = f"\u2193 {human_speed(rx)} \u2191 {human_speed(tx)}"
            said = f"download {human_speed(rx)}, upload {human_speed(tx)}"
        else:
            word = "download" if direction == "DOWN" else "upload"
            shown = human_speed(value)
            said = f"{word} {shown}"
        said = said.replace("/s", " per second")
        return shown, said, shown
