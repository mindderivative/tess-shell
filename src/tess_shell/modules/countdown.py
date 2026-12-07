"""The Stopwatch and the Timer: what they have in common (Stopwatch and Timer Modules).

A use holds a start time and the seconds already counted, never a counter that a tick adds to, so a
late tick, a stalled loop or a suspend cannot drift the value. The clock is ``CLOCK_BOOTTIME``
(a suspend counts, as it does for a kitchen timer), else the monotonic clock. The one-second tick
of the shared time source runs only while a use is running. Both modules extend ``Module`` directly
and keep their ``@action`` methods; the rest is here (:class:`CountingMixin`)."""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from tess_shell.modules.context import UseRecord
    from tess_shell.modules.ticks import Cancellable

IDLE, RUNNING, PAUSED, FINISHED = "IDLE", "RUNNING", "PAUSED", "FINISHED"
MAX_SECONDS = 359999  # 99:59:59
DEFAULT_DURATION = 300


def clock() -> float:
    """Seconds on a clock that keeps counting while the machine sleeps (else the monotonic one)."""
    boot = getattr(time, "CLOCK_BOOTTIME", None)
    return time.clock_gettime(boot) if boot is not None else time.monotonic()


@dataclass(slots=True)
class Count:
    """One use: ``base`` seconds counted before the current run, ``since`` when it began."""

    state: str = IDLE
    base: float = 0.0
    since: float = 0.0

    def elapsed(self, at: float) -> float:
        return self.base + (max(at - self.since, 0.0) if self.state == RUNNING else 0.0)

    def start(self, at: float) -> None:
        if self.state != RUNNING:
            self.state, self.since = RUNNING, at

    def pause(self, at: float) -> None:
        if self.state == RUNNING:
            self.base, self.state = self.elapsed(at), PAUSED

    def reset(self) -> None:
        self.state, self.base = IDLE, 0.0


def clock_text(seconds: int) -> str:
    """``MM:SS``, and ``H:MM:SS`` from one hour."""
    seconds = max(int(seconds), 0)
    hours, rest = divmod(seconds, 3600)
    minutes, secs = divmod(rest, 60)
    return f"{hours}:{minutes:02d}:{secs:02d}" if hours else f"{minutes:02d}:{secs:02d}"


