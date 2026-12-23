"""The Wi-Fi List module (Wifi List Module): the Wi-Fi switch, the access points in range, and a
join of a network NetworkManager already has saved. A second client of NetworkManager next to the
desktop's own applet (plasma-nm), and nothing more.

Privacy is the design:

* no password, key or secret is read, asked for, stored or sent: the module never calls
  ``GetSecrets`` or ``AddAndActivateConnection`` and registers no agent, so a network that is not
  saved is listed but cannot be joined here;
* SSIDs (the surroundings) and connection names (the places) stay in memory: they reach no log line,
  no file and no network;
* nothing joins on its own: only a press on a saved row calls ``ActivateConnection``;
* idle there is no timer, no poll and no scan; a scan is asked for when the popup opens, at most
  once every ten seconds."""

from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from tess_shell.modules.calls import caller_use, toggle_off

if TYPE_CHECKING:
    from tess_shell.modules.context import UseRecord

NM = "org.freedesktop.NetworkManager"
NM_PATH = "/org/freedesktop/NetworkManager"
SETTINGS = NM + ".Settings"
SETTINGS_PATH = NM_PATH + "/Settings"
CONNECTION = SETTINGS + ".Connection"
DEVICE = NM + ".Device"
WIRELESS = DEVICE + ".Wireless"
ACCESS_POINT = NM + ".AccessPoint"
POPUP = "Wifi_List_Popup"
WIFI_TYPE = 2  # NM_DEVICE_TYPE_WIFI
SCAN_GAP = 10.0  # seconds between two scans we ask for
JOIN_TIMEOUT = 30.0
MAX_ACCESS_POINTS = 100  # read at most this many from the device
DEFAULT_NETWORKS = 20
DEFAULT_SETTINGS_APP = "kcm_networkmanagement"
NEEDS_PASSWORD = "Needs a password: use the network settings"
COULD_NOT_JOIN = "Could not join: use the network settings"
STILL_NOT = "Still not connected: use the network settings"
ACTIVE = NM + ".Connection.Active"
ACTIVE_DEACTIVATED = 4  # NM_ACTIVE_CONNECTION_STATE_DEACTIVATED
ACTIVE_ACTIVATED = 2
ACTIVE_NO_SECRETS = 9  # NM_ACTIVE_CONNECTION_STATE_REASON_NO_SECRETS
ACTIVE_LOGIN_FAILED = 10
NOT_SAVED = "Not saved: join it with the network settings"


