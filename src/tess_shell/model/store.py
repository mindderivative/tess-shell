"""The value store (TEL Integration > The Value Store).

``ctx.send`` may be called from any thread. The pair is queued; the loop collects the queue once
per turn, keeps the latest value of each key per use (coalescing), checks the type and returns what
changed. Only the loop thread reads or writes ``values``.
"""

from __future__ import annotations

import threading
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Any

from loguru import logger

Wake = Callable[[Callable[[], None]], None]
Listener = Callable[[list["Change"]], None]

_SCALARS = (str, int, float, bool)
QUEUE_WARN = 10_000  # distinct (use, key) values waiting for one flush before a warning


@dataclass(frozen=True, slots=True)
class Change:
    use: str
    key: str


def plain(value: object, depth: int = 0) -> bool:
    """Strings, numbers, booleans, and lists and dicts of those (Value Types, M2)."""
    if depth > 8:
        return False
    if isinstance(value, _SCALARS):
        return True
    if isinstance(value, list | tuple):
        return all(plain(v, depth + 1) for v in value)
    if isinstance(value, dict):
        return all(isinstance(k, str) and plain(v, depth + 1) for k, v in value.items())
    return False


def freeze(value: Any) -> Any:
    """A copy the sender cannot change later."""
    if isinstance(value, list | tuple):
        return [freeze(v) for v in value]
    if isinstance(value, dict):
        return {k: freeze(v) for k, v in value.items()}
    return value


@dataclass(slots=True)
class ValueStore:
    """``use`` is the instance key ``<Module>@<uid>``; a send with ``use=None`` reaches every use of
    the sending module."""

    on_change: Listener | None = None
    values: dict[str, dict[str, Any]] = field(default_factory=dict)
    _uses: dict[str, list[str]] = field(default_factory=dict)  # module -> use keys
    # what was sent since the last flush, by (module, use, key): the latest value of each, in the
    # order of the last send of each (so the queue is as long as the number of distinct keys, not
    # of sends: a module that sends in a loop between two turns of the loop cannot grow it)
    _queue: dict[tuple[str, str | None, str], Any] = field(default_factory=dict)
    _warned_long: bool = False
    _lock: threading.Lock = field(default_factory=threading.Lock)
    _wake: Wake | None = None
    _scheduled: bool = False
    # the uses that ended lately (an entry of a For, a Popup's): a send to one is not a mistake
    _ended: dict[str, None] = field(default_factory=dict)
    # whether a module's process has not answered yet (``modproc``): its first values are on the
    # way, so a slot that reads one is not yet an error. ``None``: every module is in this process
    settling: Callable[[str], bool] | None = None
    # the warnings that were held back for it: (use, name, text); the supervisor says the ones whose
    # name the module still has not sent when it has started
    deferred: list[tuple[str, str, str]] = field(default_factory=list)
    _after: list[Callable[[], None]] = field(default_factory=list)  # run after the next flush

    def add_use(self, module: str, use: str) -> None:
        self._ended.pop(use, None)
        uses = self._uses.setdefault(module, [])
        if use not in uses:
            uses.append(use)
        self.values.setdefault(use, {})

    def remove_use(self, use: str) -> None:
        for uses in self._uses.values():
            if use in uses:
                uses.remove(use)
        self.values.pop(use, None)
        self._ended[use] = None
        while len(self._ended) > 512:
            self._ended.pop(next(iter(self._ended)))

    def drop_module(self, module: str) -> None:
        """Forget the values of a module whose instance was replaced (Module Contract)."""
        for use in self._uses.get(module, ()):
            self.values[use] = {}

    def attach_loop(self, wake: Wake) -> None:
        """From now on a send wakes the loop with ``wake(callback)`` (``LoopHandle.call_soon``).
        Before this, sends wait for an explicit :meth:`flush`."""
        with self._lock:
            self._wake = wake
            pending = bool(self._queue) or bool(self._after)
            self._scheduled = pending
        if pending:
            wake(self._turn)

    def when_flushed(self, fn: Callable[[], None]) -> None:
        """Run ``fn`` on the loop thread after the next flush, which applies every value queued
        before this call (any thread). For a check that needs the values a module has sent so far
        to be in ``values``, not still in the queue."""
        with self._lock:
            self._after.append(fn)
            wake = self._wake
            schedule = wake is not None and not self._scheduled
            if schedule:
                self._scheduled = True
        if schedule and wake is not None:
            wake(self._turn)

    def send(self, module: str, use: str | None, key: str, value: object) -> None:
        """Queue one value. Thread-safe; never blocks."""
        if not isinstance(key, str) or not key:
            logger.error(f"module {module}: a send needs a key")
            return
        if not plain(value):
            logger.error(
                f"module {module}: the value for '{key}' is a {type(value).__name__}, "
                "not a string, number, boolean, list or dict; the last value stays"
            )
            return
        frozen = freeze(value)
        with self._lock:
            slot = (module, use, key)
            self._queue.pop(slot, None)  # a later send goes to the end: the order of writers holds
            self._queue[slot] = frozen
            if len(self._queue) > QUEUE_WARN and not self._warned_long:
                self._warned_long = True
                logger.warning(
                    f"module {module}: more than {QUEUE_WARN} different values wait for the loop "
                    "(nothing is dropped; the loop is slow or the module sends very many keys)"
                )
            wake = self._wake
            if wake is None or self._scheduled:
                return
            self._scheduled = True
        wake(self._turn)

    def _turn(self) -> None:
        changes = self.flush()
        if changes and self.on_change is not None:
            self.on_change(changes)

    def flush(self) -> list[Change]:
        """Loop thread: apply the queue, keeping the latest value per use and key."""
        with self._lock:
            queue, self._queue = self._queue, {}
            after, self._after = self._after, []
            self._scheduled = False
            self._warned_long = False
        before: dict[tuple[str, str], Any] = {}
        missing = object()
        for (module, use, key), value in queue.items():
            targets = [use] if use is not None else list(self._uses.get(module, ()))
            for target in targets:
                if target not in self.values:
                    if target in self._ended:
                        logger.debug(f"module {module}: {target} has ended; the value is dropped")
                    else:
                        logger.error(f"module {module}: unknown use {target}")
                    continue
                before.setdefault((target, key), self.values[target].get(key, missing))
                self.values[target][key] = value
        # a value sent and then sent back inside one turn is not a change
        changes = [
            Change(use, key)
            for (use, key), old in before.items()
            if old is missing or self.values[use][key] != old
        ]
        for hook in after:  # every value queued before the hook was asked for is in ``values``
            try:
                hook()
            except Exception:
                logger.opt(exception=True).error("a callback after a flush raised")
        return changes

    def snapshot(self, use: str) -> Mapping[str, Any]:
        return self.values.get(use, {})
