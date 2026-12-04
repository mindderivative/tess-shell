"""The Disk meter: the share of the file system of ``Mount`` that is used, as ``df`` counts it."""

from __future__ import annotations

from typing import TYPE_CHECKING

from tess_shell import Module
from tess_shell.modules.meter import MeterMixin
from tess_shell.modules.sampling import disk_used, human_bytes

if TYPE_CHECKING:
    from tess_shell.modules.context import UseRecord


class Disk(MeterMixin, Module):
    default_label = "Disk"

    def __init__(self) -> None:
        super().__init__()
        self._total: dict[str, str] = {}

    def mount(self, use: UseRecord) -> str:
        return str(use.params.get("Mount") or "/")

    def read(self, use: UseRecord) -> float | None:
        used, total = disk_used(self.mount(use))  # a failing mount is "no value" (the thread logs)
        if total <= 0:
            return None
        self._total[use.key] = f"({human_bytes(used)} of {human_bytes(total)})"
        return 100.0 * used / total

    def total_text(self, use: UseRecord) -> str:
        return self._total.get(use.key, "")
