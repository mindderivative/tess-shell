"""The Lock_Keys_OSD module's work (More OSD Modules, Build Batch 1): the state of Caps Lock and
Num Lock read from the keyboards' LED files, ``/sys/class/leds/input*::capslock/brightness`` and
``input*::numlock``. The kernel does not tell a watcher when these change, so the module polls: a
thread of its own wakes every ``interval`` milliseconds while a use exists, reads two or more tiny
files, and sleeps again. The loop thread never reads a file. The directory is listed when the
thread starts, then again only every ``RELIST_SECONDS`` or when a read fails (a keyboard was
unplugged); the files stay open and are read with ``os.pread`` from offset 0, so a poll is a few
system calls and allocates almost nothing.

A key is on when any of its nodes reads above 0, so a second keyboard cannot hide the first. A
card shows only for a change of a key that was read on two polls in a row with the same set of
nodes: not for the first reading, not for a keyboard added or removed, not when the LEDs cannot be
read (no LED files, no ``/sys``, a virtual machine). In that last case one line is logged, without
any path or file name, and the module never raises. A key pressed twice inside one interval shows
nothing, since the value did not change between two polls.
"""

from __future__ import annotations

import os
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

from tess_shell.modules.osd import OsdMixin

if TYPE_CHECKING:
    from tess_shell.modules.context import UseRecord

LED_ROOT = Path("/sys/class/leds")  # tests point it at a fake directory
KEYS = {"caps": "capslock", "num": "numlock"}  # the name in ``keys`` and the LED's suffix
TITLES = {"caps": "Caps Lock", "num": "Num Lock"}
DEFAULT_KEYS = "Caps, Num"
DEFAULT_INTERVAL = 1000
MIN_INTERVAL, MAX_INTERVAL = 100, 2000  # milliseconds
ICONS = frozenset({"lock", "lock-open-variant-outline"})
MAX_NODES = 64  # more than any machine has: a bound on what a directory can make us read
RELIST_SECONDS = 5.0  # how often the directory is listed again (a plugged-in keyboard shows then)
BITS = {"caps": 1, "num": 2}  # a reading's low bits: the key is on
NO_READING = -1  # no LED can be read


@dataclass(frozen=True, slots=True)
class Reading:
    """One poll: the LED nodes that were read and whether each key is on."""

    nodes: frozenset[str]
    on: tuple[tuple[str, bool], ...]  # ("caps", True), ("num", False)

    def is_on(self, key: str) -> bool:
        return dict(self.on)[key]


def parse_keys(text: Any) -> list[str]:
    """``"Caps, Num"`` as ``["caps", "num"]``, in the order written, no repeats. ``ValueError``
    for an unknown name or an empty list."""
    names: list[str] = []
    for part in str(text).split(","):
        word = part.strip().lower()
        if not word:
            continue
        key = {"caps": "caps", "capslock": "caps", "num": "num", "numlock": "num"}.get(word)
        if key is None:
            raise ValueError(f"keys names {part.strip()!r}; the keys are Caps and Num")
        if key not in names:
            names.append(key)
    if not names:
        raise ValueError("keys names no key; write Caps, Num or both")
    return names


class LedReader:
    """The lock LEDs' files, kept open. Used on one thread only (the poll thread).

    :meth:`poll` returns one int: ``generation << 2 | caps | num << 1``, or ``NO_READING``. The
    generation counts the changes of the set of nodes, so two readings with the same generation
    saw the same keyboards. The directory is listed on the first poll, every ``RELIST_SECONDS``,
    when ``LED_ROOT`` changes and when a read fails; the files are read with ``os.pread`` from
    offset 0 (a sysfs file gives its value again from there). No path is ever logged.
    """

    def __init__(self, root: Path | None = None) -> None:
        self.fixed = root  # none: follow ``LED_ROOT`` (tests move it)
        self.root: Path | None = None  # the directory last listed
        self.slots: list[tuple[int, int]] = []  # (open file, the bit it sets)
        self.names: tuple[str, ...] = ()
        self.nodes: frozenset[str] = frozenset()
        self.generation = 0
        self.due = 0.0  # the clock time of the next listing
        self.broken = True  # a read failed (or none was made yet): list again

    def close(self) -> None:
        slots, self.slots = self.slots, []
        for fd, _ in slots:
            try:
                os.close(fd)
            except OSError:
                pass
        self.broken = True

    def relist(self) -> None:
        """List the directory and open what can be read; a changed set is a new generation."""
        self.close()
        base = self.root = self.fixed if self.fixed is not None else LED_ROOT
        self.due = time.monotonic() + RELIST_SECONDS
        self.broken = False
        try:
            listing = os.listdir(base)
        except OSError:
            listing = []
        names: list[str] = []
        for name in sorted(listing)[: MAX_NODES * 8]:
            if not name.startswith("input") or len(names) >= MAX_NODES:
                continue
            for key, suffix in KEYS.items():
                if not name.endswith(f"::{suffix}"):
                    continue
                try:
                    fd = os.open(str(base / name / "brightness"), os.O_RDONLY | os.O_CLOEXEC)
                except OSError:
                    continue  # a node that went away is left out
                try:
                    int(os.pread(fd, 16, 0))
                except OSError, ValueError:
                    os.close(fd)  # one that answers nonsense is left out as well
                    continue
                self.slots.append((fd, BITS[key]))
                names.append(name)
        found = tuple(names)
        if found != self.names:
            self.names = found
            self.nodes = frozenset(found)
            self.generation += 1

    def poll(self) -> int:
        for _ in range(2):
            if (
                self.broken
                or (self.fixed if self.fixed is not None else LED_ROOT) is not self.root
                or time.monotonic() >= self.due
            ):
                self.relist()
            if not self.slots:
                return NO_READING
            mask = 0
            try:
                for fd, bit in self.slots:
                    if int(os.pread(fd, 16, 0)) > 0:
                        mask |= bit
            except OSError, ValueError:
                self.broken = True  # unplugged, or nonsense: list again at once, once
                continue
            return self.generation << 2 | mask
        return NO_READING


