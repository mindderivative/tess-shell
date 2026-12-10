"""The Keep Awake module (Keep Awake Module): one toggle that keeps the screen from blanking or
locking and the machine from sleeping, optionally for a set time. It asks the desktop's own
inhibit interfaces on the session bus (KWin's ScreenSaver, powerdevil's PowerManagement) and holds
the cookies they return; both interfaces drop an inhibit when the caller leaves the bus, so a
stopped or crashed shell cannot leave the machine awake.

It calls ``UnInhibit`` only with a cookie it was just given, holds nothing across a restart, logs
no text of the user, and has no timer or frame while it is off or untimed."""

from __future__ import annotations

import asyncio
import time
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from tess_shell.modules.context import UseRecord

SCREEN = "org.freedesktop.ScreenSaver"
SCREEN_PATH = "/org/freedesktop/ScreenSaver"
SLEEP = "org.freedesktop.PowerManagement.Inhibit"
SLEEP_PATH = "/org/freedesktop/PowerManagement/Inhibit"
PARTS = {"Screen": (SCREEN, SCREEN_PATH), "Sleep": (SLEEP, SLEEP_PATH)}
MODES = {"Screen": ("Screen",), "Sleep": ("Sleep",), "Both": ("Screen", "Sleep")}
APPLICATION = "Tesserae Shell"
REASON = "Keep Awake is on"
CALL_TIMEOUT = 5.0
MAX_MINUTES = 1440
RELEASED = "Keep Awake was released by the desktop"
DEFAULT_OFF = "mdi:coffee-off-outline"
DEFAULT_ON = "mdi:coffee"


def check_params(params: Any) -> None:
    """Reject a use's bad params at load (``ValueError``)."""
    mode = params.get("Mode", "Both")
    if mode not in MODES:
        raise ValueError("Mode is Screen, Sleep or Both")
    minutes = params.get("Duration", 0)
    if (
        isinstance(minutes, bool)
        or not isinstance(minutes, (int, float))
        or not (minutes == 0 or 1 <= minutes <= MAX_MINUTES)
    ):
        raise ValueError(f"Duration is 0 (until turned off) or 1 to {MAX_MINUTES} minutes")


def remaining_text(seconds: int) -> str:
    """``H:MM:SS`` from an hour on, else ``M:SS``."""
    hours, rest = divmod(max(0, seconds), 3600)
    minutes, secs = divmod(rest, 60)
    return f"{hours}:{minutes:02d}:{secs:02d}" if hours else f"{minutes}:{secs:02d}"


