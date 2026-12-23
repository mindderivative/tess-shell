"""The Bluetooth module: a front for BlueZ on the system bus (Bluetooth Module).

The pure parts (:class:`Model`, the glyphs and the texts) read BlueZ's objects and properties and
say what to show; :class:`BluetoothMixin` watches the bus and does the calls. The module never calls
``org.bluez`` unless the name has an owner (a call would start the service): it follows the name
with a prefix watch and reads the managed objects only when an owner appears. It pairs, scans,
removes and trusts nothing and registers no agent. Nothing it logs holds a device name or address.
The shipped module extends ``Module`` directly and keeps its ``@action`` methods."""

from __future__ import annotations

import time
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from tess_shell.modules.calls import caller_use, toggle_off

if TYPE_CHECKING:
    from tess_shell.modules.context import UseRecord

BLUEZ = "org.bluez"
OBJECT_MANAGER = "org.freedesktop.DBus.ObjectManager"
ADAPTER = "org.bluez.Adapter1"
DEVICE = "org.bluez.Device1"
BATTERY = "org.bluez.Battery1"
POPUP = "Bluetooth_Popup"
CALL_TIMEOUT = 30.0  # BlueZ may take long to connect
LOW_BATTERY = 10

TYPE_ICONS = {
    "audio-headphones": ("mdi:headphones", "headphones"),
    "audio-headset": ("mdi:headset", "headset"),
    "audio-card": ("mdi:speaker", "speaker"),
    "input-keyboard": ("mdi:keyboard", "keyboard"),
    "input-mouse": ("mdi:mouse", "mouse"),
    "input-gaming": ("mdi:gamepad-variant", "game controller"),
    "input-tablet": ("mdi:tablet", "tablet"),
    "phone": ("mdi:cellphone", "phone"),
    "computer": ("mdi:laptop", "computer"),
    "printer": ("mdi:printer", "printer"),
    "camera-photo": ("mdi:camera", "camera"),
    "camera-video": ("mdi:camera", "camera"),
}
OTHER_TYPE = ("mdi:bluetooth", "device")


def type_of(icon: Any) -> tuple[str, str]:
    """The glyph and the word for a BlueZ ``Icon`` value; any other value is a plain device."""
    return TYPE_ICONS.get(str(icon), OTHER_TYPE)


def battery_glyph(percent: int) -> str:
    """The Bar glyph for a connected main device with a level: below 10 an alert, 95 and up a full
    one, else the nearest ten, half up."""
    if percent < LOW_BATTERY:
        return "mdi:battery-alert-bluetooth"
    if percent >= 95:
        return "mdi:battery-bluetooth"
    return f"mdi:battery-{(percent + 5) // 10 * 10}-bluetooth"


@dataclass(slots=True)
class Dev:
    path: str
    alias: str = ""
    name: str = ""
    address: str = ""
    icon: str = ""
    paired: bool = False
    connected: bool = False
    battery: int | None = None

    @property
    def shown_name(self) -> str:
        return self.alias or self.name or self.address


