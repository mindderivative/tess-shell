"""The Peripherals module (Peripherals Module): the battery of wireless devices UPower knows (mouse,
keyboard, headset, gamepad ...). It reads UPower only and never changes anything.

The bus daemon is asked ``NameHasOwner`` first, so nothing is started by activation. The devices
come from ``EnumerateDevices`` and the ``DeviceAdded`` and ``DeviceRemoved`` signals; each device's
properties follow ``PropertiesChanged``. No timer, no polling.

Privacy: a device's name (``Model``) is shown on the Bar and in the Popup and is never logged,
written to a file or put in an error text; a log line holds a kind and a short id only."""

from __future__ import annotations

import hashlib
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any

from tess_shell.modules.calls import caller_use, toggle_off

if TYPE_CHECKING:
    from tess_shell.modules.context import UseRecord

UPOWER = "org.freedesktop.UPower"
UPOWER_PATH = "/org/freedesktop/UPower"
UPOWER_INTERFACE = "org.freedesktop.UPower"
DEVICE_INTERFACE = "org.freedesktop.UPower.Device"
POPUP = "Peripherals_Popup"
CALL_TIMEOUT = 5.0
MAX_DEVICES = 32  # more than a person owns: a bound on what an answer can make us hold
MAX_NAME = 64

# UPower's device ``Type`` -> (kind, mdi icon); the media player, pen, speakers, remote and
# wearable are all "Other"
KINDS: dict[int, tuple[str, str]] = {
    5: ("Mouse", "mouse"),
    6: ("Keyboard", "keyboard"),
    12: ("Gaming input", "gamepad-variant"),
    14: ("Touchpad", "gesture-tap"),
    17: ("Headset", "headset"),
    19: ("Headphones", "headphones"),
    9: ("Other", "devices"),
    13: ("Other", "devices"),
    18: ("Other", "devices"),
    22: ("Other", "devices"),
    26: ("Other", "devices"),
}
# UPower's ``State``
CHARGING, DISCHARGING, EMPTY, FULL = 1, 2, 3, 4
WORDS = {CHARGING: "Charging", DISCHARGING: "Discharging", EMPTY: "Empty", FULL: "Full"}
LOW_LEVELS = (3, 4, 5)  # ``WarningLevel``: low, critical, action


def check_params(params: Any) -> None:
    """Reject a use's bad params at load (``ValueError``)."""
    threshold = params.get("Threshold", 20)
    if isinstance(threshold, bool) or not isinstance(threshold, int | float):
        raise ValueError("Threshold is a number from 1 to 99")
    if not 1 <= threshold <= 99:
        raise ValueError("Threshold is a number from 1 to 99")


def short_id(path: str) -> str:
    """A short stable id for a device: not its path."""
    return "d" + hashlib.sha1(path.encode()).hexdigest()[:8]  # noqa: S324 - an id, not a secret


def is_peripheral(props: Mapping[str, Any]) -> bool:
    """A device of a kind this module shows, not mains-powered and present."""
    kind = props.get("Type")
    return (
        isinstance(kind, int)
        and not isinstance(kind, bool)
        and kind in KINDS
        and props.get("PowerSupply") is not True
        and props.get("IsPresent", True) is not False
    )


def record(path: str, props: Mapping[str, Any], threshold: float) -> dict[str, Any]:
    """What one device is for the module: a plain record (``percent`` is -1 when unknown)."""
    kind, icon = KINDS[int(props["Type"])]
    raw = props.get("Percentage")
    percent = -1
    if isinstance(raw, int | float) and not isinstance(raw, bool) and raw == raw:
        percent = max(0, min(100, int(float(raw) + 0.5)))
    state = props.get("State")
    state_code = state if isinstance(state, int) and not isinstance(state, bool) else 0
    warning = props.get("WarningLevel")
    warned = isinstance(warning, int) and warning in LOW_LEVELS
    name = str(props.get("Model") or "").strip()[:MAX_NAME] or kind
    return {
        "id": short_id(path),
        "name": name,
        "kind": kind,
        "icon": icon,
        "percent": percent,
        "state": WORDS.get(state_code, "Unknown"),
        "code": state_code,
        "low": warned or (0 <= percent <= threshold),
    }