class KeepAwakeMixin:
    """State and actions. One cookie set per module (the first use's params); ``ctx`` is the
    module's context."""

    ctx: Any

    def __init__(self) -> None:
        self.cookies: dict[str, int] = {}  # part -> the cookie its Inhibit returned
        self.owners: set[str] = set()  # the interfaces that have an owner on the bus now
        self.mode = "Both"
        self.minutes = 0
        self.deadline = 0.0  # wall time the timer ends; 0 is none
        self.tick: Any = None
        self.others_raw = False  # HasInhibit of the sleep interface: anybody, us included
        self.error = ""
        self.generation = 0  # counts the ends of a run: an Inhibit still in flight is then stale
        self.stopped = False
        self.warned_shared = False
        self.clock = time.time
        self.proxies: dict[str, Any] = {}
        self.subs: list[Any] = []
        self.busy = False  # an Inhibit round trip is under way

    # -- the lifecycle --

    def validate_use(self, use: UseRecord) -> None:
        check_params(use.params)

    def params(self) -> Any:
        use = next(iter(self.ctx.uses.values()), None)
        return use.params if use is not None else {}

    def start(self) -> None:
        self.stopped = False
        self.check_shared()
        self.read_params()
        bus = self.ctx.dbus.session()
        for part, (name, path) in PARTS.items():
            self.proxies[part] = bus.proxy(name, path, name, optional=True)
        self.subs.append(
            self.proxies["Sleep"].on_signal(
                "HasInhibitChanged",
                lambda active: self.ctx.call_soon(lambda: self.others_changed(bool(active))),
                interface=SLEEP,
            )
        )
        bus.run(self.probe())
        self.publish()

    async def probe(self) -> None:
        """Which interfaces have an owner now: the layer tells a module only when an owner comes or
        goes, not the state at the start, so the bus is asked (``NameHasOwner``: a name nobody owns
        is never called, so nothing is started by activation)."""
        there: set[str] = set()
        daemon = self.ctx.dbus.session().proxy(
            "org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus"
        )
        for name, _ in PARTS.values():
            try:
                owned = await daemon.call("NameHasOwner", [name], "s", timeout=CALL_TIMEOUT)
            except Exception:
                continue
            if owned is True:
                there.add(name)
        self.ctx.call_soon(lambda: self.owners_read(there))
        if SLEEP in there:
            await self.read_has_inhibit()

    async def read_has_inhibit(self) -> None:
        """Does anybody inhibit sleep now (our own cookie too: ``others`` leaves it out)."""
        try:
            active = await self.proxies["Sleep"].call(
                "HasInhibit", interface=SLEEP, timeout=CALL_TIMEOUT
            )
        except Exception:
            return
        self.ctx.call_soon(lambda: self.others_changed(active is True))

    def owners_read(self, there: set[str]) -> None:
        self.owners |= there
        self.publish()

    def read_params(self) -> None:
        params = self.params()
        self.mode = str(params.get("Mode", "Both"))
        self.minutes = int(params.get("Duration", 0) or 0)

    def reload(self) -> None:
        old = self.mode
        self.read_params()
        if self.cookies and old != self.mode:  # a changed Mode: release, then take again
            self.release("")
            self.turn_on()
            return
        self.publish()

    def use_added(self, use: UseRecord) -> None:
        self.check_shared()
        self.publish()

    def check_shared(self) -> None:
        """One Keep Awake holds one state, with the first use's params: a second use that asks for
        something else is told once."""
        uses = list(self.ctx.uses.values())
        first = uses[0].params if uses else {}
        for use in uses[1:]:
            for key in ("Mode", "Duration"):
                if use.params.get(key) != first.get(key) and not self.warned_shared:
                    self.warned_shared = True
                    self.ctx.log.warning(
                        "Keep_Awake: every use shares one state; the first use's Mode and Duration "
                        "are used"
                    )

    def stop(self) -> None:
        self.stopped = True  # an Inhibit still in flight gives its cookie back when it lands
        self.release("")
        for sub in self.subs:
            sub.cancel()
        self.subs.clear()

    def on_service_found(self, name: str) -> None:
        if name in (SCREEN, SLEEP):
            self.ctx.call_soon(lambda: self.owner_changed(name, True))

    def on_service_lost(self, name: str) -> None:
        if name in (SCREEN, SLEEP):
            self.ctx.call_soon(lambda: self.owner_changed(name, False))

    def owner_changed(self, name: str, there: bool) -> None:
        if there:
            self.owners.add(name)
            if name == SLEEP:
                self.ctx.dbus.session().run(self.read_has_inhibit())
        else:
            self.owners.discard(name)
            part = next((p for p, (n, _) in PARTS.items() if n == name), "")
            if part in self.cookies:
                # the cookie went with the old owner; with Both, what is left would be half a
                # promise, so it all ends and the user is told
                self.release(RELEASED)
                return
            if name == SLEEP:
                self.others_raw = False
        self.publish()

    def others_changed(self, active: bool) -> None:
        self.others_raw = active
        self.publish()

    @property
    def others(self) -> bool:
        """Another application inhibits sleep: the desktop's answer minus our own cookie (it counts
        in ``HasInhibit``), and only when sleep is what this module is about."""
        return self.others_raw and "Sleep" not in self.cookies and "Sleep" in self.wanted()

    # -- the state --

    def wanted(self) -> tuple[str, ...]:
        return MODES.get(self.mode, MODES["Both"])

    def available(self) -> tuple[str, ...]:
        """The parts of ``Mode`` whose interface has an owner."""
        return tuple(p for p in self.wanted() if PARTS[p][0] in self.owners)

    @property
    def active(self) -> bool:
        return bool(self.cookies)

    def remaining(self) -> int:
        if not self.deadline:
            return 0
        return max(0, int(self.deadline - self.clock() + 0.999))

    def publish(self) -> None:
        params = self.params()
        icon_on = str(params.get("Icon_On") or DEFAULT_ON)
        icon_off = str(params.get("Icon_Off") or DEFAULT_OFF)
        timed = bool(self.deadline)
        left = self.remaining()
        show = bool(params.get("Show_Remaining", True)) and timed
        name = "Keep awake, " + ("on" if self.active else "off")
        if timed:
            name += f", {remaining_text(left)} left"
        values: dict[str, Any] = {
            "present": bool(self.available()) or self.active,
            "active": self.active,
            "partial": self.active and len(self.cookies) < len(self.wanted()),
            "remaining": left,
            "label": remaining_text(left) if show else "",
            "others": self.others,
            "error": self.error,
            "glyph": icon_on if self.active else icon_off,
            "name": name,
        }
        for key, value in values.items():
            self.ctx.send(key, value)

    # -- the actions' work --

    def do_toggle(self, event: Any) -> None:
        if self.active or self.busy:  # a press while the cookies are on their way cancels it
            self.release("")
        else:
            self.turn_on()

    def do_on(self, event: Any) -> None:
        if not self.active:
            self.turn_on()

    def do_off(self, event: Any) -> None:
        if self.active or self.busy:
            self.release("")

    def turn_on(self) -> None:
        parts = self.available()
        if not parts or self.busy:
            return
        self.busy = True
        self.error = ""
        generation = self.generation
        self.ctx.dbus.session().run(self.take(parts, generation))

    def stale(self, generation: int) -> bool:
        return generation != self.generation or self.stopped

    async def take(self, parts: tuple[str, ...], generation: int) -> None:
        """Ask each available part for a cookie. A failure of one releases the ones already taken,
        so the state is never half on by accident. When the run was ended (off, stop, a changed
        Mode) while a call was in flight, every cookie that lands is given back at once, and a
        reply that comes after the wait gave up is given back when it comes. A part whose
        interface has no owner at the moment of the call is not called."""
        taken: dict[str, int] = {}
        failed = False
        for part in parts:
            name = PARTS[part][0]
            if name not in self.owners or self.stale(generation):
                failed = failed or name not in self.owners
                break
            task = asyncio.ensure_future(
                self.proxies[part].call(
                    "Inhibit", [APPLICATION, REASON], "ss", interface=name, timeout=CALL_TIMEOUT
                )
            )
            try:
                cookie = await asyncio.wait_for(asyncio.shield(task), CALL_TIMEOUT + 1)
            except Exception:
                failed = True
                task.add_done_callback(lambda t, p=part: self.late_reply(t, p))
                break
            if isinstance(cookie, bool) or not isinstance(cookie, int):
                failed = True
                break
            taken[part] = cookie
        if failed or self.stale(generation):
            for part, cookie in taken.items():
                await self.uninhibit(part, cookie)
            taken = {}
        self.ctx.call_soon(lambda: self.taken(taken, failed, generation))

    def late_reply(self, task: Any, part: str) -> None:
        """An ``Inhibit`` that answered after the module gave up on it: the cookie is returned."""
        if task.cancelled() or task.exception() is not None:
            return
        cookie = task.result()
        if isinstance(cookie, int) and not isinstance(cookie, bool):
            asyncio.ensure_future(self.uninhibit(part, cookie))

    async def uninhibit(self, part: str, cookie: int) -> None:
        name = PARTS[part][0]
        if name not in self.owners:
            return  # gone: its inhibit went with it, and calling it could start it again
        try:
            await self.proxies[part].call(
                "UnInhibit", [cookie], "u", interface=name, timeout=CALL_TIMEOUT
            )
        except Exception:
            pass  # the desktop drops it when this connection goes

    def taken(self, cookies: dict[str, int], failed: bool, generation: int) -> None:
        if generation != self.generation:
            return  # the run ended while this was under way; its cookies were given back
        self.busy = False
        if failed:
            self.error = "Could not keep the system awake"
            self.ctx.announce(self.error, politeness="assertive")
            self.publish()
            return
        self.cookies = cookies
        if any(PARTS[part][0] not in self.owners for part in cookies):
            self.release(RELEASED)  # a service went while its answer was on the way
            return
        if self.minutes:
            self.deadline = self.clock() + self.minutes * 60
            self.tick = self.ctx.on_tick("second", self.on_second)
        self.publish()
        if bool(self.params().get("Announce", False)):
            self.ctx.announce("Keep awake on", politeness="polite")

    def on_second(self) -> None:
        if self.deadline and self.clock() >= self.deadline:
            self.release("")
            self.ctx.announce("Keep awake ended", politeness="polite")
            return
        self.publish()

    def release(self, error: str) -> None:
        """Give every cookie back, cancel the timer and go off."""
        held = dict(self.cookies)
        self.cookies = {}
        self.generation += 1  # a take still in flight is now stale
        self.busy = False
        self.deadline = 0.0
        if self.tick is not None:
            self.tick.cancel()
            self.tick = None
        self.error = error
        if error:
            self.ctx.announce(error, politeness="assertive")
        elif held and bool(self.params().get("Announce", False)):
            self.ctx.announce("Keep awake off", politeness="polite")
        if held:

            async def give_back() -> None:
                for part, cookie in held.items():
                    await self.uninhibit(part, cookie)

            self.ctx.dbus.session().run(give_back())
        self.publish()
