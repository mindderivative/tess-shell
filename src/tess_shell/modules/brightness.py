"""The Brightness module (Brightness Module): the screen brightness as an icon, an optional percent,
a scroll to step and a popup slider. It follows PowerDevil's brightness control on the session bus,
the source the Brightness OSD and the Quick Settings slider already use.

The shown level changes only when PowerDevil says it changed, never from a call. The module never
sets a level below ``Minimum`` percent, so a scroll cannot turn the screen fully dark. Idle there is
no timer and no polling. Without PowerDevil, and with ``Fallback``, the source is logind and the
kernel's backlight folder (``brightness_logind``), read only at set moments. Not built yet: DDC."""

from __future__ import annotations

import math
import time
from pathlib import Path
from typing import TYPE_CHECKING, Any

from tess_shell.modules.calls import caller_use, toggle_off

if TYPE_CHECKING:
    from tess_shell.modules.context import UseRecord

SERVICE = "org.kde.Solid.PowerManagement"
PATH = "/org/kde/Solid/PowerManagement/Actions/BrightnessControl"
INTERFACE = "org.kde.Solid.PowerManagement.Actions.BrightnessControl"
POPUP = "Brightness_Popup"
CALL_TIMEOUT = 5.0
DRAG_EVERY = 0.05  # seconds between two sets while dragging: at most 20 a second
ANNOUNCE_EVERY = 1.0
DEFAULT_STEP, DEFAULT_MINIMUM = 5, 5


def check_params(params: Any) -> None:
    """Reject bad params at load (``ValueError``)."""
    step = params.get("Step", DEFAULT_STEP)
    if isinstance(step, bool) or not isinstance(step, (int, float)) or not 1 <= step <= 25:
        raise ValueError("Step is 1 to 25 percent")
    floor = params.get("Minimum", DEFAULT_MINIMUM)
    if isinstance(floor, bool) or not isinstance(floor, (int, float)) or not 0 <= floor <= 50:
        raise ValueError("Minimum is 0 to 50 percent")


def percent_of(value: int, maximum: int) -> int:
    """The level as a percent of the maximum, 0 to 100 (0 when the maximum is unknown)."""
    if maximum <= 0:
        return 0
    return min(max(round(value * 100 / maximum), 0), 100)


def level_icon(percent: int) -> str:
    """One icon for each third: the sun grows with the level."""
    return (
        "mdi:brightness-5" if percent <= 33 else "mdi:brightness-6" if percent <= 66
        else "mdi:brightness-7"
    )  # fmt: skip


def floor_raw(maximum: int, floor_percent: float) -> int:
    """The lowest raw value the module sets: ``floor_percent`` of the maximum rounded up, and at
    least 1 unless the floor is 0."""
    floor = math.ceil(floor_percent * maximum / 100)
    return max(floor, 1) if floor_percent > 0 else 0


def target_raw(percent: float, maximum: int, floor_percent: float) -> int:
    """The raw value for ``percent`` (half rounds up), from the floor to the maximum."""
    wanted = math.floor(percent * maximum / 100 + 0.5)
    return min(max(wanted, floor_raw(maximum, floor_percent)), maximum)


def step_raw(raw: int, maximum: int, delta: float, floor_percent: float) -> int | None:
    """The raw value a step of ``delta`` percent from ``raw`` sets (Brightness Module > The step
    rule): at least one raw unit in its direction, then held to the floor and the maximum.
    ``None`` at the ends (down at or below the floor, up at the maximum): nothing is sent."""
    floor = floor_raw(maximum, floor_percent)
    if (delta < 0 and raw <= floor) or (delta > 0 and raw >= maximum):
        return None
    wanted = math.floor((percent_of(raw, maximum) + delta) * maximum / 100 + 0.5)
    wanted = max(wanted, raw + 1) if delta > 0 else min(wanted, raw - 1)
    return min(max(wanted, floor), maximum)


