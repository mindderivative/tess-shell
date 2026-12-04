"""The Monitor: one field of a JSON source (UX spec Monitor Field); the reading is in
``tess_shell.modules.monitor``."""

from __future__ import annotations

from tess_shell import Module
from tess_shell.modules.monitor import MonitorMixin


class Monitor(MonitorMixin, Module):
    pass
