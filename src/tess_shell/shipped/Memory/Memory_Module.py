"""The Memory meter: the share of RAM that ``MemAvailable`` says is in use."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from tess_shell import Module
from tess_shell.modules.meter import MeterMixin
from tess_shell.modules.sampling import human_bytes, memory_used, parse_meminfo

if TYPE_CHECKING:
    from tess_shell.modules.context import UseRecord

MEMINFO = Path("/proc/meminfo")


class Memory(MeterMixin, Module):
    default_label = "Memory"

    def __init__(self) -> None:
        super().__init__()
        self._total: dict[str, str] = {}

    def read(self, use: UseRecord) -> float | None:
        used, total = memory_used(parse_meminfo(MEMINFO.read_text(encoding="ascii")))
        if total <= 0:
            return None
        self._total[use.key] = f"({human_bytes(used)} of {human_bytes(total)})"
        return 100.0 * used / total

    def total_text(self, use: UseRecord) -> str:
        return self._total.get(use.key, "")