@dataclass(slots=True)
class Model:
    """BlueZ's objects as far as the module needs them. ``show_battery`` false means the battery
    interface is not read at all."""

    show_battery: bool = True
    show_unnamed: bool = False
    adapters: dict[str, dict[str, Any]] = field(default_factory=dict)
    devices: dict[str, Dev] = field(default_factory=dict)

    def clear(self) -> None:
        self.adapters.clear()
        self.devices.clear()

    def load(self, objects: Mapping[str, Mapping[str, Mapping[str, Any]]]) -> None:
        self.clear()
        for path, interfaces in objects.items():
            self.add(path, interfaces)

    def add(self, path: str, interfaces: Mapping[str, Mapping[str, Any]]) -> None:
        if ADAPTER in interfaces:
            self.adapters[path] = dict(interfaces[ADAPTER])
        if DEVICE in interfaces:
            self.changed(path, DEVICE, interfaces[DEVICE])
        if BATTERY in interfaces:
            self.changed(path, BATTERY, interfaces[BATTERY])

    def remove(self, path: str, interfaces: list[str]) -> None:
        if ADAPTER in interfaces:
            self.adapters.pop(path, None)
        if DEVICE in interfaces:
            self.devices.pop(path, None)
        elif BATTERY in interfaces and path in self.devices:
            self.devices[path].battery = None

    def changed(self, path: str, interface: str, props: Mapping[str, Any]) -> None:
        if interface == ADAPTER and path in self.adapters:
            self.adapters[path].update(props)
        elif interface == DEVICE:
            dev = self.devices.setdefault(path, Dev(path))
            for key, value in props.items():
                if key == "Alias":
                    dev.alias = str(value)
                elif key == "Name":
                    dev.name = str(value)
                elif key == "Address":
                    dev.address = str(value)
                elif key == "Icon":
                    dev.icon = str(value)
                elif key == "Paired":
                    dev.paired = bool(value)
                elif key == "Connected":
                    dev.connected = bool(value)
        elif interface == BATTERY and self.show_battery and path in self.devices:
            level = props.get("Percentage")
            if isinstance(level, int) and not isinstance(level, bool) and 0 <= level <= 100:
                self.devices[path].battery = level

    # -- what it says --

    @property
    def adapter(self) -> str | None:
        """The first adapter by object path."""
        return min(self.adapters) if self.adapters else None

    @property
    def powered(self) -> bool:
        a = self.adapter
        return a is not None and self.adapters[a].get("Powered") is True

    @property
    def blocked(self) -> bool:
        a = self.adapter
        return a is not None and self.adapters[a].get("PowerState") == "off-blocked"

    def rows(self) -> list[Dev]:
        """Paired devices of the adapter in use, by name (case-insensitive) then address; a device
        with no name is left out unless ``show_unnamed``."""
        a = self.adapter
        if a is None:
            return []
        found = [
            d
            for p, d in self.devices.items()
            if p.startswith(a + "/") and d.paired and (d.name or self.show_unnamed)
        ]  # an unnamed device has BlueZ's own alias (its address): hidden unless asked for
        return sorted(found, key=lambda d: (d.shown_name.casefold(), d.address))


@dataclass(slots=True)
class Ui:
    """What the module adds to BlueZ's state: the asked power position, the connects that run, the
    errors that are shown."""

    asked: bool | None = None  # the switch's asked position until BlueZ answers
    power_error: str = ""
    connecting: set[str] = field(default_factory=set)
    cancelled: set[str] = field(default_factory=set)
    errors: dict[str, str] = field(default_factory=dict)
    footer: str = ""
    lit: str = ""  # the row the keys are on (a device path), "" for none
    search: str = ""  # the letters typed to jump to a name, ended a second after the last one
    typed_at: float = 0.0


def state_text(dev: Dev, ui: Ui, show_battery: bool) -> str:
    if dev.path in ui.errors:
        return ui.errors[dev.path]
    if dev.path in ui.connecting:
        return "Connecting"
    if dev.connected:
        if show_battery and dev.battery is not None:
            return f"Connected, {dev.battery} %"
        return "Connected"
    return "Not connected"


SEARCH_PAUSE = 1.0  # seconds after which typed letters start a new search


def next_lit(rows: list[Dev], lit: str, key: str) -> str:
    """The row the keys move to: Down and Up go one row (the first Down lights the first row, the
    first Up the last; no wrap), Home and End to the ends. ``""`` when there are no rows."""
    if not rows:
        return ""
    ids = [d.path for d in rows]
    at = ids.index(lit) if lit in ids else -1
    if key == "arrow_down":
        return ids[min(at + 1, len(ids) - 1)]
    if key == "arrow_up":
        return ids[len(ids) - 1 if at < 0 else max(at - 1, 0)]
    if key == "home":
        return ids[0]
    if key == "end":
        return ids[-1]
    return lit


def jump_to(rows: list[Dev], lit: str, search: str) -> str:
    """The next row after ``lit`` (round the end) whose name starts with ``search``, any case; the
    row stays when none does."""
    if not rows or not search:
        return lit
    ids = [d.path for d in rows]
    start = ids.index(lit) + 1 if lit in ids else 0
    for d in rows[start:] + rows[:start]:
        if d.shown_name.casefold().startswith(search.casefold()):
            return d.path
    return lit


