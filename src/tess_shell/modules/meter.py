"""The resource meters (CPU, Memory, Disk): what a reading becomes on screen, and the module base
that samples it on a thread of its own.

The words and rules are the UX spec "Resource Meter": a level (``OK``, ``WARNING``, ``CRITICAL``,
``UNKNOWN``) from ``Warn_At`` and ``Critical_At`` (a value equal to a threshold is at that level,
the comparison uses the value as read, not as rounded), a value text rounded half up with its unit
(``37 %``) or an en dash, an accessible name that speaks ``%`` as ``percent`` and adds the level
only for WARNING and CRITICAL, a tooltip with one decimal, and one polite announcement when the
level changes (never for the first level after start, never for a change of the value alone).

Everything that is a decision is a pure function here; :class:`MeterModule` is the thread.
"""

from __future__ import annotations

import math
import threading
from collections.abc import Mapping
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from tess_shell.modules.context import ModuleContext, UseRecord

DASH = "\u2013"  # the en dash of an absent value
OK, WARNING, CRITICAL, UNKNOWN = "OK", "WARNING", "CRITICAL", "UNKNOWN"
LEVELS = (OK, WARNING, CRITICAL, UNKNOWN)
DEFAULT_WARN, DEFAULT_CRITICAL = 75.0, 90.0
MIN_INTERVAL, DEFAULT_INTERVAL = 0.5, 2.0


@dataclass(frozen=True, slots=True)
class Range:
    """The numbers of one meter, made valid: ``Max`` above ``Min``, ``Warn_At`` not above
    ``Critical_At``. ``problems`` are the one-time log lines for what was replaced."""

    minimum: float
    maximum: float
    warn: float
    critical: float
    problems: tuple[str, ...] = ()


def sanitize(minimum: float, maximum: float, warn: float, critical: float) -> Range:
    """Use the defaults for an invalid pair, as the spec says (``Max`` at or below ``Min`` gives 0
    and 100; ``Warn_At`` above ``Critical_At`` gives 75 and 90); equal thresholds are valid."""
    problems: list[str] = []
    if maximum <= minimum:
        problems.append(f"Max ({maximum:g}) is not above Min ({minimum:g}): using 0 and 100")
        minimum, maximum = 0.0, 100.0
    if warn > critical:
        problems.append(f"Warn_At ({warn:g}) is above Critical_At ({critical:g}): using 75 and 90")
        warn, critical = DEFAULT_WARN, DEFAULT_CRITICAL
    return Range(minimum, maximum, warn, critical, tuple(problems))


def level_of(value: float | None, warn: float, critical: float) -> str:
    """The level of a value: CRITICAL from ``critical`` up, else WARNING from ``warn`` up, else OK;
    UNKNOWN for no value (or one that is not a number)."""
    if value is None or isinstance(value, bool) or not math.isfinite(value):
        return UNKNOWN
    if value >= critical:
        return CRITICAL
    if value >= warn:
        return WARNING
    return OK


def round_half_up(value: float) -> int:
    return math.floor(value + 0.5)


def one_decimal(value: float) -> str:
    """One decimal, a trailing ``.0`` dropped (``37.4``, ``92``)."""
    text = f"{value:.1f}"
    return text[:-2] if text.endswith(".0") else text


def spoken_unit(unit: str) -> str:
    return "percent" if unit == "%" else unit


def position(value: float, minimum: float, maximum: float) -> float:
    """Where ``value`` is between the ends of the track, 0 to 1 (clamped)."""
    return min(max((value - minimum) / (maximum - minimum), 0.0), 1.0)


def mark(threshold: float, minimum: float, maximum: float) -> float:
    """Where a threshold's tick sits on the track, 0 to 1, or -1 when it is not inside the open
    range (no mark is drawn)."""
    if not minimum < threshold < maximum:
        return -1.0
    return (threshold - minimum) / (maximum - minimum)