def plain(value: Any) -> Any:
    """A D-Bus value as plain Python: a ``Variant`` unwrapped, inside lists and dicts too."""
    while hasattr(value, "signature") and hasattr(value, "value"):
        value = value.value
    if isinstance(value, dict):
        return {k: plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [plain(v) for v in value]
    return value


def ssid_text(raw: Any) -> str:
    """The name of a network from its ``ay``; empty for a hidden one (no bytes, or only NULs)."""
    try:
        data = bytes(raw)
    except TypeError, ValueError:
        return ""
    if not data.strip(b"\x00"):
        return ""
    return data.decode("utf-8", errors="replace")


def clamp_networks(value: Any) -> tuple[int, str]:
    """``Max_Networks`` held to 1 to 100: ``(number, warning)``."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return DEFAULT_NETWORKS, f"Max_Networks is not a number: {DEFAULT_NETWORKS} is used"
    number = int(value)
    if number < 1 or number > 100:
        held = min(max(number, 1), 100)
        return held, f"Max_Networks {value!r} is out of range 1 to 100: {held} is used"
    return number, ""


@dataclass(slots=True)
class AccessPoint:
    path: str
    ssid: str  # the name as text, for showing
    strength: int
    secured: bool
    raw: bytes = b""  # the name as the bytes the access point sent: what is matched and kept


@dataclass(slots=True)
class Row:
    id: str
    ssid: str
    strength: int
    secured: bool
    known: bool
    connected: bool
    connecting: bool
    ap: str  # the strongest access point of the name
    raw: bytes = b""


def strength_glyph(strength: int) -> str:
    if strength >= 80:
        return "mdi:wifi-strength-4"
    if strength >= 60:
        return "mdi:wifi-strength-3"
    if strength >= 40:
        return "mdi:wifi-strength-2"
    if strength >= 20:
        return "mdi:wifi-strength-1"
    return "mdi:wifi-strength-outline"


def strength_words(strength: int) -> str:
    return f"signal {max(0, min(100, strength))} percent"


def build_rows(
    aps: list[AccessPoint],
    known: set[bytes],
    active: bytes,
    connecting: bytes,
    ids: dict[bytes, str],
    max_networks: int,
    show_unknown: bool,
) -> list[Row]:
    """One row per name (the strongest access point), connected first, then saved, then by
    strength; the strongest ``max_networks`` are kept. A hidden name is not listed. Names are
    matched by their bytes, not by the text shown."""
    best: dict[bytes, AccessPoint] = {}
    for ap in aps:
        raw = ap.raw or ap.ssid.encode()
        if not ap.ssid:
            continue
        old = best.get(raw)
        if old is None or ap.strength > old.strength:
            best[raw] = ap
    rows = []
    for raw, ap in best.items():
        is_known = raw in known
        if not is_known and not show_unknown and raw != active:
            continue
        rows.append(
            Row(
                ids.setdefault(raw, f"n{len(ids) + 1}"),
                ap.ssid,
                ap.strength,
                ap.secured,
                is_known,
                raw == active,
                raw == connecting,
                ap.path,
                raw,
            )  # fmt: skip
        )
    rows.sort(key=lambda r: (not r.connected, not r.known, -r.strength, r.ssid.casefold()))
    return rows[:max_networks]


def row_state(row: Row, failed: str) -> str:
    if failed:
        return failed
    if row.connecting:
        return "Connecting"
    if row.connected:
        return "Connected"
    return "Saved" if row.known else NOT_SAVED


def row_label(row: Row, failed: str) -> str:
    """The accessible name: name, security, state and the signal in words (never color or a glyph
    alone)."""
    parts = [row.ssid, "secured" if row.secured else "open", row_state(row, failed)]
    parts.append(strength_words(row.strength))
    return ", ".join(parts)


class Gate:
    """At most one scan every ``SCAN_GAP`` seconds."""

    def __init__(self, clock: Any = time.monotonic) -> None:
        self.clock = clock
        self.last = -1e9

    def allow(self) -> bool:
        now = self.clock()
        if now - self.last < SCAN_GAP:
            return False
        self.last = now
        return True


@dataclass(slots=True)
class Net:
    """NetworkManager as the module knows it (memory only)."""

    present: bool = False  # NetworkManager is there and has a Wi-Fi device
    enabled: bool = False
    hardware: bool = True  # WirelessHardwareEnabled: false is a hardware switch
    device: str = ""
    aps: list[AccessPoint] = field(default_factory=list)
    known: dict[bytes, str] = field(default_factory=dict)  # name bytes -> saved connection path
    active_ap: str = ""
    active_connection: str = ""


class WifiMixin:
    """State and actions. ``ctx`` is the module's context."""

    ctx: Any

    def __init__(self) -> None:
        self.net = Net()
        self.owner = False
        self.max_networks = DEFAULT_NETWORKS
        self.show_unknown = True
        self.settings_app = DEFAULT_SETTINGS_APP
        self.ids: dict[bytes, str] = {}
        self.connecting = b""  # the name being joined (memory only)
        self.failed: dict[bytes, str] = {}  # name -> failure text
        self.gate = Gate()
        self.subs: list[Any] = []  # the module's own: NetworkManager's properties and devices
        self.dev_subs: list[Any] = []  # the Wi-Fi device's; dropped when it goes
        self.watched = ""  # the device path dev_subs are on
        self.act_subs: list[Any] = []  # the activation being joined
        self.nm: Any = None
        self.refresh_pending = False
        self.known_stale = True
        self.timeout: Any = None
        self.warned: set[str] = set()
        self.epoch = 0  # counts the changes NetworkManager reported (a read in flight may be older)

    # -- the lifecycle --

    def validate_use(self, use: UseRecord) -> None:
        pass

    def warn_once(self, text: str) -> None:
        if text not in self.warned:
            self.warned.add(text)
            self.ctx.log.warning(text)

    def configure(self) -> None:
        use = next(iter(self.ctx.uses.values()), None)
        params = use.params if use is not None else {}
        self.max_networks, warning = clamp_networks(params.get("Max_Networks", DEFAULT_NETWORKS))
        if warning:
            self.warn_once(warning)
        self.show_unknown = bool(params.get("Show_Unknown", True))
        self.settings_app = str(params.get("Settings_App", DEFAULT_SETTINGS_APP)).strip()

    def start(self) -> None:
        self.configure()
        bus = self.ctx.dbus.system()
        self.nm = bus.proxy(NM, NM_PATH, NM, optional=True)
        self.subs.append(
            self.nm.on_property_changed(
                lambda changed: self.ctx.call_soon(lambda: self.nm_changed(dict(changed))),
                interface=NM,
                initial=False,
            )
        )
        for member in ("DeviceAdded", "DeviceRemoved"):  # a dongle plugged in or taken out
            self.subs.append(
                self.nm.on_signal(
                    member,
                    lambda *body: self.ctx.call_soon(self.reread),
                    interface=NM,
                )
            )
        bus.run(self.read_all())
        self.publish()

    def reread(self) -> None:
        self.ctx.dbus.system().run(self.read_all())

    def reload(self) -> None:
        self.configure()
        self.publish()

    def use_added(self, use: UseRecord) -> None:
        self.publish()

    def stop(self) -> None:
        for sub in [*self.subs, *self.dev_subs, *self.act_subs]:
            sub.cancel()
        self.subs.clear()
        self.dev_subs.clear()
        self.act_subs.clear()
        self.cancel_timeout()

    def on_service_found(self, name: str) -> None:
        """NetworkManager (re)appeared: read its state again. Any thread."""
        if name == NM:
            self.ctx.call_soon(self.reread)

    def on_service_lost(self, name: str) -> None:
        if name == NM:
            self.ctx.call_soon(self.nm_gone)

    # -- reading NetworkManager (service thread, then the loop) --

    async def read_all(self) -> None:
        bus = self.ctx.dbus.system()
        epoch = self.epoch
        try:
            enabled = bool(await self.nm.get("WirelessEnabled", interface=NM))
            hardware = bool(await self.nm.get("WirelessHardwareEnabled", interface=NM))
            devices = await self.nm.call("GetDevices", interface=NM)
        except Exception as exc:
            self.ctx.log.debug(f"wifi: NetworkManager is not there ({type(exc).__name__})")
            self.ctx.call_soon(self.nm_gone)
            return
        device = ""
        for path in devices or []:
            try:
                kind = await bus.proxy(NM, path, DEVICE, optional=True).get(
                    "DeviceType", interface=DEVICE
                )
            except Exception:
                continue
            if kind == WIFI_TYPE:
                device = str(path)
                break
        self.ctx.call_soon(lambda: self.nm_read(enabled, hardware, device, epoch))
        if device:
            await self.read_access_points(device)

    def nm_gone(self) -> None:
        self.unwatch_device()
        self.owner = False
        self.net = Net()
        self.publish()

    def nm_read(self, enabled: bool, hardware: bool, device: str, epoch: int) -> None:
        net = self.net
        net.present = bool(device)
        if epoch == self.epoch:  # a change that came while this was read is newer than it
            net.enabled, net.hardware = enabled, hardware
        net.device = device
        self.owner = True
        if device != self.watched:
            self.unwatch_device()
            if device:
                self.watch_device(device)
        self.publish()

    def unwatch_device(self) -> None:
        for sub in self.dev_subs:
            sub.cancel()
        self.dev_subs.clear()
        self.watched = ""

    def watch_device(self, device: str) -> None:
        bus = self.ctx.dbus.system()
        self.watched = device
        wireless = bus.proxy(NM, device, WIRELESS, optional=True)
        for member in ("AccessPointAdded", "AccessPointRemoved"):
            self.dev_subs.append(
                wireless.on_signal(
                    member,
                    lambda *body: self.ctx.call_soon(self.list_changed),
                    interface=WIRELESS,
                )
            )
        for proxy, interface in ((wireless, WIRELESS), (bus.proxy(NM, device, DEVICE), DEVICE)):
            self.dev_subs.append(
                proxy.on_property_changed(
                    lambda changed: self.ctx.call_soon(lambda: self.device_changed(dict(changed))),
                    interface=interface,
                    initial=False,
                )
            )
        settings = bus.proxy(NM, SETTINGS_PATH, SETTINGS, optional=True)
        for member in ("NewConnection", "ConnectionRemoved"):
            self.dev_subs.append(
                settings.on_signal(
                    member, lambda *body: self.mark_known_stale(), interface=SETTINGS
                )
            )

    def mark_known_stale(self) -> None:
        self.known_stale = True  # read again at the next open (a signal thread: a flag only)

    def popup_open(self) -> bool:
        return bool(self.ctx.is_popup_open(POPUP))

    def list_changed(self) -> None:
        """Access points came or went: read them only while the popup shows them (the list is read
        once when it opens), so an idle shell does no work for a busy neighborhood."""
        if self.popup_open():
            self.schedule_refresh()

    def schedule_refresh(self) -> None:
        """Coalesce a burst of signals into one read."""
        if self.refresh_pending or not self.net.device:
            return
        self.refresh_pending = True
        self.ctx.dbus.system().run(self.refresh())

    async def refresh(self) -> None:
        self.refresh_pending = False
        await self.read_access_points(self.net.device)

    async def read_access_points(self, device: str) -> None:
        bus = self.ctx.dbus.system()
        wireless = bus.proxy(NM, device, WIRELESS, optional=True)
        try:
            paths = list(await wireless.get("AccessPoints", interface=WIRELESS) or [])
            active = str(await wireless.get("ActiveAccessPoint", interface=WIRELESS) or "/")
            base = bus.proxy(NM, device, DEVICE, optional=True)
            connection = str(await base.get("ActiveConnection", interface=DEVICE) or "/")
        except Exception as exc:
            self.ctx.log.debug(f"wifi: the access points could not be read ({type(exc).__name__})")
            return
        # the active one first, then the rest: a long list is cut, never the connected network
        paths.sort(key=lambda path: str(path) != active)
        aps: list[AccessPoint] = []
        for path in paths[:MAX_ACCESS_POINTS]:
            proxy = bus.proxy(NM, str(path), ACCESS_POINT, optional=True)
            try:
                raw = bytes(await proxy.get("Ssid", interface=ACCESS_POINT))
                strength = int(await proxy.get("Strength", interface=ACCESS_POINT))
                flags = int(await proxy.get("Flags", interface=ACCESS_POINT))
                wpa = int(await proxy.get("WpaFlags", interface=ACCESS_POINT))
                rsn = int(await proxy.get("RsnFlags", interface=ACCESS_POINT))
            except Exception:
                continue  # the access point left while it was read
            aps.append(
                AccessPoint(str(path), ssid_text(raw), strength, bool(flags & 1 or wpa or rsn), raw)
            )
        self.ctx.call_soon(lambda: self.aps_read(aps, active, connection))

    def aps_read(self, aps: list[AccessPoint], active: str, connection: str) -> None:
        net = self.net
        net.aps = aps
        net.active_ap = "" if active == "/" else active
        net.active_connection = "" if connection == "/" else connection
        if self.connecting and self.active_raw() == self.connecting:
            self.joined()
        self.publish()

    async def read_known(self) -> None:
        """The saved Wi-Fi connections (infrastructure mode only), by the bytes of their name,
        from ``GetSettings``, which holds no secrets: ``GetSecrets`` is never called. Only the name
        and the type are kept."""
        bus = self.ctx.dbus.system()
        known: dict[bytes, str] = {}
        try:
            paths = await bus.proxy(NM, SETTINGS_PATH, SETTINGS, optional=True).call(
                "ListConnections", interface=SETTINGS
            )
            for path in list(paths or [])[:500]:
                try:
                    settings = plain(
                        await bus.proxy(NM, str(path), CONNECTION, optional=True).call(
                            "GetSettings", interface=CONNECTION
                        )
                    )
                    wireless = settings.get("802-11-wireless") or {}
                    raw = bytes(wireless.get("ssid") or b"")
                    mode = wireless.get("mode") or "infrastructure"
                except Exception:
                    continue
                kind = (settings.get("connection") or {}).get("type")
                if raw.strip(b"\x00") and kind == "802-11-wireless" and mode == "infrastructure":
                    known.setdefault(raw, str(path))
        except Exception as exc:
            self.ctx.log.debug(
                f"wifi: the saved connections could not be read ({type(exc).__name__})"
            )
            return
        self.ctx.call_soon(lambda: self.known_read(known))

    def known_read(self, known: dict[bytes, str]) -> None:
        self.net.known = known
        self.known_stale = False
        self.publish()

    def active_raw(self) -> bytes:
        net = self.net
        return next((ap.raw for ap in net.aps if ap.path == net.active_ap), b"")

    # -- what NetworkManager reports (loop thread) --

    def nm_changed(self, changed: dict[str, Any]) -> None:
        net = self.net
        self.epoch += 1
        if "WirelessEnabled" in changed:
            net.enabled = bool(changed["WirelessEnabled"])
        if "WirelessHardwareEnabled" in changed:
            net.hardware = bool(changed["WirelessHardwareEnabled"])
        if not net.enabled:
            net.aps, net.active_ap = [], ""
        self.publish()

    def device_changed(self, changed: dict[str, Any]) -> None:
        if "ActiveAccessPoint" in changed or "ActiveConnection" in changed:
            self.schedule_refresh()  # which network is connected shows in the button
        elif {"AccessPoints", "LastScan"} & set(changed):
            self.list_changed()

    # -- the join --

    def cancel_timeout(self) -> None:
        if self.timeout is not None:
            self.timeout.cancel()
            self.timeout = None

    def end_join(self) -> None:
        self.cancel_timeout()
        for sub in self.act_subs:
            sub.cancel()
        self.act_subs.clear()
        self.connecting = b""

    def joined(self) -> None:
        self.end_join()
        self.failed.clear()
        self.ctx.announce("Wi-Fi connected", politeness="polite")

    def join_failed(self, text: str) -> None:
        name = self.connecting
        if not name:
            return  # the join already ended (a late timeout or signal)
        self.end_join()
        if name:
            self.failed[name] = text
        self.ctx.announce(text, politeness="assertive")
        self.publish()

    def watch_activation(self, path: str) -> None:
        """Follow the activation this join started (and no other): it ends active, or deactivated
        with a reason, on its own object. A failure of the device that is not this activation is
        not this join's."""
        proxy = self.ctx.dbus.system().proxy(NM, path, ACTIVE, optional=True)
        self.act_subs.append(
            proxy.on_signal(
                "StateChanged",
                lambda state, reason: self.ctx.call_soon(
                    lambda: self.activation_state(path, state, reason)
                ),
                interface=ACTIVE,
            )
        )

    def activation_state(self, path: str, state: Any, reason: Any) -> None:
        if not self.connecting:
            return
        if state == ACTIVE_ACTIVATED:
            self.joined()
        elif state == ACTIVE_DEACTIVATED:
            secret = reason in (ACTIVE_NO_SECRETS, ACTIVE_LOGIN_FAILED)
            self.join_failed(NEEDS_PASSWORD if secret else COULD_NOT_JOIN)

    # -- what is shown --

    def rows(self) -> list[Row]:
        net = self.net
        if not net.enabled:
            return []
        return build_rows(
            net.aps, set(net.known), self.active_raw(), self.connecting, self.ids,
            self.max_networks, self.show_unknown,
        )  # fmt: skip

    def glyph(self, icon: str, rows: list[Row]) -> str:
        net = self.net
        if not net.enabled:
            return "mdi:wifi-off"
        if icon:
            return icon
        connected = next((r for r in rows if r.connected), None)
        return strength_glyph(connected.strength) if connected else "mdi:wifi-strength-outline"

    def summary(self, rows: list[Row]) -> tuple[str, str]:
        """``(accessible name, tooltip)``: the connected name is shown only to the user."""
        if not self.net.enabled:
            return "Wi-Fi, off", "Wi-Fi: off"
        connected = next((r for r in rows if r.connected), None)
        if connected is None:
            return "Wi-Fi, on, not connected", "Wi-Fi: not connected"
        return (
            f"Wi-Fi, connected, {connected.ssid}, {strength_words(connected.strength)}",
            f"Wi-Fi: {connected.ssid}",
        )

    def popup_data(self) -> dict[str, Any]:
        net = self.net
        rows = self.rows()
        out = []
        for r in rows:
            failed = self.failed.get(r.raw, "")
            out.append(
                {
                    "id": r.id, "name": r.ssid, "glyph": strength_glyph(r.strength),
                    "secured": r.secured, "state": row_state(r, failed),
                    "label": row_label(r, failed), "has_error": bool(failed),
                    "action": (
                        "Disconnect" if r.connected else "Connecting" if r.connecting
                        else "Join" if r.known else "Settings" if self.settings_app else ""
                    ),
                    "can_act": r.connected or r.known and not r.connecting,
                }
            )  # fmt: skip
        if not net.enabled:
            empty = "Wi-Fi is off"
        elif not rows:
            empty = "No networks in range"
        else:
            empty = ""
        return {
            "enabled": net.enabled,
            "switch_enabled": net.hardware,
            "reason": "" if net.hardware else "Turned off by a switch",
            "has_reason": not net.hardware,
            "networks": out,
            "has_networks": bool(out),
            "empty": empty,
            "has_settings": bool(self.settings_app),
        }

    def publish(self) -> None:
        net = self.net
        rows = self.rows()
        icon = ""
        for use in list(self.ctx.uses.values()):
            icon = str(use.params.get("Icon") or "")
            break
        name, tooltip = self.summary(rows)
        values: dict[str, Any] = {
            "present": self.owner and net.present,
            "enabled": net.enabled,
            "blocked": not net.hardware,
            "glyph": self.glyph(icon, rows),
            "name": name,
            "tooltip": tooltip,
            "error": next(iter(self.failed.values()), ""),
            "count": len(rows),
        }
        for key, value in values.items():
            self.ctx.send(key, value)
        if self.popup_open():
            self.ctx.update_popup(POPUP, self.popup_data())

    # -- the actions' work --

    def do_open(self, event: Any) -> None:
        use = caller_use(self.ctx, event)
        if use is None or not self.net.present:
            return
        if self.popup_open():
            toggle_off(self.ctx, event, use, POPUP)
            return
        self.failed.clear()
        self.ctx.popup(POPUP, data=self.popup_data(), use=use)
        self.schedule_refresh()  # the list as it is now, once; then it follows the signals
        self.scan()
        if self.known_stale:
            self.ctx.dbus.system().run(self.read_known())

    def do_close(self, event: Any) -> None:
        if self.popup_open():
            use = next(iter(self.ctx.uses.values()), None)
            if use is not None:
                self.ctx.popup(POPUP, use=use)

    def scan(self) -> None:
        """Ask the device for a scan: at most one every ten seconds, none with Wi-Fi off."""
        net = self.net
        if not net.enabled or not net.device or not self.gate.allow():
            return
        wireless = self.ctx.dbus.system().proxy(NM, net.device, WIRELESS, optional=True)

        async def go() -> None:
            try:
                await wireless.call("RequestScan", [{}], "a{sv}", interface=WIRELESS)
            except Exception:
                pass  # refused (too soon): the list stays

        self.ctx.dbus.system().run(go())

    def do_rescan(self, event: Any) -> None:
        self.scan()

    def do_set_enabled(self, event: Any, on: Any) -> None:
        if not self.net.hardware:
            return
        value = bool(on)

        async def go() -> None:
            try:
                await self.nm.set("WirelessEnabled", value, "b", interface=NM)
            except Exception:
                self.ctx.call_soon(self.switch_failed)

        self.ctx.dbus.system().run(go())

    def switch_failed(self) -> None:
        self.failed.clear()
        self.ctx.announce("Could not switch Wi-Fi", politeness="assertive")
        self.publish()

    def do_join(self, event: Any, id: Any) -> None:
        """Join a SAVED network the list shows. Anything else (an unknown id, an unsaved name, a
        name already being joined) does nothing."""
        net = self.net
        row = next((r for r in self.rows() if r.id == id), None)
        if row is None or not row.known or row.connected or self.connecting:
            return
        connection = net.known.get(row.raw)
        if not connection or not net.device:
            return
        self.connecting = row.raw
        self.failed.pop(row.raw, None)
        self.publish()
        ap, device = row.ap, net.device
        bus = self.ctx.dbus.system()

        async def go() -> None:
            try:
                active = await self.nm.call(
                    "ActivateConnection", [connection, device, ap], "ooo", interface=NM
                )
            except Exception:
                self.ctx.call_soon(lambda: self.join_failed(COULD_NOT_JOIN))
                return
            if isinstance(active, str) and active.startswith(NM_PATH + "/"):
                self.ctx.call_soon(lambda: self.watch_activation(active))
            try:
                await asyncio.sleep(JOIN_TIMEOUT)
            except asyncio.CancelledError:
                return
            self.ctx.call_soon(lambda: self.join_failed(STILL_NOT))

        self.cancel_timeout()
        self.timeout = bus.run(go())

    def do_disconnect(self, event: Any) -> None:
        active = self.net.active_connection
        if not active:
            return

        async def go() -> None:
            try:
                await self.nm.call("DeactivateConnection", [active], "o", interface=NM)
            except Exception:
                self.ctx.call_soon(
                    lambda: self.ctx.announce("Could not disconnect", politeness="assertive")
                )

        self.ctx.dbus.system().run(go())

    def do_open_settings(self, event: Any) -> None:
        use = self.ctx.uses.get(event.use)
        if use is None or not self.settings_app:
            return
        self.do_close(event)
        try:
            self.ctx.apps.launch(self.settings_app, use=use.key, on_done=lambda result: None)
        except Exception:
            self.ctx.announce("Could not start the network settings", politeness="assertive")