def row_of(dev: Dev, ui: Ui, show_battery: bool) -> dict[str, Any]:
    glyph, word = type_of(dev.icon)
    connecting = dev.path in ui.connecting
    text = state_text(dev, ui, show_battery)
    return {
        "id": dev.path,
        "name": dev.shown_name,
        "icon": glyph,
        "state": text,
        "connected": dev.connected,
        "connecting": connecting,
        "has_error": dev.path in ui.errors,
        "lit": dev.path == ui.lit,
        "action": "Cancel" if connecting else "Disconnect" if dev.connected else "Connect",
        "label": f"{dev.shown_name}, {word}, {text}",
    }


def summary(model: Model, glyph_rows: list[Dev], show_battery: bool) -> tuple[str, str]:
    """The accessible name and the tooltip of the Bar button."""
    if model.adapter is None:
        return "Bluetooth", "Bluetooth"
    if model.blocked:
        return "Bluetooth, blocked", "Bluetooth is blocked"
    if not model.powered:
        return "Bluetooth, off", "Bluetooth is off"
    connected = [d for d in glyph_rows if d.connected]
    if not connected:
        return "Bluetooth, on", "Bluetooth is on"
    count = len(connected)
    name = f"Bluetooth, on, {count} device{'s' if count != 1 else ''} connected"
    parts = []
    for d in connected:
        level = f" {d.battery} %" if show_battery and d.battery is not None else ""
        parts.append(f"{d.shown_name}{level}")
    return name, "Bluetooth: " + ", ".join(parts)


def bar_glyph(model: Model, rows: list[Dev], icon: str, show_battery: bool) -> str:
    if not model.powered or model.blocked:
        return "mdi:bluetooth-off"
    connected = [d for d in rows if d.connected]
    if not connected:
        return icon
    if show_battery:
        main = next((d for d in connected if d.battery is not None), None)
        if main is not None and main.battery is not None:
            return battery_glyph(main.battery)
    return "mdi:bluetooth-connect"