def derive(
    label: str,
    value: float | None,
    unit: str,
    rng: Range,
    *,
    total_text: str = "",
    texts: tuple[str, str, str] | None = None,
) -> dict[str, Any]:
    """Every value the layout shows for one reading.

    ``total_text`` is what a unit other than ``%`` reads against (``"of 512 GB"`` in the tooltip).
    ``texts`` is the value as ``(shown, spoken, exact)`` for a meter whose unit changes with the
    value (a speed: ``1.2 MB/s``); with none, the value is a number of ``unit``.
    """
    level = level_of(value, rng.warn, rng.critical)
    if value is None or level == UNKNOWN:
        shown = DASH
        name = f"{label} unknown" if label else "unknown"
        tooltip = f"{label}: no value" if label else "no value"
        fill = 0.0
    else:
        if texts is not None:
            shown, said, exact = texts
        else:
            number = round_half_up(value)
            shown = f"{number} {unit}".strip()
            said = f"{number} {spoken_unit(unit)}".strip()
            exact = f"{one_decimal(value)} {unit}".strip()
        word = {WARNING: ", warning", CRITICAL: ", critical"}.get(level, "")
        name = f"{label} {said}{word}".strip()
        tooltip = f"{label} {exact}{(' ' + total_text) if total_text else ''}{word}".strip()
        fill = position(value, rng.minimum, rng.maximum)
    return {
        "label": label,
        "value_text": shown,
        "fill": fill,
        "level": level,
        "ok": level == OK,
        "warning": level == WARNING,
        "critical": level == CRITICAL,
        "unknown": level == UNKNOWN,
        "warn_mark": mark(rng.warn, rng.minimum, rng.maximum),
        "critical_mark": mark(rng.critical, rng.minimum, rng.maximum),
        "name": name,
        "tooltip": tooltip,
    }


def announcement(derived: Mapping[str, Any], before: str | None) -> str | None:
    """The polite announcement for a change of level, or ``None``: none for the first level after
    start (``before`` is ``None``), none while the level is the same, and none into or out of
    UNKNOWN (no value is not news). The text is the name, with ``, normal`` for a return to OK."""
    level = derived["level"]
    if before is None or level == before or UNKNOWN in (level, before):
        return None
    text = str(derived["name"])
    return f"{text}, normal" if level == OK else text