def read_leds(root: Path | None = None) -> Reading | None:
    """Read every lock LED under ``root`` once; ``None`` when no node can be read (nothing is
    raised). The module itself uses a :class:`LedReader`."""
    reader = LedReader(root)
    try:
        got = reader.poll()
        if got == NO_READING:
            return None
        return Reading(reader.nodes, tuple((k, bool(got & b)) for k, b in BITS.items()))
    finally:
        reader.close()


def values(reading: Reading, changed: list[str]) -> dict[str, Any]:
    """What the card shows for the keys that changed (and are asked for): a line for each."""
    lines = {
        key: f"{TITLES[key]} {'on' if reading.is_on(key) else 'off'}" if key in changed else ""
        for key in KEYS
    }
    shown = [lines[k] for k in KEYS if lines[k]]
    any_on = any(reading.is_on(k) for k in changed)
    return {
        "caps": reading.is_on("caps"),
        "num": reading.is_on("num"),
        "caps_line": lines["caps"],
        "num_line": lines["num"],
        "readout": ", ".join(shown),
        "icon": "lock" if any_on else "lock-open-variant-outline",
        "label": ", ".join(shown) or "Lock keys",
    }


class LockKeysMixin(OsdMixin):
    NAME = "Lock_Keys_OSD"

    def __init__(self) -> None:
        super().__init__()
        self.baseline: int | None = None  # the poll thread reads and writes it
        self.thread: threading.Thread | None = None
        self.wake = threading.Event()  # set: the thread is to end
        self.said = False  # the "cannot be read" line is logged once

    def validate_use(self, use: UseRecord) -> None:
        super().validate_use(use)
        parse_keys(use.params.get("keys", DEFAULT_KEYS))
        interval = use.params.get("interval", DEFAULT_INTERVAL)
        if not isinstance(interval, int | float) or not MIN_INTERVAL <= interval <= MAX_INTERVAL:
            raise ValueError(
                f"interval is {interval}; it must be from {MIN_INTERVAL} to {MAX_INTERVAL} "
                "(milliseconds)"
            )

    def start(self) -> None:
        for key, value in values(
            Reading(frozenset(), (("caps", False), ("num", False))), []
        ).items():
            self.ctx.send(key, value)
        self.ensure_polling()

    def stop(self) -> None:
        self.halt()

    def use_added(self, use: UseRecord) -> None:
        super().use_added(use)
        self.ensure_polling()

    def use_removed(self, use: UseRecord) -> None:
        super().use_removed(use)
        if not self.ctx.uses:
            self.halt()

    # -- the poll (its own thread) ----------------------------------------------------------------

    def ensure_polling(self) -> None:
        """One thread while a use exists, none otherwise."""
        if self.thread is not None and self.thread.is_alive() or not self.ctx.uses:
            return
        self.wake = threading.Event()
        self.baseline = None  # the first reading of a new thread is a first reading
        self.thread = threading.Thread(
            target=self.run, args=(self.wake,), name="lock-keys-poll", daemon=True
        )
        self.thread.start()

    def halt(self) -> None:
        self.wake.set()
        thread, self.thread = self.thread, None
        if thread is not None and thread is not threading.current_thread():
            thread.join(timeout=1.0)

    def run(self, stop: threading.Event) -> None:
        reader = LedReader()
        try:
            while not stop.is_set():
                try:
                    self.poll(reader)
                except Exception as exc:  # never let the poll end on a surprise
                    self.ctx.log.debug(f"lock keys: a poll failed ({type(exc).__name__})")
                if stop.wait(self.interval() / 1000):
                    return
        finally:
            reader.close()  # the files are closed by the thread that opened them

    def interval(self) -> float:
        wanted = [
            float(u.params.get("interval", DEFAULT_INTERVAL)) for u in list(self.ctx.uses.values())
        ]
        return min(wanted) if wanted else float(DEFAULT_INTERVAL)

    def poll(self, reader: LedReader) -> None:
        now = reader.poll()
        before, self.baseline = self.baseline, (now if now != NO_READING else None)
        if now == NO_READING:
            if not self.said:
                self.said = True
                self.ctx.log.info("lock keys: no keyboard lock LED can be read; no card is shown")
            return
        self.said = False
        if before is None or before >> 2 != now >> 2:
            return  # a first reading, or a keyboard added or removed: the new baseline
        diff = (before ^ now) & 3
        if not diff:
            return
        changed = [k for k, bit in BITS.items() if diff & bit]
        reading = Reading(reader.nodes, tuple((k, bool(now & b)) for k, b in BITS.items()))
        shown: list[UseRecord] = []
        for use in list(self.ctx.uses.values()):
            asked = parse_keys(use.params.get("keys", DEFAULT_KEYS))
            mine = [k for k in changed if k in asked]
            if not mine:
                continue
            for key, value in values(reading, mine).items():  # the values first, then the Panel
                self.ctx.send(key, value, use)
            shown.append(use)
        if shown:
            self.ctx.call_soon(lambda: self.reveal(shown))
