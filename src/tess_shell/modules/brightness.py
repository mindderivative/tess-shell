"""The Brightness module (Brightness Module): the screen brightness as an icon, an optional percent,
a scroll to step and a popup slider. It follows PowerDevil's brightness control on the session bus,
the source the Brightness OSD and the Quick Settings slider already use.

The shown level changes only when PowerDevil says it changed, never from a call. The module never
sets a level below ``Minimum`` percent, so a scroll cannot turn the screen fully dark. Idle there is
no timer and no polling. Not built yet: the logind fallback (PowerDevil absent), DDC."""

from __future__ import annotations

import math
import time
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


def target_raw(percent: float, maximum: int, floor_percent: float) -> int:
    """The raw value for ``percent``, never below ``floor_percent`` of the maximum."""
    wanted = min(max(percent, floor_percent), 100)
    return round(wanted * maximum / 100)


class BrightnessMixin:
    """State and actions; ``ctx`` is the module's context. One source for every use."""

    ctx: Any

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
        self.publish()

    def use_added(self, use: UseRecord) -> None:
        self.publish()

    def stop(self) -> None:
        self.stopped = True
        for sub in self.subs:
            sub.cancel()
        self.subs.clear()
        self.close_popup()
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
        if self.stopped:
            return
        self.owner, self.raw = False, None
        self.publish()

    async def read(self) -> None:
        """The maximum and the level. The bus is asked who owns the name first, so nothing is
        started by activation."""
        bus = self.ctx.dbus.session()
        daemon = bus.proxy("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus")
        seen = self.seen
        try:
            owned = await daemon.call("NameHasOwner", [SERVICE], "s", timeout=CALL_TIMEOUT)
            if owned is not True:
                self.ctx.call_soon(self.gone_once)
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
        if self.stopped:
            return
        self.gone()
        if not self.warned:
            self.warned = True
            self.ctx.log.warning(
                "brightness: PowerDevil is not on the bus (the logind fallback is not built)"
            )

    def read_done(self, maximum: int, raw: int, seen: int = -1) -> None:
        if self.stopped:
            return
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
        now = self.clock()
        if bool(self.params().get("Announce", False)) and now - self.last_said >= ANNOUNCE_EVERY:
            self.last_said = now
            self.ctx.announce(f"Brightness {self.percent()} percent", politeness="polite")

    # -- what is shown --

    def percent(self) -> int:
        return percent_of(self.raw, self.maximum) if self.raw is not None else 0

    def ready(self) -> bool:
        return self.owner and self.raw is not None and self.maximum > 0

    def publish(self) -> None:
        params = self.params()
        percent = self.percent()
        icon = str(params.get("Icon") or "") or level_icon(percent)
        values: dict[str, Any] = {
            "ready": self.ready(),
            "percent": percent,
            "readout": f"{percent} %" if bool(params.get("Show_Percent", False)) else "",
            "icon": icon,
            "source": "POWERDEVIL",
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
        now = self.clock()
        if not final and now - self.last_set < DRAG_EVERY:
            return
        self.last_set = now
        params = self.params()
        raw = target_raw(
            float(percent), self.maximum, float(params.get("Minimum", DEFAULT_MINIMUM))
        )
        method = "setBrightnessSilent" if bool(params.get("Silent", True)) else "setBrightness"

        proxy = self.proxy

        async def go() -> None:
            if not self.owner:
                return  # PowerDevil left meanwhile: a call could start it again
            try:
                await proxy.call(method, [raw], "i", interface=INTERFACE, timeout=CALL_TIMEOUT)
            except Exception:
                self.ctx.call_soon(self.set_failed)

        self.ctx.dbus.session().run(go())

    def do_step(self, event: Any, delta: Any) -> None:
        """A step up (``delta`` > 0) or down (< 0) of ``Step`` percent from the level now."""
        if isinstance(delta, bool) or not isinstance(delta, (int, float)) or not delta:
            return
        if not math.isfinite(delta):
            return
        step = float(self.params().get("Step", DEFAULT_STEP))
        self.do_set_percent(event, self.percent() + (step if delta > 0 else -step), True)

    def do_scroll(self, event: Any, delta: Any) -> None:
        """The wheel: a step down of the wheel (positive ``delta``) lowers the brightness."""
        if isinstance(delta, bool) or not isinstance(delta, (int, float)) or not delta:
            return
        if not math.isfinite(delta):
            return
        self.do_step(event, -1 if delta > 0 else 1)

    def set_failed(self) -> None:
        if self.stopped:
            return
        self.error = "Could not change the brightness"
        self.ctx.announce(self.error, politeness="assertive")
        self.publish()  # the real level stays shown
