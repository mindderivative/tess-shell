"""The Monitor module's base: one poller for each JSON source, shared by every field that reads it.

``Monitor { Source: "http://host:9100/status.json", Source_Path: "/cpu/percent", Label: "CPU" }`` is
one field (UX spec Monitor Field); two fields with the same ``Source`` share one request each
interval. The poller runs on a thread of its own, never the loop thread: it fetches, and every few
seconds (the age text steps by 10 s) it works out each field again and sends what changed.

The module is ``class Monitor(MonitorMixin, Module)`` (the mixin first; the class still extends
``Module`` directly, which the reader of a module's source looks for).
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from tess_shell.modules import jsonsource as J

if TYPE_CHECKING:
    from tess_shell.modules.context import ModuleContext, UseRecord

DEFAULT_INTERVAL = 10.0  # seconds between two requests
MIN_INTERVAL = 1.0
TICK = 5.0  # the longest wait of the thread: the age text and STALE are worked out this often


@dataclass(slots=True)
class _Field:
    use: UseRecord
    announcer: J.Announcer = field(default_factory=J.Announcer)
    sent: dict[str, Any] = field(default_factory=dict)


class _Poller:
    def __init__(self, source: str) -> None:
        self.source = source
        self.fields: dict[str, _Field] = {}
        self.stop = threading.Event()
        self.thread: threading.Thread | None = None
        self.document: Any = None
        self.read_ok = False
        self.last_ok: float | None = None  # monotonic time of the last successful read
        self.interval = DEFAULT_INTERVAL


def _number(use: UseRecord, key: str, default: float) -> float:
    value = use.params.get(key)
    return (
        float(value) if isinstance(value, int | float) and not isinstance(value, bool) else default
    )


def _text(use: UseRecord, key: str, default: str = "") -> str:
    value = use.params.get(key)
    return value if isinstance(value, str) else default


class MonitorMixin:
    ctx: ModuleContext

    def __init__(self) -> None:
        self._pollers: dict[str, _Poller] = {}
        self._by_use: dict[str, str] = {}  # use key -> source
        self._lock = threading.Lock()

    # -- the uses --------------------------------------------------------------------------------

    def validate_use(self, use: UseRecord) -> None:
        source = _text(use, "Source")
        if not source:
            raise ValueError(
                "Source is empty: give a URL (http or https) or the path of a JSON file"
            )
        path = _text(use, "Source_Path")
        if path and not path.startswith("/"):
            raise ValueError(f"Source_Path {path!r} is not a JSON pointer: it starts with /")
        fmt = _text(use, "Format", "AUTO")
        if fmt not in J.FORMATS:
            raise ValueError(f"Format is {fmt!r}; it is one of {', '.join(J.FORMATS)}")
        if _number(use, "Interval", DEFAULT_INTERVAL) < MIN_INTERVAL:
            raise ValueError(f"Interval must be at least {MIN_INTERVAL:g} seconds")
        if _number(use, "Stale_After_Ms", 30000.0) < 0:
            raise ValueError("Stale_After_Ms is 0 (never stale) or more")

    def start(self) -> None:
        for use in list(self.ctx.uses.values()):
            self.use_added(use)

    def use_added(self, use: UseRecord) -> None:
        source = _text(use, "Source")
        with self._lock:
            poller = self._pollers.get(source)
            if poller is None:
                poller = self._pollers[source] = _Poller(source)
            poller.fields[use.key] = _Field(use)
            self._by_use[use.key] = source
            poller.interval = min(
                _number(f.use, "Interval", DEFAULT_INTERVAL) for f in poller.fields.values()
            )
            first = poller.thread is None
            if first and source:
                poller.thread = threading.Thread(target=self._run, args=(poller,), daemon=True)
        self._publish_field(poller, poller.fields[use.key], time.monotonic())
        if first and source and poller.thread is not None:
            self.ctx.log.info(f"Monitor: reading {source} every {poller.interval:g} s")
            poller.thread.start()

    def use_removed(self, use: UseRecord) -> None:
        stop: threading.Event | None = None
        with self._lock:
            source = self._by_use.pop(use.key, None)
            poller = self._pollers.get(source) if source is not None else None
            if poller is not None:
                poller.fields.pop(use.key, None)
                if not poller.fields:
                    stop = poller.stop
                    del self._pollers[source or ""]
        if stop is not None:
            stop.set()

    def stop(self) -> None:
        with self._lock:
            pollers, self._pollers = list(self._pollers.values()), {}
        for poller in pollers:
            poller.stop.set()
        for poller in pollers:
            if poller.thread is not None:
                poller.thread.join(timeout=2)

    # -- the thread ------------------------------------------------------------------------------

    def _run(self, poller: _Poller) -> None:
        due = 0.0
        while not poller.stop.is_set():
            now = time.monotonic()
            if now >= due:
                try:
                    poller.document = J.fetch(poller.source)
                    poller.read_ok, poller.last_ok = True, time.monotonic()
                except J.SourceError as exc:
                    if poller.read_ok or due == 0.0:
                        self.ctx.log.debug(f"Monitor: {poller.source} could not be read ({exc})")
                    poller.read_ok = False
                except Exception as exc:  # a reader that raises is a source that cannot be read
                    self.ctx.log.debug(f"Monitor: {poller.source}: {exc!r}")
                    poller.read_ok = False
                due = time.monotonic() + poller.interval
            if poller.stop.is_set():
                return
            now = time.monotonic()
            with self._lock:
                fields = list(poller.fields.values())
            for one in fields:
                self._publish_field(poller, one, now)
            poller.stop.wait(max(0.5, min(TICK, due - time.monotonic())))

    def _publish_field(self, poller: _Poller, one: _Field, now: float) -> None:
        use = one.use
        status = J.status_of(
            poller.read_ok, poller.last_ok, now, _number(use, "Stale_After_Ms", 30000.0)
        )
        value = (
            J.pointer(poller.document, _text(use, "Source_Path"))
            if poller.read_ok or (poller.last_ok is not None)
            else None
        )
        shown = J.show(
            value,
            _text(use, "Format", "AUTO"),
            time.time(),
            divisor=_number(use, "Divisor", 1.0),
            decimals=int(_number(use, "Decimals", -1)),
            true_text=_text(use, "True_Text", "Yes"),
            false_text=_text(use, "False_Text", "No"),
        )
        label = _text(use, "Label")
        derived = J.derive(
            label=label,
            source=_text(use, "Source_Path") or _text(use, "Source"),
            host=J.source_host(_text(use, "Source")),
            unit=_text(use, "Unit"),
            shown=shown,
            status=status,
            last_ok=poller.last_ok,
            now=now,
        )
        for key, item in derived.items():
            if one.sent.get(key) != item or key not in one.sent:
                one.sent[key] = item
                self.ctx.send(key, item, use=use)
        said = one.announcer.update(
            status, shown.present, label or _text(use, "Source_Path") or _text(use, "Source"), now
        )
        if said:
            try:
                self.ctx.announce(said, use=use)
            except Exception as exc:  # saying it must never stop the poller
                self.ctx.log.debug(f"{use.key}: could not announce ({exc})")
