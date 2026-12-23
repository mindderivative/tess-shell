"""The Quick Settings module: a status cluster and a panel of switches (Quick Settings Module).

A thin front for the system services; it owns no setting and stores none. The cluster follows
NetworkManager's radios, the sound server and UPower's display device all the time (services the
shell watches anyway); the panel reads the rest (BlueZ, power profiles, Night Light, brightness)
when it opens and watches them only while it is open. BlueZ is never called while its name has no
owner. The pure parts (the tiles, the glyphs, the airplane rules) are plain functions and
:class:`Radios`; :class:`QuickMixin` is the state and the actions. The shipped module extends
``Module`` directly and keeps its ``@action`` methods."""

from __future__ import annotations

import time
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from tess_shell.modules.bluetooth import ADAPTER, BLUEZ, OBJECT_MANAGER, Model
from tess_shell.modules.calls import caller_use, toggle_off

if TYPE_CHECKING:
    from tess_shell.modules.context import UseRecord

POPUP = "Quick_Settings_Popup"
NM = "org.freedesktop.NetworkManager"
NM_PATH = "/org/freedesktop/NetworkManager"
NM_ROOT = "org.freedesktop.NetworkManager.Device"
PROFILE_SERVICES = (
    ("org.freedesktop.UPower.PowerProfiles", "/org/freedesktop/UPower/PowerProfiles"),
    ("net.hadess.PowerProfiles", "/net/hadess/PowerProfiles"),
)
NIGHT = "org.kde.KWin"
NIGHT_PATH = "/org/kde/KWin/NightLight"
NIGHT_INTERFACE = "org.kde.KWin.NightLight"
POWER = "org.kde.Solid.PowerManagement"
BRIGHTNESS_PATH = "/org/kde/Solid/PowerManagement/Actions/BrightnessControl"
BRIGHTNESS_INTERFACE = "org.kde.Solid.PowerManagement.Actions.BrightnessControl"
UPOWER = "org.freedesktop.UPower"
DISPLAY_DEVICE = "/org/freedesktop/UPower/devices/DisplayDevice"
DEVICE_INTERFACE = "org.freedesktop.UPower.Device"
CALL_TIMEOUT = 5.0
DRAG_EVERY = 0.05  # seconds between two writes of one drag: at most 20 a second

TILE_NAMES = ("Wifi", "Bluetooth", "Power_Profile", "Airplane", "Night_Light")
SLIDER_NAMES = ("Volume", "Brightness")
DEFAULT_TILES = "Wifi, Bluetooth, Power_Profile"
DEFAULT_SLIDERS = "Volume, Brightness"
PROFILES = ("power-saver", "balanced", "performance")
PROFILE_WORDS = {"power-saver": "Power saver", "balanced": "Balanced", "performance": "Performance"}
DEGRADED_WORDS = {
    "lap-detected": "Reduced: the computer is on a lap",
    "high-operating-temperature": "Reduced: the computer is hot",
}


def names_of(text: Any, allowed: tuple[str, ...], warn: Any = None) -> list[str]:
    """The names of a comma separated param, in order; one that is not in ``allowed`` is ignored
    with ``warn(text)`` and a name twice counts once."""
    out: list[str] = []
    for part in str(text).split(","):
        name = part.strip()
        if not name:
            continue
        if name not in allowed:
            if warn is not None:
                warn(f"{name} is not one of {', '.join(allowed)}: ignored")
        elif name not in out:
            out.append(name)
    return out


@dataclass(slots=True)
class Radios:
    """What the airplane tile needs: which radios exist, which are on, which this module turned
    off (in memory only, restored on the way back)."""

    wifi: bool | None = None  # None: no such radio
    wwan: bool | None = None
    bluetooth: bool | None = None
    saved: set[str] = field(default_factory=set)

    def present(self) -> dict[str, bool]:
        found = {"wifi": self.wifi, "wwan": self.wwan, "bluetooth": self.bluetooth}
        # NetworkManager has WwanEnabled with or without a modem: an off one is not a radio the
        # module counts unless this module turned it off
        if self.wwan is False and "wwan" not in self.saved:
            found["wwan"] = None
        return {k: v for k, v in found.items() if v is not None}

    @property
    def switchable(self) -> bool:
        return bool(self.present())

    @property
    def on(self) -> bool:
        """Airplane mode: every radio the module can switch is off."""
        radios = self.present()
        return bool(radios) and not any(radios.values())

    @property
    def blocked(self) -> bool:
        """Airplane was asked for and a radio was turned on again by someone else."""
        return bool(self.saved) and any(self.present().values())

    def to_turn_off(self) -> list[str]:
        """The radios airplane mode switches: only the ones that are on."""
        return [k for k, v in self.present().items() if v]

    def to_restore(self) -> list[str]:
        """The radios airplane mode switched, still off: only those come back."""
        return [k for k in self.saved if self.present().get(k) is False]