class BrightnessMixin:
    """State and actions; ``ctx`` is the module's context. One source for every use."""

    ctx: Any
    backlight_root: Path | None = None  # tests: a fake /sys/class/backlight

    def __init__(self) -> None:
        self.raw: int | None = None
        self.maximum = 0
        self.owner = False
        self.error = ""
        self.proxy: Any = None
        self.subs: list[Any] = []
        self.stopped = False
        self.clock = time.monotonic
        self.last_set = -1e9
        self.last_said = -1e9
        self.warned = False
        self.seen = 0  # counts the level changes PowerDevil reported: an older read is stale
        self.logind: Any = None  # the fallback while it is the source or becoming it
        self.logind_up = False
        self.asked: float | None = None  # where the popup slider's handle was last put

    # -- the lifecycle --

    def validate_use(self, use: UseRecord) -> None:
        check_params(use.params)

    def params(self) -> Any:
        use = next(iter(self.ctx.uses.values()), None)
        return use.params if use is not None else {}

    def start(self) -> None:
        self.stopped = False
        self.warned = False
        self.last_set = -1e9
        bus = self.ctx.dbus.session()
        self.proxy = bus.proxy(SERVICE, PATH, INTERFACE, optional=True)
        self.subs.append(
            self.proxy.on_signal(
                "brightnessChanged",
                lambda value: self.ctx.call_soon(lambda: self.changed(value)),
                interface=INTERFACE,
            )
        )
        self.subs.append(
            self.proxy.on_signal(
                "brightnessMaxChanged",
                lambda value: self.ctx.call_soon(lambda: self.max_changed(value)),
                interface=INTERFACE,
            )
        )
        bus.run(self.read())
        self.publish()

    def reload(self) -> None:
        if self.logind is not None and not bool(self.params().get("Fallback", True)):
            self.stop_fallback()
            self.raw = None
        elif self.logind is None and not self.owner:
            self.reread()
        self.publish()

    def use_added(self, use: UseRecord) -> None:
        self.publish()

    def stop(self) -> None:
        self.stopped = True
        for sub in self.subs:
            sub.cancel()
        self.subs.clear()
        self.close_popup()
        self.stop_fallback()
        self.proxy = None

    def on_service_found(self, name: str) -> None:
        if name == SERVICE:
            self.ctx.call_soon(self.reread)

    def on_service_lost(self, name: str) -> None:
        if name == SERVICE:
            self.ctx.call_soon(self.gone)

    def reread(self) -> None:
        self.ctx.dbus.session().run(self.read())

    def gone(self) -> None:
        """PowerDevil left: the fallback starts, if it may."""
        if self.stopped:
            return
        if self.logind is None:
            self.owner, self.raw = False, None
            self.publish()
            self.start_fallback()

    async def read(self) -> None:
        """The maximum and the level. The bus is asked who owns the name first, so nothing is
        started by activation."""
        bus = self.ctx.dbus.session()
        daemon = bus.proxy("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus")
        seen = self.seen
        try:
            owned = await daemon.call("NameHasOwner", [SERVICE], "s", timeout=CALL_TIMEOUT)
            if owned is not True:
                self.ctx.call_soon(self.gone)
                return
            maximum = int(
                await self.proxy.call("brightnessMax", interface=INTERFACE, timeout=CALL_TIMEOUT)
            )
            raw = int(
                await self.proxy.call("brightness", interface=INTERFACE, timeout=CALL_TIMEOUT)
            )
        except Exception as exc:
            self.ctx.log.debug(f"brightness: could not read ({type(exc).__name__})")
            self.ctx.call_soon(self.gone_once)
            return
        self.ctx.call_soon(lambda: self.read_done(maximum, raw, seen))

    def gone_once(self) -> None:
        """PowerDevil is there but cannot be read: hidden, no fallback."""
        if self.stopped:
            return
        self.stop_fallback()
        self.owner, self.raw = False, None
        self.publish()
        self.warn("brightness: PowerDevil does not answer")

    def warn(self, text: str) -> None:
        if not self.warned:
            self.warned = True
            self.ctx.log.warning(text)

    # -- the logind fallback --

    def start_fallback(self) -> None:
        if not bool(self.params().get("Fallback", True)):
            self.warn("brightness: PowerDevil is not on the bus and Fallback is false")
            return
        from tess_shell.modules import brightness_logind

        root = self.backlight_root or brightness_logind.BACKLIGHT
        self.logind = brightness_logind.LogindBacklight(self, root)
        self.logind.run(self.logind.start())

    def stop_fallback(self) -> None:
        if self.logind is not None:
            self.logind = None
            self.logind_up = False

    def logind_unavailable(self, run: Any, reason: str) -> None:
        if self.stopped or run is not self.logind:
            return
        self.stop_fallback()
        self.raw = None
        self.publish()
        self.warn(f"brightness: PowerDevil is not on the bus, and {reason}")

    def logind_level(self, run: Any, level: Any, own: bool) -> None:
        """A level read from the backlight folder."""
        if self.stopped or run is not self.logind:
            return
        first, self.logind_up = not self.logind_up, True
        changed = self.raw != level.raw
        self.raw, self.maximum = level.raw, level.maximum
        if self.error == "Could not read the brightness":
            self.error = ""
        if first:
            self.error = ""
            self.ctx.log.info("brightness: PowerDevil is not on the bus, using logind")
        self.publish()
        if own and changed:
            self.say_level()

    def logind_read_failed(self, run: Any) -> None:
        if not self.stopped and run is self.logind and not self.error:
            self.error = "Could not read the brightness"
            self.publish()  # the last value stays

    def logind_set_done(self, run: Any) -> None:
        if not self.stopped and run is self.logind and self.error:
            self.error = ""
            self.publish()

    def logind_set_failed(self, run: Any, text: str, final: bool) -> None:
        if not self.stopped and run is self.logind:
            self.show_failure(text, final)

    def logind_reread(self, run: Any, level: Any, final: bool) -> None:
        """What was read after a failed set; ``None`` keeps the last real level."""
        if self.stopped or run is not self.logind:
            return
        if level is not None:
            self.raw, self.maximum = level.raw, level.maximum
        self.put_back(final)

    # -- a failed set --

    def show_failure(self, text: str, final: bool) -> None:
        """Say a failed set; the many sets of a drag say it once, its last one always."""
        if final or text != self.error:
            self.ctx.announce(text, politeness="assertive")
        self.error = text
        self.publish()

    def put_back(self, final: bool) -> None:
        """Show the real level again, on the popup slider's handle too: the slider moves only
        when its value changes, so it is first told where the handle stands."""
        if final and self.asked is not None and self.ctx.is_popup_open(POPUP):
            self.ctx.update_popup(POPUP, self.popup_data() | {"percent": self.asked})
        self.publish()

    def read_done(self, maximum: int, raw: int, seen: int = -1) -> None:
        if self.stopped:
            return
        if self.logind is not None:  # PowerDevil is back: it is the source
            self.stop_fallback()
            self.raw = None
        self.owner, self.maximum = True, maximum
        if seen == self.seen or self.raw is None:  # a level that PowerDevil reported since is newer
            self.raw = raw
        self.error = ""
        self.publish()

    def max_changed(self, maximum: Any) -> None:
        if not self.stopped and isinstance(maximum, int) and not isinstance(maximum, bool):
            self.maximum = maximum
            self.publish()

    def changed(self, raw: Any) -> None:
        """PowerDevil says the level changed: the only thing that moves the shown level."""
        if self.stopped or isinstance(raw, bool) or not isinstance(raw, int):
            return
        self.raw = raw
        self.seen += 1
        self.error = ""
        self.publish()
        self.say_level()

    def say_level(self) -> None:
        now = self.clock()
        if bool(self.params().get("Announce", False)) and now - self.last_said >= ANNOUNCE_EVERY:
            self.last_said = now
            self.ctx.announce(f"Brightness {self.percent()} percent", politeness="polite")

    # -- what is shown --

    def percent(self) -> int:
        return percent_of(self.raw, self.maximum) if self.raw is not None else 0

    def ready(self) -> bool:
        return (self.owner or self.logind_up) and self.raw is not None and self.maximum > 0

    def publish(self) -> None:
        params = self.params()
        percent = self.percent()
        icon = str(params.get("Icon") or "") or level_icon(percent)
        values: dict[str, Any] = {
            "ready": self.ready(),
            "percent": percent,
            "readout": f"{percent} %" if bool(params.get("Show_Percent", False)) else "",
            "icon": icon,
            "source": "LOGIND" if self.logind_up else "POWERDEVIL",
            "error": self.error,
            "label": f"Brightness, {percent} %",
            "tooltip": f"Brightness {percent} %",
            "slider": bool(params.get("Slider", True)),
        }
        for key, value in values.items():
            self.ctx.send(key, value)
        if self.ctx.is_popup_open(POPUP):
            self.ctx.update_popup(POPUP, self.popup_data())

    def popup_data(self) -> dict[str, Any]:
        percent = self.percent()
        return {
            "percent": percent,
            "label": "Brightness",
            "text": f"{percent} %",
            "step": int(self.params().get("Step", DEFAULT_STEP)),
            "error": self.error,
            "has_error": bool(self.error),
        }

    # -- the actions' work --

    def do_open(self, event: Any) -> None:
        use = caller_use(self.ctx, event)
        if use is None or not self.ready() or not bool(self.params().get("Slider", True)):
            return
        if self.ctx.is_popup_open(POPUP):
            toggle_off(self.ctx, event, use, POPUP)
            return
        self.ctx.popup(POPUP, data=self.popup_data(), use=use)
        if self.logind_up:  # a hardware key may have moved it: the slider shows the real level
            self.logind.run(self.logind.refresh())

    def do_close(self, event: Any) -> None:
        self.close_popup()

    def close_popup(self) -> None:
        if self.ctx.is_popup_open(POPUP):
            use = next(iter(self.ctx.uses.values()), None)
            if use is not None:
                self.ctx.popup(POPUP, use=use)

    def do_set_percent(self, event: Any, percent: Any, final: bool = False) -> None:
        """Ask for a level (never below ``Minimum``). While dragging, at most one set every 50 ms;
        the last value on release. The shown level follows the signal, not this call."""
        if isinstance(percent, bool) or not isinstance(percent, (int, float)):
            return
        if not math.isfinite(percent) or not self.ready() or self.proxy is None:
            return
        self.asked = float(percent)
        now = self.clock()
        if not final and now - self.last_set < DRAG_EVERY:
            return
        self.last_set = now
        params = self.params()
        if self.logind_up:
            floor = float(params.get("Minimum", DEFAULT_MINIMUM))
            self.logind.run(self.logind.set_percent(float(percent), floor, final))
            return
        floor = float(params.get("Minimum", DEFAULT_MINIMUM))
        self.send_raw(target_raw(float(percent), self.maximum, floor), final)

    def send_raw(self, raw: int, final: bool) -> None:
        """Ask PowerDevil for ``raw``; after a failure the level is read again."""
        method = (
            "setBrightnessSilent" if bool(self.params().get("Silent", True)) else "setBrightness"
        )
        proxy = self.proxy

        async def go() -> None:
            if not self.owner:
                return  # PowerDevil left meanwhile: a call could start it again
            try:
                await proxy.call(method, [raw], "i", interface=INTERFACE, timeout=CALL_TIMEOUT)
            except Exception:
                self.ctx.call_soon(lambda: self.set_failed(final))
                await self.reread_level(proxy, final)

        self.ctx.dbus.session().run(go())

    async def reread_level(self, proxy: Any, final: bool) -> None:
        seen = self.seen
        try:
            raw = int(await proxy.call("brightness", interface=INTERFACE, timeout=CALL_TIMEOUT))
        except Exception:
            raw = None  # the last real level stays
        self.ctx.call_soon(lambda: self.reread_done(raw, seen, final))

    def reread_done(self, raw: int | None, seen: int, final: bool) -> None:
        if self.stopped:
            return
        if raw is not None and seen == self.seen:  # a level reported since is newer
            self.raw = raw
        self.put_back(final)

    def do_step(self, event: Any, delta: Any) -> None:
        """A step up (``delta`` > 0) or down (< 0) of ``Step`` percent from the level now."""
        if isinstance(delta, bool) or not isinstance(delta, (int, float)) or not delta:
            return
        if not math.isfinite(delta):
            return
        step = float(self.params().get("Step", DEFAULT_STEP))
        if self.logind_up:  # from the level read now, not from the one shown
            self.error = ""  # a new request: a failure of it is said again
            floor = float(self.params().get("Minimum", DEFAULT_MINIMUM))
            self.asked = None
            self.logind.run(self.logind.step(step if delta > 0 else -step, floor))
            return
        if not self.ready() or self.proxy is None or self.raw is None:
            return
        floor = float(self.params().get("Minimum", DEFAULT_MINIMUM))
        raw = step_raw(self.raw, self.maximum, step if delta > 0 else -step, floor)
        if raw is None:
            return
        self.asked, self.last_set = None, self.clock()
        self.send_raw(raw, True)

    def do_scroll(self, event: Any, delta: Any) -> None:
        """The wheel: a step down of the wheel (positive ``delta``) lowers the brightness."""
        if isinstance(delta, bool) or not isinstance(delta, (int, float)) or not delta:
            return
        if not math.isfinite(delta):
            return
        self.do_step(event, -1 if delta > 0 else 1)

    def set_failed(self, final: bool) -> None:
        if not self.stopped:
            self.show_failure("Could not change the brightness", final)
