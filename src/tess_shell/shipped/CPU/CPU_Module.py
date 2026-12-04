"""The CPU meter: the busy share of all cores between two reads of ``/proc/stat`` (0 to 100)."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from tess_shell import Module
from tess_shell.modules.meter import MeterMixin
from tess_shell.modules.sampling import CpuTimes, cpu_percent, parse_stat

if TYPE_CHECKING:
    from tess_shell.modules.context import UseRecord

STAT = Path("/proc/stat")


class CPU(MeterMixin, Module):
    default_label = "CPU"

    def __init__(self) -> None:
        super().__init__()
        self._before: dict[str, CpuTimes] = {}  # by use; only that use's thread touches its own

    def read(self, use: UseRecord) -> float | None:
        total, _cores = parse_stat(STAT.read_text(encoding="ascii"))
        before = self._before.get(use.key)
        self._before[use.key] = total
        return None if before is None else cpu_percent(before, total)