def shown(
    devices: list[dict[str, Any]], only_low: bool, hide_charging: bool
) -> list[dict[str, Any]]:
    """The devices to show: lowest first, unknown last; ``Only_Low`` keeps the low ones,
    ``Hide_Charging`` drops those charging or full."""
    keep = [
        d
        for d in devices
        if (not only_low or d["low"]) and not (hide_charging and d["code"] in (CHARGING, FULL))
    ]
    return sorted(keep, key=lambda d: (d["percent"] < 0, d["percent"], d["name"].casefold()))


def label_text(rows: list[dict[str, Any]]) -> str:
    known = [d["percent"] for d in rows if d["percent"] >= 0]
    return f"Peripheral batteries, lowest {min(known)} %" if known else "Peripheral batteries"


def row_label(device: dict[str, Any]) -> str:
    percent = f"{device['percent']} percent" if device["percent"] >= 0 else "unknown"
    return f"{device['name']}, {percent}, {device['state'].lower()}"


class PeripheralsMixin:
    """State and actions; ``ctx`` is the module's context. One UPower subscription for every use."""

    ctx: Any

    def __init__(self) -> None:
        self.props: dict[str, dict[str, Any]] = {}  # device path -> its properties
        self.subs: dict[str, Any] = {}  # device path -> its property subscription
        self.root_subs: list[Any] = []
        self.owner = False
        self.stopped = False
        self.generation = 0  # a read that started before a newer one changes nothing
        self.first = True  # the first reading is not a change to announce
        self.was_low: set[str] = set()

    # -- the lifecycle --

    def validate_use(self, use: UseRecord) -> None:
        check_params(use.params)

    def params(self) -> Any:
        use = next(iter(self.ctx.uses.values()), None)
        return use.params if use is not None else {}

    def start(self) -> None:
        self.stopped = False
        bus = self.ctx.dbus.system()
        root = bus.proxy(UPOWER, UPOWER_PATH, UPOWER_INTERFACE, optional=True)
        self.root_subs = [
            root.on_signal(
                "DeviceAdded",
                lambda path, *r: self.ctx.call_soon(lambda: self.device_added(path)),
                interface=UPOWER_INTERFACE,
            ),
            root.on_signal(
                "DeviceRemoved",
                lambda path, *r: self.ctx.call_soon(lambda: self.device_removed(path)),
                interface=UPOWER_INTERFACE,
            ),
        ]
        self.reread()
        self.publish()

    def reread(self) -> None:
        self.generation += 1
        self.ctx.dbus.system().run(self.read_all(self.generation))

    def reload(self) -> None:
        self.publish()

    def use_added(self, use: UseRecord) -> None:
        self.publish()

    def stop(self) -> None:
        self.stopped = True
        for sub in [*self.subs.values(), *self.root_subs]:
            sub.cancel()
        self.subs.clear()
        self.root_subs.clear()
        self.close_popup()
        self.props.clear()
        self.owner = False

    def on_service_found(self, name: str) -> None:
        if name == UPOWER:
            self.ctx.call_soon(self.reread)

    def on_service_lost(self, name: str) -> None:
        if name == UPOWER:
            self.ctx.call_soon(self.gone)

    def gone(self) -> None:
        if self.stopped:
            return
        self.owner = False
        self.drop_all()
        self.publish()

    def drop_all(self) -> None:
        for sub in self.subs.values():
            sub.cancel()
        self.subs.clear()
        self.props.clear()

    # -- reading (service thread, then the loop) --

    async def read_all(self, generation: int) -> None:
        """Ask the bus daemon whether anybody owns UPower (it never starts a service), then list
        the devices."""
        bus = self.ctx.dbus.system()
        daemon = bus.proxy("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus")
        try:
            owned = await daemon.call("NameHasOwner", [UPOWER], "s", timeout=CALL_TIMEOUT)
            if owned is not True:
                self.ctx.call_soon(self.gone)
                return
            root = bus.proxy(UPOWER, UPOWER_PATH, UPOWER_INTERFACE, optional=True)
            paths = await root.call("EnumerateDevices", interface=UPOWER_INTERFACE)
        except Exception as exc:
            self.ctx.log.debug(f"peripherals: could not read ({type(exc).__name__})")
            self.ctx.call_soon(self.gone)
            return
        listed = [str(p) for p in list(paths or [])[:MAX_DEVICES]]
        self.ctx.call_soon(lambda: self.listed(generation, listed))

    def listed(self, generation: int, paths: list[str]) -> None:
        if self.stopped or generation != self.generation:
            return
        self.owner = True
        self.drop_all()
        for path in paths:
            self.watch(path)
        self.publish()

    def watch(self, path: str) -> None:
        """Follow one device's properties (the first callback holds all of them)."""
        if path in self.subs or len(self.subs) >= MAX_DEVICES or not self.owner:
            return
        proxy = self.ctx.dbus.system().proxy(UPOWER, path, DEVICE_INTERFACE, optional=True)
        self.subs[path] = proxy.on_property_changed(
            lambda changed: self.ctx.call_soon(lambda: self.changed(path, dict(changed))),
            interface=DEVICE_INTERFACE,
        )

    def device_added(self, path: Any) -> None:
        if not self.stopped and isinstance(path, str):
            self.watch(path)

    def device_removed(self, path: Any) -> None:
        if self.stopped or not isinstance(path, str):
            return
        sub = self.subs.pop(path, None)
        if sub is not None:
            sub.cancel()
        if self.props.pop(path, None) is not None:
            self.publish()

    def changed(self, path: str, changed: dict[str, Any]) -> None:
        if self.stopped or path not in self.subs:
            return
        self.props.setdefault(path, {}).update(changed)
        self.publish()

    # -- what is shown --

    def devices(self) -> list[dict[str, Any]]:
        threshold = float(self.params().get("Threshold", 20))
        return [
            record(path, props, threshold)
            for path, props in self.props.items()
            if is_peripheral(props)
        ]

    def rows(self) -> list[dict[str, Any]]:
        params = self.params()
        only_low = bool(params.get("Only_Low", False))
        return shown(self.devices(), only_low, bool(params.get("Hide_Charging", False)))

    def popup_data(self, rows: list[dict[str, Any]] | None = None) -> dict[str, Any]:
        rows = self.rows() if rows is None else rows
        return {
            "devices": [{**d, "label": row_label(d)} for d in rows],
            "has_devices": bool(rows),
        }

    def publish(self) -> None:
        rows = self.rows() if self.owner else []
        known = [d["percent"] for d in rows if d["percent"] >= 0]
        values: dict[str, Any] = {
            "available": self.owner and bool(rows),
            "count": len(rows),
            "lowest": min(known) if known else -1,
            "icon": rows[0]["icon"] if rows else "",
            "devices": [{**d, "label": row_label(d)} for d in rows],
            "label": label_text(rows),
            "text": (f"{min(known)} %" if known else "?") if rows else "",
        }
        for key, value in values.items():
            self.ctx.send(key, value)
        if self.ctx.is_popup_open(POPUP):
            self.ctx.update_popup(POPUP, self.popup_data(rows))
        self.announce_low()

    def announce_low(self) -> None:
        """A device that crosses below the threshold is said once, politely, with ``Announce``;
        the first reading says nothing. The words name the kind, never the device."""
        low = {d["id"]: d for d in self.devices() if d["low"] and d["percent"] >= 0}
        if self.first:
            if self.owner:
                self.first = False
                self.was_low = set(low)
            return
        fresh = [d for i, d in low.items() if i not in self.was_low]
        self.was_low = set(low)
        if fresh and bool(self.params().get("Announce", False)):
            kinds = ", ".join(sorted({d["kind"].lower() for d in fresh}))
            self.ctx.announce(f"Low battery: {kinds}", politeness="polite")

    # -- the actions' work --

    def do_open(self, event: Any) -> None:
        use = caller_use(self.ctx, event)
        if use is None or not self.owner:
            return
        if self.ctx.is_popup_open(POPUP):
            toggle_off(self.ctx, event, use, POPUP)
            return
        rows = self.rows()
        if rows:
            self.ctx.popup(POPUP, data=self.popup_data(rows), use=use)

    def do_close(self, event: Any) -> None:
        self.close_popup()

    def close_popup(self) -> None:
        if self.ctx.is_popup_open(POPUP):
            use = next(iter(self.ctx.uses.values()), None)
            if use is not None:
                self.ctx.popup(POPUP, use=use)