class BluetoothMixin:
    """The watch of the bus, the state and the actions. ``ctx`` is the module's context."""

    ctx: Any

    def __init__(self) -> None:
        self.model = Model()
        self.ui = Ui()
        self.owner = False
        self.prefix: Any = None
        self.om: Any = None
        self.subs: dict[str, list[Any]] = {}
        self.om_subs: list[Any] = []
        self.known: set[str] = set()  # the names that were connected: what an announcement says
        self.loaded = False

    # -- the lifecycle --

    def start(self) -> None:
        uses = list(self.ctx.uses.values())
        if uses:  # one BlueZ state serves every use; the switches follow the first use's params
            self.model.show_battery = bool(uses[0].params.get("Show_Battery", True))
            self.model.show_unnamed = bool(uses[0].params.get("Show_Unnamed", False))
        bus = self.ctx.dbus.system()
        self.prefix = bus.watch_prefix(
            BLUEZ,
            lambda name: self.ctx.call_soon(lambda: self.name_added(name)),
            lambda name: self.ctx.call_soon(lambda: self.name_removed(name)),
        )
        self.publish()

    def use_added(self, use: UseRecord) -> None:
        self.publish()

    def reload(self) -> None:
        self.publish()

    def stop(self) -> None:
        if self.prefix is not None:
            self.prefix.cancel()
            self.prefix = None
        self.unfollow_all()
        for path in list(self.ui.connecting):  # a pending connect is canceled
            self.disconnect_call(path)

    # -- following BlueZ --

    def name_added(self, name: str) -> None:
        if name != BLUEZ or self.owner:
            return
        self.owner = True
        bus = self.ctx.dbus.system()
        self.om = bus.proxy(BLUEZ, "/", OBJECT_MANAGER, optional=True)
        self.om_subs = [
            self.om.on_signal(
                "InterfacesAdded",
                lambda path, ifaces: self.ctx.call_soon(lambda: self.object_added(path, ifaces)),
                interface=OBJECT_MANAGER,
            ),
            self.om.on_signal(
                "InterfacesRemoved",
                lambda path, ifaces: self.ctx.call_soon(lambda: self.object_removed(path, ifaces)),
                interface=OBJECT_MANAGER,
            ),
        ]
        om = self.om

        async def read() -> None:
            try:
                objects = await om.call("GetManagedObjects", timeout=CALL_TIMEOUT)
            except Exception as exc:
                self.ctx.log.warning(f"BlueZ did not answer ({type(exc).__name__})")
                return
            self.ctx.call_soon(lambda: self.objects_read(objects))

        bus.run(read())

    def name_removed(self, name: str) -> None:
        if name != BLUEZ:
            return
        self.owner = False
        self.unfollow_all()
        self.model.clear()
        self.ui = Ui()
        self.loaded = False
        self.publish()
        self.close_popup()

    def objects_read(self, objects: Mapping[str, Any]) -> None:
        if not self.owner:
            return
        self.model.load(objects if isinstance(objects, Mapping) else {})
        for path in list(self.model.adapters) + list(self.model.devices):
            self.follow(path)
        self.remember()
        self.loaded = True
        self.publish()

    def object_added(self, path: str, interfaces: Mapping[str, Any]) -> None:
        self.model.add(path, interfaces)
        self.follow(path)
        self.publish()

    def object_removed(self, path: str, interfaces: list[str]) -> None:
        self.model.remove(path, list(interfaces))
        if path not in self.model.adapters and path not in self.model.devices:
            for sub in self.subs.pop(path, []):
                sub.cancel()
        self.ui.connecting.discard(path)
        self.ui.errors.pop(path, None)
        if self.ui.lit == path:
            self.ui.lit = ""
        self.publish()
        if self.model.adapter is None:
            self.close_popup()

    def follow(self, path: str) -> None:
        """Watch the property changes of one object (signals; no polling)."""
        if path in self.subs:
            return
        bus = self.ctx.dbus.system()
        interfaces = []
        if path in self.model.adapters:
            interfaces = [ADAPTER]
        elif path in self.model.devices:
            interfaces = [DEVICE] + ([BATTERY] if self.model.show_battery else [])
        subs = []
        for interface in interfaces:
            proxy = bus.proxy(BLUEZ, path, interface, optional=True)
            subs.append(
                proxy.on_property_changed(
                    lambda changed, p=path, i=interface: self.ctx.call_soon(
                        lambda: self.properties_changed(p, i, dict(changed))
                    ),
                    interface=interface,
                    initial=False,
                )
            )
        self.subs[path] = subs

    def unfollow_all(self) -> None:
        for subs in self.subs.values():
            for sub in subs:
                sub.cancel()
        self.subs.clear()
        for sub in self.om_subs:
            sub.cancel()
        self.om_subs = []

    def properties_changed(self, path: str, interface: str, changed: Mapping[str, Any]) -> None:
        self.model.changed(path, interface, changed)
        if interface == ADAPTER and "Powered" in changed:
            if self.ui.asked is not None and changed["Powered"] == self.ui.asked:
                self.ui.asked = None
        if interface == DEVICE and "Connected" in changed:
            self.ui.connecting.discard(path)
            if changed["Connected"]:
                self.ui.errors.pop(path, None)
        self.publish()
        self.announce_changes()

    # -- what is said --

    def remember(self) -> None:
        self.known = {d.shown_name for d in self.model.rows() if d.connected}

    def announce_changes(self) -> None:
        now = {d.shown_name for d in self.model.rows() if d.connected}
        for name in sorted(now - self.known):
            self.ctx.announce(f"{name} connected", politeness="polite")
        for name in sorted(self.known - now):
            self.ctx.announce(f"{name} disconnected", politeness="polite")
        self.known = now

    def fail(self, text: str) -> None:
        self.ctx.log.warning(text)  # no name, no address
        self.ctx.announce(text, politeness="assertive")

    # -- what is shown --

    def settings_shown(self, use: UseRecord) -> bool:
        app = str(use.params.get("Settings_App", "kcm_bluetooth")).strip()
        if not app:
            return False
        try:
            return self.ctx.apps.get(app) is not None
        except Exception:
            return False

    def popup_data(self, use: UseRecord | None = None) -> dict[str, Any]:
        m, ui = self.model, self.ui
        rows = [row_of(d, ui, m.show_battery) for d in m.rows()]
        powered = ui.asked if ui.asked is not None else m.powered
        if m.blocked:
            reason = "Bluetooth is blocked. Unblock it in the system settings."
        else:
            reason = ui.power_error
        use = use or next(iter(self.ctx.uses.values()), None)
        return {
            "powered": powered,
            "switch_enabled": not m.blocked and ui.asked is None,
            "reason": reason,
            "has_reason": bool(reason),
            "devices": rows,
            "has_devices": bool(rows),
            "empty": "No paired devices" if powered else "Bluetooth is off",
            "has_settings": use is not None and self.settings_shown(use),
            "footer": ui.footer,
            "has_footer": bool(ui.footer),
        }

    def publish(self) -> None:
        m = self.model
        rows = m.rows()
        icon = "mdi:bluetooth"
        for use in list(self.ctx.uses.values()):
            icon = str(use.params.get("Icon") or icon)
            break
        name, tooltip = summary(m, rows, m.show_battery)
        values: dict[str, Any] = {
            "present": self.owner and m.adapter is not None,
            "powered": m.powered,
            "blocked": m.blocked,
            "glyph": bar_glyph(m, rows, icon, m.show_battery),
            "name": name,
            "tooltip": tooltip,
            "connected_count": sum(1 for d in rows if d.connected),
        }
        for key, value in values.items():
            self.ctx.send(key, value)
        if self.ctx.is_popup_open(POPUP):
            self.ctx.update_popup(POPUP, self.popup_data())

    def close_popup(self) -> None:
        if self.ctx.is_popup_open(POPUP):
            use = next(iter(self.ctx.uses.values()), None)
            if use is not None:
                self.ctx.popup(POPUP, use=use)

    # -- the actions' work --

    def do_open(self, event: Any) -> None:
        use = caller_use(self.ctx, event)
        if use is None or self.model.adapter is None:
            return
        if self.ctx.is_popup_open(POPUP):
            toggle_off(self.ctx, event, use, POPUP)
            return
        self.ui.power_error = ""
        self.ui.footer = ""
        self.ui.lit = ""
        self.ctx.popup(POPUP, data=self.popup_data(use), use=use)

    def do_close(self, event: Any) -> None:
        self.close_popup()

    def do_key(
        self, event: Any, key: str, ctrl: bool = False, alt: bool = False, meta: bool = False
    ) -> None:
        """A key on the list of devices (one Tab stop): Up, Down, Home and End move the lit row,
        a typed letter jumps to the next name that starts with it, and Enter does what the row's
        button does (Connect, Disconnect or Cancel). A key with Ctrl, Alt or Meta is not ours."""
        if ctrl or alt or meta or not isinstance(key, str):
            return
        rows = self.model.rows()
        ui = self.ui
        if key in ("arrow_down", "arrow_up", "home", "end"):
            ui.lit = next_lit(rows, ui.lit, key)
        elif key == "enter":
            dev = next((d for d in rows if d.path == ui.lit), None)
            if dev is None:
                return
            if dev.path in ui.connecting:
                self.do_disconnect(event, dev.path)  # Cancel
            elif dev.connected:
                self.do_disconnect(event, dev.path)
            else:
                self.do_connect(event, dev.path)
            return
        elif len(key) == 1 and key.isprintable():
            now = time.monotonic()
            ui.search = (ui.search + key) if now - ui.typed_at < SEARCH_PAUSE else key
            ui.typed_at = now
            ui.lit = jump_to(rows, ui.lit, ui.search)
        else:
            return
        self.publish()

    def do_set_power(self, event: Any, on: bool) -> None:
        adapter = self.model.adapter
        if adapter is None or self.ui.asked is not None or self.model.blocked:
            return
        want = bool(on)
        self.ui.asked, self.ui.power_error = want, ""
        self.publish()
        bus = self.ctx.dbus.system()
        proxy = bus.proxy(BLUEZ, adapter, ADAPTER, optional=True)

        async def write() -> None:
            await proxy.set("Powered", want, "b", interface=ADAPTER, timeout=CALL_TIMEOUT)

        def done(f: Any) -> None:
            try:
                f.result()
            except Exception:
                self.ctx.call_soon(lambda: self.power_refused(want))
                return
            self.ctx.call_soon(lambda: self.power_answered(want))

        bus.run(write()).add_done_callback(done)

    def power_answered(self, want: bool) -> None:
        """BlueZ accepted the write: that is shown now, and its ``PropertiesChanged`` confirms it
        (a signal that came before the watch of the adapter was in place would be missed)."""
        self.ui.asked = None
        adapter = self.model.adapter
        if adapter is not None:
            self.model.adapters[adapter]["Powered"] = want
        self.publish()

    def power_refused(self, want: bool) -> None:
        self.ui.asked = None
        self.ui.power_error = "Could not turn on" if want else "Could not turn off"
        self.publish()
        self.fail(self.ui.power_error)

    def device_of(self, path: Any) -> Dev | None:
        """The device an action names: only one BlueZ listed (an id is never used as a path
        otherwise)."""
        return self.model.devices.get(path) if isinstance(path, str) else None

    def do_connect(self, event: Any, id: str) -> None:
        dev = self.device_of(id)
        if dev is None or id in self.ui.connecting:
            return
        self.ui.connecting.add(id)
        self.ui.errors.pop(id, None)
        self.ui.cancelled.discard(id)
        self.publish()
        bus = self.ctx.dbus.system()
        proxy = bus.proxy(BLUEZ, id, DEVICE, optional=True)

        async def connect() -> None:
            await proxy.call("Connect", interface=DEVICE, timeout=CALL_TIMEOUT)

        def done(f: Any) -> None:
            try:
                f.result()
            except Exception:
                self.ctx.call_soon(lambda: self.connect_failed(id, "Could not connect"))
                return
            self.ctx.call_soon(lambda: self.connect_ended(id))

        bus.run(connect()).add_done_callback(done)

    def connect_ended(self, id: str) -> None:
        self.ui.connecting.discard(id)
        self.publish()  # the device's Connected property is the result

    def connect_failed(self, id: str, text: str) -> None:
        self.ui.connecting.discard(id)
        if id in self.ui.cancelled:  # the user's Cancel ended it: not an error
            self.ui.cancelled.discard(id)
        elif id in self.model.devices:
            self.ui.errors[id] = text
            self.fail(text)
        self.publish()

    def do_disconnect(self, event: Any, id: str) -> None:
        dev = self.device_of(id)
        if dev is None:
            return
        if id in self.ui.connecting:
            self.ui.cancelled.add(id)  # Disconnect is BlueZ's way to cancel a pending Connect
        self.disconnect_call(id)

    def disconnect_call(self, id: str) -> None:
        bus = self.ctx.dbus.system()
        proxy = bus.proxy(BLUEZ, id, DEVICE, optional=True)

        async def disconnect() -> None:
            await proxy.call("Disconnect", interface=DEVICE, timeout=CALL_TIMEOUT)

        def done(f: Any) -> None:
            try:
                f.result()
            except Exception:
                if id not in self.ui.cancelled:
                    self.ctx.call_soon(lambda: self.connect_failed(id, "Could not disconnect"))

        bus.run(disconnect()).add_done_callback(done)

    def do_open_settings(self, event: Any) -> None:
        use = self.ctx.uses.get(event.use)
        if use is None or not self.settings_shown(use):
            return
        app = str(use.params.get("Settings_App", "kcm_bluetooth")).strip()
        self.close_popup()

        def launched(result: Any) -> None:
            if not getattr(result, "ok", True):
                self.ui.footer = "Could not start Bluetooth settings"
                self.publish()

        try:
            self.ctx.apps.launch(app, use=use.key, on_done=launched)
        except Exception:
            self.ui.footer = "Could not start Bluetooth settings"
            self.publish()