def duration_of(value: Any) -> int:
    """A ``Duration`` param as whole seconds, 1 to 359999; ``ValueError`` otherwise."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("Duration is a number of seconds")
    if not 1 <= value <= MAX_SECONDS:
        raise ValueError(f"Duration is 1 to {MAX_SECONDS} seconds, not {value}")
    return int(value)


def derive(kind: str, label: str, count: Count, duration: int, at: float) -> dict[str, Any]:
    """Everything the layout shows for one use."""
    elapsed = count.elapsed(at)
    timer = kind == "timer"
    if timer:
        left = max(duration - elapsed, 0.0)
        shown = -(-left // 1)  # whole seconds, rounded up: 00:00 only when it is over
        if count.state == FINISHED:
            shown = 0
        text = clock_text(int(shown))
        progress = 1.0 if count.state == FINISHED else min(elapsed / duration, 1.0)
    else:
        text = clock_text(int(elapsed))
        progress = 0.0
    words = {
        IDLE: "Stopped" if not timer else f"Ready, {clock_text(duration)}",
        RUNNING: "Running",
        PAUSED: "Paused",
        FINISHED: "Finished",
    }[count.state]
    if timer and count.state == PAUSED:
        words = f"Paused, {text} left of {clock_text(duration)}"
    elif timer and count.state == RUNNING:
        words = f"Running, {text} left of {clock_text(duration)}"
    elif not timer and count.state in (PAUSED, RUNNING):
        words = f"{words}, {text}"
    tooltip = f"{label}: {words}" if label else words
    return {
        "text": text,
        "state": count.state,
        "running": count.state == RUNNING,
        "finished": count.state == FINISHED,
        "progress": progress,
        "tooltip": tooltip,
        "name": f"{label} {text}".strip() if label else text,
    }


NOTIFICATIONS = "org.freedesktop.Notifications"


class CountingMixin:
    """The shared half of both modules. ``KIND`` is ``"stopwatch"`` or ``"timer"``. ``ctx`` is the
    module's context (the class it is mixed into is a ``Module``)."""

    KIND = "stopwatch"
    ctx: Any

    def __init__(self) -> None:
        self.counts: dict[str, Count] = {}
        self.durations: dict[str, int] = {}
        self.tick: Cancellable | None = None
        self._notifications: Any = None

    # -- the module's lifecycle --

    def validate_use(self, use: UseRecord) -> None:
        if self.KIND == "timer":
            duration_of(use.params.get("Duration", DEFAULT_DURATION))

    def start(self) -> None:
        for use in list(self.ctx.uses.values()):
            self.use_added(use)

    def use_added(self, use: UseRecord) -> None:
        count = self.counts.setdefault(use.key, Count())
        if self.KIND == "timer":
            self.durations.setdefault(use.key, duration_of(use.params.get("Duration", 300)))
        if use.params.get("Auto_Start") and count.state == IDLE:
            count.start(clock())
        self.publish(use)
        self.arm()

    def use_removed(self, use: UseRecord) -> None:
        self.counts.pop(use.key, None)
        self.durations.pop(use.key, None)
        self.arm()

    def reload(self) -> None:
        """A changed ``Duration`` applies on the next reset, never to a running Timer."""
        for use in list(self.ctx.uses.values()):
            if self.KIND == "timer" and self.counts.get(use.key, Count()).state == IDLE:
                self.durations[use.key] = duration_of(use.params.get("Duration", 300))
            self.publish(use)

    def stop(self) -> None:
        if self.tick is not None:
            self.tick.cancel()
            self.tick = None

    # -- what is shown --

    def publish(self, use: UseRecord) -> None:
        count = self.counts.get(use.key, Count())
        derived = derive(
            self.KIND,
            str(use.params.get("Label", "")),
            count,
            self.durations.get(use.key, DEFAULT_DURATION),
            clock(),
        )
        for key, value in derived.items():
            self.ctx.send(key, value, use=use)

    def arm(self) -> None:
        """Tick once a second while some use runs, and not at all otherwise."""
        running = any(c.state == RUNNING for c in self.counts.values())
        if running and self.tick is None:
            self.tick = self.ctx.on_tick("second", self.on_tick)
        elif not running and self.tick is not None:
            self.tick.cancel()
            self.tick = None

    def on_tick(self) -> None:
        at = clock()
        for key, count in list(self.counts.items()):
            use = self.ctx.uses.get(key)
            if use is None or count.state != RUNNING:
                continue
            if self.KIND == "timer" and count.elapsed(at) >= self.durations[key]:
                self.finish(use, count)
            else:
                self.publish(use)

    # -- the work of the actions --

    def use_of(self, event: Any) -> UseRecord | None:
        return self.ctx.uses.get(event.use)  # type: ignore[no-any-return]

    def do_toggle(self, event: Any) -> None:
        use = self.use_of(event)
        if use is None:
            return
        count = self.counts.setdefault(use.key, Count())
        at = clock()
        if count.state == FINISHED:
            count.reset()
            count.start(at)
        elif count.state == RUNNING:
            count.pause(at)
        else:
            count.start(at)
        self.publish(use)
        self.arm()

    def do_reset(self, event: Any) -> None:
        use = self.use_of(event)
        if use is None:
            return
        self.counts.setdefault(use.key, Count()).reset()
        if self.KIND == "timer":
            self.durations[use.key] = duration_of(use.params.get("Duration", 300))
        self.publish(use)
        self.arm()

    def do_set_duration(self, event: Any, seconds: float) -> None:
        use = self.use_of(event)
        if use is None or self.KIND != "timer":
            return
        if self.counts.get(use.key, Count()).state == RUNNING:
            return  # not while it runs
        self.durations[use.key] = int(min(max(float(seconds), 1), MAX_SECONDS))
        self.counts.setdefault(use.key, Count()).reset()
        self.publish(use)

    # -- the finish of a Timer --

    def finish(self, use: UseRecord, count: Count) -> None:
        count.state, count.base = FINISHED, float(self.durations[use.key])
        self.publish(use)
        self.arm()
        label = str(use.params.get("Label", "")) or "Timer"
        self.ctx.announce(f"{label} finished", politeness="assertive", use=use)
        if use.params.get("Notify", True):
            self.notify(label)
        # the user's own handler, if the call has one (``Timer { On_Finished { ... } }``)
        self.ctx.emit("Finished", use=use, data={"label": str(use.params.get("Label", ""))})

    def notify(self, label: str) -> None:
        """A desktop notification through the session's own server (the shell is a client of it); a
        missing server or a failed call is logged and nothing else happens."""
        try:
            if self._notifications is None:
                bus = self.ctx.dbus.session()
                self._notifications = bus.proxy(
                    NOTIFICATIONS,
                    "/org/freedesktop/Notifications",
                    NOTIFICATIONS,
                    optional=True,
                )
            args = ["Tesserae Shell", 0, "alarm-clock", f"{label} finished", "", [], {}, -1]
            future = self.ctx.dbus.session().run(
                self._notifications.call("Notify", args, "susssasa{sv}i")
            )
            future.add_done_callback(self._notified)
        except Exception as exc:
            self.ctx.log.warning(f"the notification could not be sent ({exc})")

    def _notified(self, future: Any) -> None:
        try:
            future.result()
        except Exception as exc:
            self.ctx.log.warning(f"the notification could not be sent ({exc})")
