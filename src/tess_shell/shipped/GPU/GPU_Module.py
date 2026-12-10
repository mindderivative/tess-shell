"""The GPU meter: how busy the graphics card is, from ``gpu_busy_percent`` of an AMD card under
``/sys/class/drm`` (System Monitor Modules). Other vendors have no such file: no value and one
warning; no vendor program is ever run."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from tess_shell import Module
from tess_shell.modules.meter import MeterMixin
from tess_shell.modules.sampling import find_gpu_busy

if TYPE_CHECKING:
    from tess_shell.modules.context import UseRecord

DRM = Path("/sys/class/drm")


class GPU(MeterMixin, Module):
    default_label = "GPU"

    def __init__(self) -> None:
        super().__init__()
        self._file: dict[str, Path | None] = {}
        self._said: set[str] = set()

    def validate_use(self, use: UseRecord) -> None:
        super().validate_use(use)
        metric = use.params.get("Metric")
        if metric not in (None, "BUSY"):
            raise ValueError(f"Metric is {metric!r}; BUSY is the only one")

    def read(self, use: UseRecord) -> float | None:
        path = self._file.get(use.key)
        if path is None:
            path = find_gpu_busy(DRM, str(use.params.get("Card") or ""))
            self._file[use.key] = path
            if path is None and use.key not in self._said:
                self._said.add(use.key)
                self.ctx.log.warning(f"{use.key}: no gpu_busy_percent file under {DRM}")
        if path is None:
            self._file.pop(use.key, None)  # look again next time
            return None
        try:
            return min(max(float(path.read_text(encoding="ascii").strip()), 0.0), 100.0)
        except OSError, ValueError:
            self._file.pop(use.key, None)  # the card went away or answered nonsense
            return None