class MeterMixin:
    """What a module that samples one number every ``Interval`` seconds on a thread of its own
    (never the loop thread) needs: its start, stop and uses, sending what :func:`derive` makes. The
    module is ``class CPU(MeterMixin, Module)`` (the mixin first, so these methods win over the
    no-op ones of ``Module``; the module's own class still extends ``Module`` directly, which is
    what the reader of a module's source looks for) and gives ``read`` (called on the thread;
    ``None`` when it cannot read) and the defaults.

    Params of a use (names are the UX spec's, but ``Display`` for its ``Style``, which is the block
    key of a module call): ``Label``, ``Display`` (``TEXT`` or ``BAR``), ``Warn_At``,
    ``Critical_At`` and ``Interval`` (seconds, at least 0.5)."""

    ctx: ModuleContext
    default_label = ""
    unit = "%"
    minimum = 0.0
    maximum = 100.0

    def __init__(self) -> None:
        self._threads: dict[str, tuple[threading.Event, threading.Thread]] = {}
        self._levels: dict[str, str | None] = {}
        self._sent: dict[str, dict[str, Any]] = {}  # per use: what the layout was last given
        self._lock = threading.Lock()

    # -- what a subclass says --------------------------------------------------------------------

    def read(self, use: UseRecord) -> float | None:
        raise NotImplementedError

    def total_text(self, use: UseRecord) -> str:
        """Text after the exact value in the tooltip (``of 512 GB``); empty for none."""
        return ""

    def value_texts(self, use: UseRecord, value: float) -> tuple[str, str, str] | None:
        """The value as ``(shown, spoken, exact)`` when its unit changes with it (a speed);
        ``None`` for a number of ``unit``."""
        return None

    def sample_label(self, use: UseRecord) -> str:
        label = use.params.get("Label")
        return str(label) if label else self.default_label

    # -- the uses --------------------------------------------------------------------------------

    def validate_use(self, use: UseRecord) -> None:
        interval = use.params.get("Interval")
        if isinstance(interval, int | float) and interval < MIN_INTERVAL:
            raise ValueError(
                f"Interval is {interval:g}; it must be at least {MIN_INTERVAL:g} seconds"
            )
        style = use.params.get("Display")
        if style not in (None, "TEXT", "BAR"):
            raise ValueError(f"Display is {style!r}; it is TEXT or BAR")

    def range_of(self, use: UseRecord) -> Range:
        def number(key: str, default: float) -> float:
            value = use.params.get(key)
            return float(value) if isinstance(value, int | float) else default

        return sanitize(
            number("Min", self.minimum),
            number("Max", self.maximum),
            number("Warn_At", DEFAULT_WARN),
            number("Critical_At", DEFAULT_CRITICAL),
        )

    def start(self) -> None:
        # the uses that exist at start are in ``ctx.uses``; ``use_added`` is for the ones that come
        for use in list(self.ctx.uses.values()):
            self.use_added(use)

    def use_added(self, use: UseRecord) -> None:
        rng = self.range_of(use)
        with self._lock:
            self._sent.pop(use.key, None)  # a use that is new has none of its values yet
        for problem in rng.problems:
            self.ctx.log.warning(f"{use.key}: {problem}")
        self._publish(use, None, rng)
        interval = use.params.get("Interval")
        seconds = float(interval) if isinstance(interval, int | float) else DEFAULT_INTERVAL
        stop = threading.Event()
        thread = threading.Thread(
            target=self._loop, args=(use, rng, max(seconds, MIN_INTERVAL), stop), daemon=True
        )
        with self._lock:
            self._threads[use.key] = (stop, thread)
        thread.start()

    def use_removed(self, use: UseRecord) -> None:
        with self._lock:
            found = self._threads.pop(use.key, None)
            self._levels.pop(use.key, None)
            self._sent.pop(use.key, None)
        if found is not None:
            found[0].set()

    def stop(self) -> None:
        with self._lock:
            threads, self._threads = list(self._threads.values()), {}
        for event, _ in threads:
            event.set()
        for _, thread in threads:
            thread.join(timeout=2)

    # -- the thread ------------------------------------------------------------------------------

    def _loop(self, use: UseRecord, rng: Range, seconds: float, stop: threading.Event) -> None:
        while not stop.is_set():
            try:
                value = self.read(use)
            except Exception as exc:  # a failed read is "no value", not a dead meter
                self.ctx.log.debug(f"{use.key}: could not read ({exc})")
                value = None
            if stop.is_set():
                return
            self._publish(use, value, rng)
            stop.wait(seconds)

    @staticmethod
    def _visible(use: UseRecord, derived: dict[str, Any]) -> dict[str, Any]:
        """What the layout can show: the fill is drawn by the ``BAR`` display only, so a ``TEXT``
        meter is given the one value (the face's default) and the float that moves with every
        reading does not reach it."""
        if use.params.get("Display") == "BAR":
            return derived
        return {**derived, "fill": 0.0}

    def _publish(self, use: UseRecord, value: float | None, rng: Range) -> None:
        derived = derive(
            self.sample_label(use),
            value,
            self.unit,
            rng,
            total_text=self.total_text(use),
            texts=None if value is None else self.value_texts(use, value),
        )
        with self._lock:
            before = self._levels.get(use.key)
            first = use.key not in self._levels
            self._levels[use.key] = derived["level"] if value is not None else before
            sent = self._sent.setdefault(use.key, {})
            changed = {
                key: item
                for key, item in self._visible(use, derived).items()
                if key not in sent or sent[key] != item
            }
            sent.update(changed)
        # a reading that changes nothing the layout shows costs no send, so no repaint
        for key, item in changed.items():
            self.ctx.send(key, item, use=use)
        if value is None:
            return
        said = announcement(derived, None if first or before is None else before)
        if said:
            try:
                self.ctx.announce(said, use=use)
            except Exception as exc:  # saying a level must never stop the meter
                self.ctx.log.debug(f"{use.key}: could not announce ({exc})")