def battery_glyph(percent: int, charging: bool) -> str:
    step = min(max((percent + 5) // 10 * 10, 10), 100)
    stem = "mdi:battery-charging" if charging else "mdi:battery"
    return stem if step >= 100 else f"{stem}-{step}"


def volume_glyph(volume: int, muted: bool) -> str:
    if muted or volume <= 0:
        return "mdi:volume-mute"
    return (
        "mdi:volume-low"
        if volume < 34
        else "mdi:volume-medium"
        if volume < 67
        else "mdi:volume-high"
    )


def tile_row(
    name: str, label: str, icon: str, on: bool, enabled: bool, subtitle: str
) -> dict[str, Any]:
    return {
        "kind": "tile", "name": name, "label": label, "icon": icon, "on": on, "enabled": enabled,
        "subtitle": subtitle, "state": "On" if on else "Off", "text": f"{label}, {subtitle}",
    }  # fmt: skip


@dataclass(slots=True)
class State:
    """Everything the module knows of the services (``None``: the service is absent)."""

    nm_present: bool = False
    wifi_device: bool = False
    wifi_on: bool = False
    wifi_hardware: bool = True
    wifi_name: str = ""
    wwan_on: bool | None = None
    bluez: Model = field(default_factory=Model)
    bluez_owner: bool = False
    profile: str = ""
    profiles: list[str] = field(default_factory=list)
    degraded: str = ""
    night_available: bool = False
    night_enabled: bool = False
    night_inhibited: bool = False
    night_cookie: int | None = None
    brightness: int | None = None
    brightness_max: int = 0
    brightness_min: int = 0
    volume: int | None = None
    muted: bool = False
    outputs: list[dict[str, Any]] = field(default_factory=list)
    outputs_open: bool = False
    battery_present: bool = False
    battery_percent: int = 0
    battery_charging: bool = False
    saved: set[str] = field(default_factory=set)

    def radios(self) -> Radios:
        bt = self.bluez.adapter is not None and not self.bluez.blocked
        return Radios(
            wifi=self.wifi_on if self.nm_present and self.wifi_device else None,
            wwan=self.wwan_on if self.nm_present else None,
            bluetooth=self.bluez.powered if bt else None,
            saved=self.saved,
        )


def tiles_of(state: State, wanted: list[str]) -> list[dict[str, Any]]:
    """The rows of the panel's switches in the order of ``Tiles``; a service that is absent is
    left out, whatever the list says."""
    rows: list[dict[str, Any]] = []
    for name in wanted:
        if name == "Wifi" and state.nm_present and state.wifi_device:
            hardware = state.wifi_hardware
            sub = (
                "Turned off by a switch"
                if not hardware
                else ((state.wifi_name or "On") if state.wifi_on else "Off")
            )
            rows.append(tile_row(name, "Wi-Fi", "mdi:wifi" if state.wifi_on else "mdi:wifi-off",
                                 state.wifi_on and hardware, hardware, sub))  # fmt: skip
        elif name == "Bluetooth" and state.bluez_owner and state.bluez.adapter is not None:
            blocked = state.bluez.blocked
            sub = "Blocked by a switch" if blocked else "On" if state.bluez.powered else "Off"
            glyph = "mdi:bluetooth" if state.bluez.powered else "mdi:bluetooth-off"
            on = state.bluez.powered and not blocked
            rows.append(tile_row(name, "Bluetooth", glyph, on, not blocked, sub))
        elif name == "Night_Light" and state.night_available:
            ours = state.night_cookie is not None
            paused = state.night_inhibited and not ours
            on = state.night_enabled and not state.night_inhibited
            if not state.night_enabled:
                sub, enabled = "Not turned on in the system settings", False
            elif paused:
                sub, enabled = "Paused by another application", False
            else:
                sub, enabled = ("On" if on else "Off"), True
            glyph = "mdi:weather-night" if on else "mdi:white-balance-sunny"
            rows.append(tile_row(name, "Night Light", glyph, on, enabled, sub))
        elif name == "Airplane":
            radios = state.radios()
            if radios.switchable:
                sub = "Some radios stay blocked" if radios.blocked else "On" if radios.on else "Off"
                rows.append(tile_row(name, "Airplane mode", "mdi:airplane", radios.on, True, sub))
        elif name == "Power_Profile" and state.profile:
            rows.append(
                {
                    "kind": "profile", "name": name, "label": "Power profile",
                    "profile": state.profile, "profiles": profile_choices(state),
                    "subtitle": (
                        DEGRADED_WORDS.get(state.degraded, "Reduced") if state.degraded else ""
                    ),
                    "text": f"Power profile, {PROFILE_WORDS.get(state.profile, state.profile)}",
                }
            )  # fmt: skip
    return rows


def lines_of(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The panel's lines: tiles two to a line, a profile row (or a lone tile at the end) alone."""
    lines: list[dict[str, Any]] = []
    pending: list[dict[str, Any]] = []
    for row in rows:
        if row["kind"] == "tile":
            pending.append(row)
            if len(pending) == 2:
                lines.append({"key": "+".join(r["name"] for r in pending), "items": pending})
                pending = []
        else:
            if pending:
                lines.append({"key": pending[0]["name"], "items": pending})
                pending = []
            lines.append({"key": row["name"], "items": [row]})
    if pending:
        lines.append({"key": pending[0]["name"], "items": pending})
    return lines


def profile_choices(state: State) -> list[dict[str, Any]]:
    listed = [p for p in PROFILES if p in state.profiles] or list(PROFILES)
    return [
        {
            "id": p,
            "label": PROFILE_WORDS[p],
            "on": p == state.profile,
            "name": f"{PROFILE_WORDS[p]}",
        }
        for p in listed
    ]


def sliders_of(state: State, wanted: list[str]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for name in wanted:
        if name == "Volume" and state.volume is not None:
            rows.append(
                {
                    "name": name, "label": "Volume", "value": state.volume, "muted": state.muted,
                    "outputs": state.outputs, "has_outputs": len(state.outputs) > 1,
                    "outputs_open": state.outputs_open and len(state.outputs) > 1,
                    "icon": volume_glyph(state.volume, state.muted),
                    "text": f"{state.volume} percent" + (", muted" if state.muted else ""),
                    "mute": "Unmute" if state.muted else "Mute",
                }
            )  # fmt: skip
        elif name == "Brightness" and state.brightness is not None and state.brightness_max > 0:
            percent = round(state.brightness * 100 / state.brightness_max)
            rows.append(
                {
                    "name": name, "label": "Brightness", "value": percent, "muted": False,
                    "icon": "mdi:brightness-6", "text": f"{percent} percent", "mute": "",
                    "outputs": [], "has_outputs": False, "outputs_open": False,
                }
            )  # fmt: skip
    return rows


def cluster_of(state: State) -> list[str]:
    """Up to three glyphs: network (airplane when airplane mode is on), sound, battery."""
    glyphs: list[str] = []
    if state.radios().on:
        glyphs.append("mdi:airplane")
    elif state.nm_present and state.wifi_device:
        glyphs.append("mdi:wifi" if state.wifi_on else "mdi:wifi-off")
    if state.volume is not None:
        glyphs.append(volume_glyph(state.volume, state.muted))
    if state.battery_present:
        glyphs.append(battery_glyph(state.battery_percent, state.battery_charging))
    return glyphs


def brightness_target(percent: float, maximum: int, floor: int) -> int:
    """The raw value for a slider percent, never below ``floor`` (the known safe minimum)."""
    raw = round(min(max(percent, 0), 100) * maximum / 100)
    return max(raw, floor)


class QuickMixin:
    """The state of the services and the actions. ``ctx`` is the module's context."""

    ctx: Any

    def __init__(self) -> None:
        self.state = State()
        self.clock = time.monotonic
        self.warned: set[tuple[str, str]] = set()
        self.watching: list[Any] = []  # the subscriptions of the open panel
        self.panel_open = False  # the panel's watches are on
        self.audio_sub: Any = None
        self.last_write: dict[str, float] = {}
        self.profile_service = PROFILE_SERVICES[0]
        self.error = ""

    # -- the module's lifecycle --

    def validate_use(self, use: UseRecord) -> None:
        pass  # a list that names something unknown is a warning, not an error

    def start(self) -> None:
        sysbus = self.ctx.dbus.system()
        self.nm = sysbus.proxy(NM, NM_PATH, NM, optional=True)
        self.nm.on_property_changed(
            lambda changed: self.ctx.call_soon(lambda: self.nm_changed(dict(changed))),
            interface=NM,
            initial=False,
        )
        sysbus.run(self.read_nm())
        up = sysbus.proxy(UPOWER, DISPLAY_DEVICE, DEVICE_INTERFACE, optional=True)
        up.on_property_changed(
            lambda changed: self.ctx.call_soon(lambda: self.battery_changed(dict(changed))),
            interface=DEVICE_INTERFACE,
            initial=True,
        )
        try:
            self.audio_sub = self.ctx.audio.on_changed(
                lambda audio: self.ctx.call_soon(lambda: self.audio_changed(audio))
            )
        except Exception as exc:  # no sound server client: the slider is left out
            self.ctx.log.debug(f"quick settings: no sound ({type(exc).__name__})")
        self.publish()

    def use_added(self, use: UseRecord) -> None:
        self.publish()

    def reload(self) -> None:
        self.publish()

    def stop(self) -> None:
        self.stop_watching()
        if self.audio_sub is not None:
            self.audio_sub.cancel()
            self.audio_sub = None
        self.release_night()

    # -- the cluster's services (always) --

    async def read_nm(self) -> None:
        nm = self.nm
        try:
            enabled = await nm.get("WirelessEnabled", interface=NM)
            hardware = await nm.get("WirelessHardwareEnabled", interface=NM)
            wwan = await nm.get("WwanEnabled", interface=NM)
            devices = await nm.call("GetDevices", interface=NM, timeout=CALL_TIMEOUT)
        except Exception as exc:
            self.ctx.log.debug(
                f"quick settings: NetworkManager is not there ({type(exc).__name__})"
            )
            return
        has_wifi = False
        bus = self.ctx.dbus.system()
        for path in devices or []:
            try:
                kind = await bus.proxy(NM, path, NM_ROOT, optional=True).get(
                    "DeviceType", interface=NM_ROOT
                )
            except Exception:
                continue
            has_wifi = has_wifi or kind == 2
        name = await self.active_name()
        self.ctx.call_soon(lambda: self.nm_read(enabled, hardware, wwan, has_wifi, name))

    async def active_name(self) -> str:
        try:
            primary = await self.nm.get("PrimaryConnection", interface=NM)
            if not primary or primary == "/":
                return ""
            active = self.ctx.dbus.system().proxy(
                NM, primary, "org.freedesktop.NetworkManager.Connection.Active", optional=True
            )
            return str(
                await active.get("Id", interface="org.freedesktop.NetworkManager.Connection.Active")
            )
        except Exception:
            return ""

    def nm_read(self, enabled: Any, hardware: Any, wwan: Any, has_wifi: bool, name: str) -> None:
        s = self.state
        s.nm_present, s.wifi_device = True, has_wifi
        s.wifi_on, s.wifi_hardware = bool(enabled), bool(hardware)
        s.wwan_on = bool(wwan) if isinstance(wwan, bool) else None
        s.wifi_name = name
        self.publish()

    def nm_changed(self, changed: Mapping[str, Any]) -> None:
        s = self.state
        if "WirelessEnabled" in changed:
            s.wifi_on = bool(changed["WirelessEnabled"])
        if "WirelessHardwareEnabled" in changed:
            s.wifi_hardware = bool(changed["WirelessHardwareEnabled"])
        if "WwanEnabled" in changed:
            s.wwan_on = bool(changed["WwanEnabled"])
        if "PrimaryConnection" in changed:
            self.ctx.dbus.system().run(self.refresh_name())
        self.publish()

    async def refresh_name(self) -> None:
        name = await self.active_name()

        def apply() -> None:
            self.state.wifi_name = name
            self.publish()

        self.ctx.call_soon(apply)

    def battery_changed(self, changed: Mapping[str, Any]) -> None:
        s = self.state
        if "IsPresent" in changed:
            s.battery_present = bool(changed["IsPresent"])
        if isinstance(changed.get("Percentage"), (int, float)):
            s.battery_percent = max(0, min(100, int(changed["Percentage"] + 0.5)))
        if isinstance(changed.get("State"), int):
            s.battery_charging = changed["State"] == 1
        self.publish()

    def audio_changed(self, audio: Any) -> None:
        s = self.state
        if audio is None:
            s.volume, s.outputs = None, []
        else:
            s.volume, s.muted = int(audio.volume), bool(audio.muted)
            current = getattr(getattr(audio, "output", None), "name", None)
            s.outputs = [
                {"id": o.name, "name": o.description, "current": o.name == current}
                for o in getattr(audio, "outputs", ())
            ]
        self.publish()

    # -- what is shown --

    def wanted(self, use: UseRecord) -> tuple[list[str], list[str]]:
        def warn(text: str) -> None:
            if (use.key, text) not in self.warned:
                self.warned.add((use.key, text))
                self.ctx.log.warning(text)

        tiles = names_of(use.params.get("Tiles", DEFAULT_TILES), TILE_NAMES, warn)
        sliders = names_of(use.params.get("Sliders", DEFAULT_SLIDERS), SLIDER_NAMES, warn)
        return tiles, sliders

    def popup_data(self, use: UseRecord) -> dict[str, Any]:
        tiles, sliders = self.wanted(use)
        rows = tiles_of(self.state, tiles)
        slide = sliders_of(self.state, sliders)
        return {
            "rows": rows, "lines": lines_of(rows), "has_rows": bool(rows),
            "sliders": slide, "has_sliders": bool(slide),
            "error": self.error, "has_error": bool(self.error),
        }  # fmt: skip

    def publish(self) -> None:
        if self.panel_open and not self.ctx.is_popup_open(POPUP):
            self.stop_watching()  # the panel was closed by a press outside it
        cluster = cluster_of(self.state)
        for use in list(self.ctx.uses.values()):
            icon = str(use.params.get("Icon") or "")
            glyphs = [icon] if icon else cluster
            self.ctx.send(
                "cluster", [{"glyph": g, "key": i} for i, g in enumerate(glyphs)], use=use
            )
            self.ctx.send("name", self.summary(), use=use)
            if self.ctx.is_popup_open(POPUP):
                self.ctx.update_popup(POPUP, self.popup_data(use))

    def summary(self) -> str:
        s = self.state
        parts = ["Quick settings"]
        if s.radios().on:
            parts.append("airplane mode")
        elif s.nm_present and s.wifi_device:
            parts.append("Wi-Fi on" if s.wifi_on else "Wi-Fi off")
        if s.volume is not None:
            parts.append("muted" if s.muted else f"volume {s.volume} percent")
        if s.battery_present:
            parts.append(f"battery {s.battery_percent} percent")
        return ", ".join(parts)

    # -- the panel --

    def do_open(self, event: Any) -> None:
        use = caller_use(self.ctx, event)
        if use is None:
            return
        if self.ctx.is_popup_open(POPUP):
            toggle_off(self.ctx, event, use, POPUP)
            self.stop_watching()
            return
        self.error = ""
        self.state.outputs_open = False
        self.ctx.popup(POPUP, data=self.popup_data(use), use=use)
        self.start_watching()

    def do_close(self, event: Any) -> None:
        use = caller_use(self.ctx, event)
        if use is not None and self.ctx.is_popup_open(POPUP):
            toggle_off(self.ctx, event, use, POPUP)
        self.stop_watching()

    def start_watching(self) -> None:
        """Read what the cluster does not follow, and watch it while the panel is open."""
        if self.panel_open:
            return
        self.panel_open = True
        sysbus, session = self.ctx.dbus.system(), self.ctx.dbus.session()
        tiles = set()
        for use in self.ctx.uses.values():
            tiles.update(self.wanted(use)[0])
        sliders = set()
        for use in self.ctx.uses.values():
            sliders.update(self.wanted(use)[1])
        if tiles & {"Bluetooth", "Airplane"}:
            self.watching.append(
                sysbus.watch_prefix(
                    BLUEZ,
                    lambda n: self.ctx.call_soon(lambda: self.bluez_added(n)),
                    lambda n: self.ctx.call_soon(lambda: self.bluez_removed(n)),
                )
            )
        if tiles & {"Power_Profile"}:
            sysbus.run(self.read_profiles())
        if tiles & {"Night_Light"}:
            session.run(self.read_night())
        if "Brightness" in sliders:
            session.run(self.read_brightness())

    def stop_watching(self) -> None:
        for sub in self.watching:
            try:
                sub.cancel()
            except Exception:
                pass
        self.watching.clear()
        self.panel_open = False

    def alive(self) -> bool:
        """Callbacks of the watches are ignored once the panel has closed."""
        return self.panel_open

    # -- the services the panel reads --

    async def read_profiles(self) -> None:
        sysbus = self.ctx.dbus.system()
        for name, path in PROFILE_SERVICES:
            proxy = sysbus.proxy(name, path, name, optional=True)
            try:
                active = await proxy.get("ActiveProfile", interface=name)
                listed = await proxy.get("Profiles", interface=name)
                degraded = await proxy.get("PerformanceDegraded", interface=name)
            except Exception:
                continue
            profiles = [str(p.get("Profile")) for p in listed or [] if isinstance(p, dict)]
            sub = proxy.on_property_changed(
                lambda changed, n=name: self.ctx.call_soon(
                    lambda: self.profile_changed(n, dict(changed))
                ),
                interface=name,
                initial=False,
            )
            self.watching.append(sub)
            self.profile_service = (name, path)

            def apply(a: Any = active, p: list[str] = profiles, d: Any = degraded) -> None:
                self.state.profile, self.state.profiles = str(a), p
                self.state.degraded = str(d or "")
                self.publish()

            self.ctx.call_soon(apply)
            return

    def profile_changed(self, service: str, changed: Mapping[str, Any]) -> None:
        if not self.alive():
            return
        if "ActiveProfile" in changed:
            self.state.profile = str(changed["ActiveProfile"])
        if "PerformanceDegraded" in changed:
            self.state.degraded = str(changed["PerformanceDegraded"] or "")
        self.publish()

    async def read_night(self) -> None:
        session = self.ctx.dbus.session()
        proxy = session.proxy(NIGHT, NIGHT_PATH, NIGHT_INTERFACE, optional=True)
        try:
            available = await proxy.get("available", interface=NIGHT_INTERFACE)
            enabled = await proxy.get("enabled", interface=NIGHT_INTERFACE)
            inhibited = await proxy.get("inhibited", interface=NIGHT_INTERFACE)
        except Exception:
            return
        self.watching.append(
            proxy.on_property_changed(
                lambda changed: self.ctx.call_soon(lambda: self.night_changed(dict(changed))),
                interface=NIGHT_INTERFACE,
                initial=False,
            )
        )

        def apply() -> None:
            s = self.state
            s.night_available, s.night_enabled, s.night_inhibited = (
                bool(available), bool(enabled), bool(inhibited),
            )  # fmt: skip
            self.publish()

        self.ctx.call_soon(apply)

    def night_changed(self, changed: Mapping[str, Any]) -> None:
        if not self.alive():
            return
        s = self.state
        if "available" in changed:
            s.night_available = bool(changed["available"])
        if "enabled" in changed:
            s.night_enabled = bool(changed["enabled"])
        if "inhibited" in changed:
            s.night_inhibited = bool(changed["inhibited"])
        self.publish()

    async def read_brightness(self) -> None:
        session = self.ctx.dbus.session()
        proxy = session.proxy(POWER, BRIGHTNESS_PATH, BRIGHTNESS_INTERFACE, optional=True)
        try:
            maximum = int(await proxy.call("brightnessMax", timeout=CALL_TIMEOUT))
            raw = int(await proxy.call("brightness", timeout=CALL_TIMEOUT))
        except Exception:
            return
        try:
            floor = int(await proxy.call("knownSafeBrightnessMin", timeout=CALL_TIMEOUT))
        except Exception:
            floor = 0
        self.watching.append(
            proxy.on_signal(
                "brightnessChanged",
                lambda value: self.ctx.call_soon(lambda: self.brightness_changed(value)),
            )
        )

        def apply() -> None:
            s = self.state
            s.brightness, s.brightness_max, s.brightness_min = raw, maximum, floor
            self.publish()

        self.ctx.call_soon(apply)

    def brightness_changed(self, raw: Any) -> None:
        if self.alive() and isinstance(raw, int):
            self.state.brightness = raw
            self.publish()

    # -- BlueZ (only with an owner) --

    def bluez_added(self, name: str) -> None:
        if name != BLUEZ or not self.alive() or self.state.bluez_owner:
            return
        self.state.bluez_owner = True
        sysbus = self.ctx.dbus.system()
        om = sysbus.proxy(BLUEZ, "/", OBJECT_MANAGER, optional=True)

        async def read() -> None:
            try:
                objects = await om.call("GetManagedObjects", timeout=CALL_TIMEOUT)
            except Exception:
                return
            self.ctx.call_soon(lambda: self.bluez_read(objects))

        sysbus.run(read())

    def bluez_read(self, objects: Mapping[str, Any]) -> None:
        if not self.alive():
            return
        self.state.bluez.load(objects if isinstance(objects, Mapping) else {})
        adapter = self.state.bluez.adapter
        if adapter is not None:
            proxy = self.ctx.dbus.system().proxy(BLUEZ, adapter, ADAPTER, optional=True)
            self.watching.append(
                proxy.on_property_changed(
                    lambda changed, p=adapter: self.ctx.call_soon(
                        lambda: self.bluez_changed(p, dict(changed))
                    ),
                    interface=ADAPTER,
                    initial=False,
                )
            )
        self.publish()

    def bluez_changed(self, path: str, changed: Mapping[str, Any]) -> None:
        if self.alive():
            self.state.bluez.changed(path, ADAPTER, changed)
            self.publish()

    def bluez_removed(self, name: str) -> None:
        if name == BLUEZ:
            self.state.bluez_owner = False
            self.state.bluez.clear()
            self.publish()

    # -- the actions' work --

    def fail(self, text: str) -> None:
        """A write that failed: the real state is shown again, with the reason, said at once."""
        self.error = text
        self.ctx.log.warning(text)
        self.ctx.announce(text, politeness="assertive")
        self.publish()

    def write(self, bus: Any, coro: Any, reason: str, then: Any = None) -> None:
        def done(f: Any) -> None:
            try:
                f.result()
            except Exception:
                self.ctx.call_soon(lambda: self.fail(reason))
                return
            if then is not None:
                self.ctx.call_soon(then)

        bus.run(coro).add_done_callback(done)

    def set_nm(self, prop: str, value: bool, reason: str) -> None:
        async def go() -> None:
            await self.nm.set(prop, value, "b", interface=NM, timeout=CALL_TIMEOUT)

        self.write(self.ctx.dbus.system(), go(), reason)

    def set_bluetooth(self, value: bool, reason: str) -> None:
        adapter = self.state.bluez.adapter
        if adapter is None or not self.state.bluez_owner:
            return
        proxy = self.ctx.dbus.system().proxy(BLUEZ, adapter, ADAPTER, optional=True)

        async def go() -> None:
            await proxy.set("Powered", value, "b", interface=ADAPTER, timeout=CALL_TIMEOUT)

        def then() -> None:
            self.state.bluez.changed(adapter, ADAPTER, {"Powered": value})
            self.publish()

        self.write(self.ctx.dbus.system(), go(), reason, then)

    def do_toggle(self, event: Any, tile: str) -> None:
        s = self.state
        self.error = ""
        if tile == "Wifi" and s.nm_present:
            self.set_nm("WirelessEnabled", not s.wifi_on, "Could not switch Wi-Fi")
        elif tile == "Bluetooth":
            self.set_bluetooth(not s.bluez.powered, "Could not switch Bluetooth")
        elif tile == "Night_Light":
            self.toggle_night()
        elif tile == "Airplane":
            self.toggle_airplane()

    def toggle_night(self) -> None:
        s = self.state
        proxy = self.ctx.dbus.session().proxy(NIGHT, NIGHT_PATH, NIGHT_INTERFACE, optional=True)
        if s.night_cookie is not None:
            cookie = s.night_cookie
            s.night_cookie = None

            async def release() -> None:
                await proxy.call(
                    "uninhibit", [cookie], "u", interface=NIGHT_INTERFACE, timeout=CALL_TIMEOUT
                )

            self.write(self.ctx.dbus.session(), release(), "Could not turn Night Light on")
        elif s.night_enabled and not s.night_inhibited:

            async def hold() -> None:
                cookie = await proxy.call(
                    "inhibit", interface=NIGHT_INTERFACE, timeout=CALL_TIMEOUT
                )
                self.ctx.call_soon(lambda: self.night_held(cookie))

            self.write(self.ctx.dbus.session(), hold(), "Could not turn Night Light off")

    def night_held(self, cookie: Any) -> None:
        if isinstance(cookie, int):
            self.state.night_cookie = cookie
            self.state.night_inhibited = True
        self.publish()

    def release_night(self) -> None:
        cookie, self.state.night_cookie = self.state.night_cookie, None
        if cookie is None:
            return
        proxy = self.ctx.dbus.session().proxy(NIGHT, NIGHT_PATH, NIGHT_INTERFACE, optional=True)

        async def release() -> None:
            await proxy.call(
                "uninhibit", [cookie], "u", interface=NIGHT_INTERFACE, timeout=CALL_TIMEOUT
            )

        try:
            self.ctx.dbus.session().run(release())
        except Exception:
            pass

    def toggle_airplane(self) -> None:
        s = self.state
        radios = s.radios()
        if radios.on:  # back: only what this module turned off
            for radio in radios.to_restore():
                self.switch(radio, True)
            s.saved.clear()
        else:
            for radio in radios.to_turn_off():
                s.saved.add(radio)
                self.switch(radio, False)
        self.publish()

    def switch(self, radio: str, value: bool) -> None:
        reason = "Could not switch the radios"
        if radio == "wifi":
            self.set_nm("WirelessEnabled", value, reason)
        elif radio == "wwan":
            self.set_nm("WwanEnabled", value, reason)
        elif radio == "bluetooth":
            self.set_bluetooth(value, reason)

    def do_set_profile(self, event: Any, name: str) -> None:
        if name not in PROFILES or not self.state.profile:
            return
        service, path = self.profile_service
        proxy = self.ctx.dbus.system().proxy(service, path, service, optional=True)

        async def go() -> None:
            await proxy.set("ActiveProfile", name, "s", interface=service, timeout=CALL_TIMEOUT)

        def then() -> None:
            self.state.profile = name
            self.publish()

        self.error = ""
        self.write(self.ctx.dbus.system(), go(), "Could not change the power profile", then)

    def allowed(self, key: str, final: bool) -> bool:
        """At most 20 writes a second while dragging; the last value on release."""
        now = self.clock()
        if final or now - self.last_write.get(key, -1e9) >= DRAG_EVERY:
            self.last_write[key] = now
            return True
        return False

    def do_set_volume(self, event: Any, n: float, final: bool = False) -> None:
        if self.state.volume is None or not self.allowed("volume", bool(final)):
            return
        percent = min(max(float(n), 0), 100)
        self.state.volume = int(percent)
        future = self.ctx.audio.set_volume(percent)
        future.add_done_callback(
            lambda f: (
                f.exception()
                and self.ctx.call_soon(lambda: self.fail("Could not change the volume"))
            )
        )

    def do_show_outputs(self, event: Any) -> None:
        """The chevron of the volume row: the list of outputs opens and closes inside the panel."""
        self.state.outputs_open = not self.state.outputs_open
        self.publish()

    def do_set_output(self, event: Any, id: str) -> None:
        if id not in {o["id"] for o in self.state.outputs}:
            return  # only an output the sound server listed
        self.state.outputs_open = False
        future = self.ctx.audio.set_output(id)
        future.add_done_callback(
            lambda f: (
                f.exception()
                and self.ctx.call_soon(lambda: self.fail("Could not change the output"))
            )
        )
        self.publish()

    def do_set_mute(self, event: Any, on: bool) -> None:
        if self.state.volume is None:
            return
        future = self.ctx.audio.set_muted(bool(on))
        future.add_done_callback(
            lambda f: (
                f.exception()
                and self.ctx.call_soon(lambda: self.fail("Could not change the sound"))
            )
        )

    def do_set_brightness(self, event: Any, n: float, final: bool = False) -> None:
        s = self.state
        if (
            s.brightness is None
            or s.brightness_max <= 0
            or not self.allowed("brightness", bool(final))
        ):
            return
        raw = brightness_target(float(n), s.brightness_max, s.brightness_min)
        s.brightness = raw
        proxy = self.ctx.dbus.session().proxy(
            POWER, BRIGHTNESS_PATH, BRIGHTNESS_INTERFACE, optional=True
        )

        async def go() -> None:
            await proxy.call(
                "setBrightnessSilent",
                [raw],
                "i",
                interface=BRIGHTNESS_INTERFACE,
                timeout=CALL_TIMEOUT,
            )

        self.write(self.ctx.dbus.session(), go(), "Could not change the brightness")
