"""The Brightness_OSD: the screen brightness on-screen display (M8b). It follows KDE's power
management (``org.kde.Solid.PowerManagement``, ``Actions.BrightnessControl``: ``brightness()``,
``brightnessMax()`` and the ``brightnessChanged`` signal) and, when the brightness changes, shows
the Panel that holds it for ``duration`` milliseconds (``ctx.surface.show``; the Panel's own
``Hide_After`` is replaced by it for that show).

Nothing is shown for the first reading, nor for a change of the maximum; only a change of the
brightness itself. With no power management on the bus the module has nothing to show and the Panel
never appears. The module says nothing aloud: a change of brightness by a key is the desktop's own
and a screen reader hears the Panel's group name when it is shown.

Keys sent: ``percent`` (0 to 100), ``bar`` (the same held to 0 to 100), ``readout`` (``"45 %"``),
``icon`` (a brightness icon, one for each third) and ``label`` (the accessible name of the group).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from tess_shell import Module

if TYPE_CHECKING:
    from tess_shell.modules.context import UseRecord
    from tess_shell.services.api import Proxy

SERVICE = "org.kde.Solid.PowerManagement"
PATH = "/org/kde/Solid/PowerManagement/Actions/BrightnessControl"
INTERFACE = "org.kde.Solid.PowerManagement.Actions.BrightnessControl"
DEFAULT_DURATION = 1500.0  # milliseconds, the param's default
MAX_DURATION = 60_000  # milliseconds: a minute is longer than any OSD should stay

# every icon the module can send; a test checks each against the shipped ``mdi`` set
ICONS = frozenset({"brightness-5", "brightness-6", "brightness-7"})


def percent_of(value: int, maximum: int) -> int:
    """The brightness as a percent of the maximum, 0 to 100 (0 when the maximum is unknown)."""
    if maximum <= 0:
        return 0
    return min(max(round(value * 100 / maximum), 0), 100)


def level_icon(percent: int) -> str:
    """One icon for each third: the sun grows with the level."""
    return "brightness-5" if percent <= 33 else "brightness-6" if percent <= 66 else "brightness-7"


def values(percent: int) -> dict[str, Any]:
    return {
        "percent": percent,
        "bar": min(max(percent, 0), 100),
        "readout": f"{percent} %",
        "icon": level_icon(percent),
        "label": f"Brightness, {percent} %",
    }


class Brightness_OSD(Module):
    def __init__(self) -> None:
        self.maximum = 0
        self.baseline: int | None = None  # the last brightness (raw), None before the first reading
        self.proxy: Proxy | None = None
        self.refused: set[str] = set()  # uses that are on no Panel: said once, then left alone

    def validate_use(self, use: UseRecord) -> None:
        duration = use.params.get("duration")
        if isinstance(duration, int | float) and not 0 < duration <= MAX_DURATION:
            raise ValueError(
                f"duration is {duration}; it must be above 0 and at most {MAX_DURATION} "
                "(milliseconds)"
            )

    def start(self) -> None:
        # defaults, so a layout reading any key has a value before the service has answered
        for key, value in values(0).items():
            self.ctx.send(key, value)
        self.ctx.send("label", "Brightness")
        self.bus = self.ctx.dbus.session()
        self.proxy = self.bus.proxy(SERVICE, PATH, INTERFACE, optional=True)
        self.proxy.on_signal("brightnessChanged", self.changed)
        self.proxy.on_signal("brightnessMaxChanged", self.max_changed)
        self.bus.run(self.read())

    def use_added(self, use: UseRecord) -> None:
        self.refused.discard(use.key)

    def use_removed(self, use: UseRecord) -> None:
        self.refused.discard(use.key)

    # -- the service (service thread) -------------------------------------------------------------

    async def read(self) -> None:
        """The first reading: the maximum and the brightness; nothing is shown for it."""
        assert self.proxy is not None
        try:
            self.maximum = int(await self.proxy.call("brightnessMax"))
            raw = int(await self.proxy.call("brightness"))
        except Exception as exc:  # no power management on the bus (or it left): nothing to show
            self.ctx.log.debug(f"the brightness could not be read ({exc})")
            self.baseline = None
            return
        self.baseline = raw
        for key, value in values(percent_of(raw, self.maximum)).items():
            self.ctx.send(key, value)

    def on_service_found(self, name: str) -> None:
        self.bus.run(self.read())  # it came back: its brightness is the new baseline, nothing shown

    def on_service_lost(self, name: str) -> None:
        self.baseline = None

    def max_changed(self, maximum: int) -> None:
        self.maximum = int(maximum)

    def changed(self, raw: int) -> None:
        raw = int(raw)
        before, self.baseline = self.baseline, raw
        for key, value in values(percent_of(raw, self.maximum)).items():
            self.ctx.send(key, value)
        if before is not None and before != raw:
            self.ctx.call_soon(self.reveal)

    # -- the Panel (loop thread) ------------------------------------------------------------------

    def reveal(self) -> None:
        """Show the Panel of each use, for that use's ``duration``; a change in that time starts it
        again."""
        for use in list(self.ctx.uses.values()):
            if use.key in self.refused:
                continue
            duration = float(use.params.get("duration") or DEFAULT_DURATION)
            if not self.ctx.surface.show(use, hide_after=duration):
                self.refused.add(use.key)
                self.ctx.log.warning(
                    f"{use.key} is not on a Panel: put Brightness_OSD in a Panel that starts hidden"
                )
