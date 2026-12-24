"""The Brightness module's logind fallback (Brightness Module > The logind fallback): for a machine
without PowerDevil. It reads ``/sys/class/backlight`` on a worker thread and sets the level with
``Session.SetBrightness``. It is imported only when it is the source, it keeps no watch and no timer
and it does not poll: the level is read when it starts, when the popup opens, before a step and once
after each of the module's own sets (not between the sets of a drag).

Every coroutine here runs on the D-Bus service thread; results reach the module on the loop with
``ctx.call_soon`` as calls of its ``logind_*`` methods, which drop those of a fallback that has
been replaced."""

from __future__ import annotations

import asyncio
import math
import os
from collections.abc import Callable
from pathlib import Path
from typing import Any, NamedTuple

LOGIND = "org.freedesktop.login1"
MANAGER_PATH = "/org/freedesktop/login1"
MANAGER = "org.freedesktop.login1.Manager"
SESSION = "org.freedesktop.login1.Session"
DBUS = "org.freedesktop.DBus"
CALL_TIMEOUT = 5.0
BACKLIGHT = Path("/sys/class/backlight")
TYPE_ORDER = {"firmware": 0, "platform": 1, "raw": 2}  # the order the kernel documents


class Level(NamedTuple):
    raw: int
    maximum: int


def pick_device(root: Path) -> Path | None:
    """The backlight folder to use: by ``type`` (firmware, platform, raw), ties by name."""

    def rank(folder: Path) -> tuple[int, str]:
        try:
            kind = (folder / "type").read_text().strip()
        except OSError, ValueError:
            kind = ""
        return TYPE_ORDER.get(kind, len(TYPE_ORDER)), folder.name

    try:
        folders = [f for f in root.iterdir() if f.is_dir()]
    except OSError:
        return None
    return min(folders, key=rank, default=None)


def read_level(folder: Path) -> Level | None:
    """``brightness`` and ``max_brightness`` of the device, ``None`` when either cannot be read
    or the maximum is not above 0."""
    try:
        maximum = int((folder / "max_brightness").read_text())
        raw = int((folder / "brightness").read_text())
    except OSError, ValueError:
        return None
    return Level(raw, maximum) if maximum > 0 else None


def logind_raw(percent: float, maximum: int, floor_percent: float) -> int:
    """The raw value for ``percent``: never below ``floor_percent`` of the maximum rounded up (and
    at least 1 unless the floor is 0), never above the maximum."""
    floor = math.ceil(floor_percent * maximum / 100)
    if floor_percent > 0:
        floor = max(floor, 1)
    return min(max(round(percent * maximum / 100), floor, 0), maximum)


class LogindBacklight:
    """One run of the fallback. Made on the loop thread (the proxies are)."""

    def __init__(self, module: Any, root: Path) -> None:
        self.module = module
        self.ctx = module.ctx
        self.root = root
        system = self.ctx.dbus.system()
        self.daemon = system.proxy(DBUS, "/org/freedesktop/DBus", DBUS)
        self.manager = system.proxy(LOGIND, MANAGER_PATH, MANAGER, optional=True)
        self.system = system
        self.session: Any = None
        self.folder: Path | None = None
        self.maximum = 0
        self.lock = asyncio.Lock()  # one step or set at a time: each starts from the last one

    def run(self, coro: Any) -> None:
        self.system.run(coro)

    def post(self, call: Callable[..., None], *args: Any) -> None:
        self.ctx.call_soon(lambda: call(self, *args))

    async def start(self) -> None:
        """The device, the first level and the session; any that is missing ends the fallback."""
        try:
            self.folder = await asyncio.to_thread(pick_device, self.root)
            if self.folder is None:
                self.post(self.module.logind_unavailable, f"no backlight device in {self.root}")
                return
            level = await asyncio.to_thread(read_level, self.folder)
            if level is None:
                self.post(
                    self.module.logind_unavailable,
                    f"the brightness of {self.folder.name} cannot be read, or its "
                    "max_brightness is 0",
                )
                return
            owned = await self.daemon.call("NameHasOwner", [LOGIND], "s", timeout=CALL_TIMEOUT)
            if owned is not True:
                self.post(self.module.logind_unavailable, "logind is not on the system bus")
                return
            path = await self.manager.call(
                "GetSessionByPID", [os.getpid()], "u", timeout=CALL_TIMEOUT
            )
            self.session = self.system.proxy(LOGIND, str(path), SESSION, optional=True)
        except Exception as exc:
            self.post(
                self.module.logind_unavailable,
                f"logind gave no session ({type(exc).__name__}: {exc})",
            )
            return
        self.maximum = level.maximum
        self.post(self.module.logind_level, level, False)

    async def read(self) -> Level | None:
        assert self.folder is not None
        level = await asyncio.to_thread(read_level, self.folder)
        if level is None:
            self.post(self.module.logind_read_failed)
        else:
            self.maximum = level.maximum
        return level

    async def refresh(self, own: bool = False) -> None:
        """Read once and show it; ``own`` when it follows one of the module's sets."""
        level = await self.read()
        if level is not None:
            self.post(self.module.logind_level, level, own)

    async def set_raw(self, raw: int) -> None:
        from tess_shell.services.api import ServiceTimeout, ServiceUnavailable

        assert self.session is not None and self.folder is not None
        try:
            await self.session.call(
                "SetBrightness",
                ["backlight", self.folder.name, raw],
                "ssu",
                timeout=CALL_TIMEOUT,
            )
        except ServiceTimeout, ServiceUnavailable:
            self.post(self.module.logind_set_failed, "Could not change the brightness")
        except Exception:  # logind or polkit refused
            self.post(self.module.logind_set_failed, "Not allowed to change the brightness")
        else:
            self.post(self.module.logind_set_done)

    async def set_percent(self, percent: float, floor: float, final: bool) -> None:
        """A slider's set. The value is read back at the end of a drag only."""
        async with self.lock:
            await self.set_raw(logind_raw(percent, self.maximum, floor))
            if final:
                await self.refresh(own=True)

    async def step(self, delta: float, floor: float) -> None:
        """Read the level, then set ``delta`` percent from it. Nothing is sent when the level is
        already there, and a step down never raises a level below the floor."""
        async with self.lock:
            level = await self.read()
            if level is None:
                return
            self.post(self.module.logind_level, level, False)
            current = round(level.raw * 100 / level.maximum)
            raw = logind_raw(current + delta, level.maximum, floor)
            if raw == level.raw or (delta < 0 and raw > level.raw):
                return
            await self.set_raw(raw)
            await self.refresh(own=True)
