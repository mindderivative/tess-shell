"""The Wi-Fi List module (Wifi List Module): the rows and their order, the join of saved networks
only, that no secret call is ever made, the scan gate, and the module against a fake NetworkManager
on a private bus (the real one is never touched; nothing here joins a real network)."""

from __future__ import annotations

import time
from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from dbus_fast import Variant

from tess_shell.module import Event
from tess_shell.modules import wifi as W
from tess_shell.services.bus import ServiceThread
from tess_shell.services.layer import Layer
from tests.fake_dbus import HAVE_DAEMON, FakeBus, FakeObject, FakeService, fake_bus
from tests.test_dbus_layer import Pump
from tests.test_module_host import Rig as HostRig

DEVICE = "/org/freedesktop/NetworkManager/Devices/4"
ETH = "/org/freedesktop/NetworkManager/Devices/1"
AP_HOME = "/org/freedesktop/NetworkManager/AccessPoint/1"
AP_CAFE = "/org/freedesktop/NetworkManager/AccessPoint/2"
AP_GUEST = "/org/freedesktop/NetworkManager/AccessPoint/3"
AP_HIDDEN = "/org/freedesktop/NetworkManager/AccessPoint/4"
CONN_HOME = "/org/freedesktop/NetworkManager/Settings/1"
CONN_CAFE = "/org/freedesktop/NetworkManager/Settings/2"
CONN_VPN = "/org/freedesktop/NetworkManager/Settings/3"


def ap(path: str, ssid: str, strength: int, secured: bool = True) -> W.AccessPoint:
    return W.AccessPoint(path, ssid, strength, secured)


# -- the pure parts -------------------------------------------------------------------------------


def test_rows_are_connected_first_then_saved_then_by_signal_one_row_per_name() -> None:
    aps = [
        ap("a", "Guest", 90), ap("b", "Cafe", 50), ap("c", "Home", 30), ap("d", "Cafe", 70),
        ap("e", "", 99), ap("f", "Other", 10),
    ]  # fmt: skip
    rows = W.build_rows(aps, {b"Cafe", b"Home"}, b"Home", b"", {}, 20, True)
    assert [(r.ssid, r.strength) for r in rows] == [
        ("Home", 30),
        ("Cafe", 70),
        ("Guest", 90),
        ("Other", 10),
    ]  # the hidden name is not listed; Cafe is one row with its strongest signal
    assert [r.connected for r in rows] == [True, False, False, False]
    assert [r.known for r in rows] == [True, True, False, False]


def test_max_networks_and_show_unknown_bound_the_list() -> None:
    aps = [ap(str(i), f"n{i}", i) for i in range(1, 8)]
    assert len(W.build_rows(aps, set(), b"", b"", {}, 3, True)) == 3
    assert W.build_rows(aps, {b"n2"}, b"", b"", {}, 20, False)[0].ssid == "n2"
    assert len(W.build_rows(aps, {b"n2"}, b"", b"", {}, 20, False)) == 1
    assert W.clamp_networks(500) == (100, "Max_Networks 500 is out of range 1 to 100: 100 is used")
    assert W.clamp_networks(0)[0] == 1 and W.clamp_networks(20) == (20, "")


def test_a_row_says_its_state_security_and_signal_in_words() -> None:
    row = W.Row("n1", "Home", 72, True, True, True, False, "a")
    assert W.row_label(row, "") == "Home, secured, Connected, signal 72 percent"
    other = W.Row("n2", "Guest", 10, False, False, False, False, "b")
    assert W.row_state(other, "") == W.NOT_SAVED and "open" in W.row_label(other, "")
    assert W.row_state(other, W.NEEDS_PASSWORD) == W.NEEDS_PASSWORD
    assert W.strength_glyph(85) == "mdi:wifi-strength-4" and W.strength_glyph(5).endswith("outline")


def test_the_scan_gate_allows_one_scan_in_ten_seconds() -> None:
    now = [100.0]
    gate = W.Gate(lambda: now[0])
    assert gate.allow() and not gate.allow()
    now[0] += 9.9
    assert not gate.allow()
    now[0] += 0.2
    assert gate.allow()


def test_the_glyph_names_exist_in_the_icon_set() -> None:
    import json

    from tess_shell import shipped

    path = Path(shipped.__path__[0]) / "Icons" / "mdi.json"
    icons = set(json.loads(path.read_text(encoding="utf-8"))["icons"])
    wanted = {W.strength_glyph(s) for s in (0, 20, 40, 60, 80)}
    wanted |= {"mdi:wifi-off", "mdi:lock", "mdi:alert-circle"}
    assert {w.removeprefix("mdi:") for w in wanted} <= icons


# -- against a fake NetworkManager ----------------------------------------------------------------


class FakeNM:
    """``org.freedesktop.NetworkManager`` on a private bus: a Wi-Fi device with four access points
    (Home connected and saved, Cafe saved, Guest unknown, one hidden) and three saved connections.
    ``calls`` records every method; the secret ones must never appear."""

    def __init__(self, bus: FakeBus) -> None:
        self.service: FakeService = bus.service(W.NM)
        self.calls: list[str] = []
        self.activations: list[tuple[str, str, str]] = []
        self.join_error = False
        self.devices = [ETH, DEVICE]
        s = self.service
        self.root: FakeObject = s.add(
            W.NM_PATH, W.NM,
            properties={"WirelessEnabled": ("b", True), "WirelessHardwareEnabled": ("b", True)},
            methods={
                "GetDevices": ([], "ao", lambda: list(self.devices)),
                "ActivateConnection": (["o", "o", "o"], "o", self.activate),
                "DeactivateConnection": (["o"], "", lambda active: self.record("Deactivate")),
                "AddAndActivateConnection": (["a{sa{sv}}", "o", "o"], "oo", self.forbidden),
            },
            signals={"DeviceAdded": "o", "DeviceRemoved": "o"},
            writable=["WirelessEnabled"],
        )  # fmt: skip
        s.add(ETH, W.DEVICE, properties={"DeviceType": ("u", 1)})
        self.device: FakeObject = s.add(
            DEVICE, W.DEVICE,
            properties={"DeviceType": ("u", 2), "ActiveConnection": ("o", "/active/1"),
                        "State": ("u", 100)},
            signals={"StateChanged": "uuu"},
        )  # fmt: skip
        self.active: FakeObject = s.add(
            "/org/freedesktop/NetworkManager/ActiveConnection/2", W.ACTIVE,
            properties={"State": ("u", 1)}, signals={"StateChanged": "uu"},
        )  # fmt: skip
        s.add(
            W.NM_PATH + "/AgentManager",
            W.NM + ".AgentManager",
            methods={
                "Register": (["s"], "", self.forbidden),
                "RegisterWithCapabilities": (["s", "u"], "", self.forbidden),
            },
        )
        self.wireless: FakeObject = s.add(
            DEVICE, W.WIRELESS,
            properties={
                "AccessPoints": ("ao", [AP_HOME, AP_CAFE, AP_GUEST, AP_HIDDEN]),
                "ActiveAccessPoint": ("o", AP_HOME),
                "LastScan": ("x", 0),
            },
            methods={"RequestScan": (["a{sv}"], "", lambda options: self.record("RequestScan"))},
            signals={"AccessPointAdded": "o"},
        )  # fmt: skip
        for path, ssid, strength, flags in (
            (AP_HOME, b"HomeNet", 72, 1), (AP_CAFE, b"CafeNet", 55, 1),
            (AP_GUEST, b"GuestNet", 90, 0), (AP_HIDDEN, b"", 99, 0),
        ):  # fmt: skip
            s.add(
                path, W.ACCESS_POINT,
                properties={
                    "Ssid": ("ay", ssid), "Strength": ("y", strength), "Flags": ("u", flags),
                    "WpaFlags": ("u", 0), "RsnFlags": ("u", 0),
                },
            )  # fmt: skip
        s.add(
            W.SETTINGS_PATH,
            W.SETTINGS,
            methods={"ListConnections": ([], "ao", lambda: [CONN_HOME, CONN_CAFE, CONN_VPN])},
        )
        for path, ssid in ((CONN_HOME, b"HomeNet"), (CONN_CAFE, b"CafeNet"), (CONN_VPN, None)):
            s.add(
                path, W.CONNECTION,
                methods={
                    "GetSettings": ([], "a{sa{sv}}", lambda ssid=ssid: self.settings(ssid)),
                    "GetSecrets": (["s"], "a{sa{sv}}", self.forbidden),
                },
            )  # fmt: skip

    def record(self, name: str) -> None:
        self.calls.append(name)

    def forbidden(self, *args: Any) -> Any:
        self.calls.append("FORBIDDEN")
        return {}

    def settings(self, ssid: bytes | None) -> dict[str, dict[str, Variant]]:
        self.calls.append("GetSettings")
        if ssid is None:
            return {"connection": {"type": Variant("s", "vpn")}}
        return {
            "connection": {"type": Variant("s", "802-11-wireless")},
            "802-11-wireless": {
                "ssid": Variant("ay", ssid),
                "mode": Variant("s", "infrastructure"),
            },
        }

    def activate(self, connection: str, device: str, access_point: str) -> str:
        self.calls.append("ActivateConnection")
        self.activations.append((connection, device, access_point))
        if self.join_error:
            from dbus_fast import DBusError

            raise DBusError("org.freedesktop.NetworkManager.Failed", "no")
        return self.active.path


class World:
    def __init__(self, bus: FakeBus, tmp: Path) -> None:
        self.nm = FakeNM(bus)
        self.service = ServiceThread(bus.address, bus.address)
        self.service.start()
        self.pump = Pump()
        self.layer = Layer(self.service, self.pump.call_soon)
        self.rig = HostRig(tmp)
        self.rig.host.dbus = self.layer
        self.rig.host.call_soon = self.pump.call_soon
        self.popup_open = False
        self.popup_data: dict[str, Any] = {}
        self.said: list[tuple[str, str]] = []
        self.rig.host.popups = SimpleNamespace(  # type: ignore[assignment]
            call=self.popup_call,
            close_named=lambda name=None: None,
            update_data=self.popup_update,
            is_open=lambda name: self.popup_open,
        )
        self.rig.host.surfaces = SimpleNamespace(  # type: ignore[assignment]
            announce=lambda keys, text, politeness: self.said.append((text, politeness)) or True,
            request_token=lambda key, got: got("token-1"),
        )
        self.launched: list[tuple[str, Any]] = []
        self.launch_fails = False

        def launch(app: str, token: Any = None, on_done: Any = None, action: str = "") -> None:
            if self.launch_fails:
                raise RuntimeError("no launcher")
            self.launched.append((app, token))

        self.rig.host.apps = SimpleNamespace(launch=launch, start=lambda: None)  # type: ignore[assignment]
        code = (Path(W.__file__).parents[1] / "shipped/Wifi_List/Wifi_List_Module.py").read_text()
        self.loaded, findings = self.rig.load("Wifi_List", code)
        assert self.loaded is not None and findings == [], findings
        self.rig.host.start(self.loaded)
        self.instance: Any = self.loaded.instance

    def popup_call(self, module: str, use: Any, name: str, data: Any, anchor: Any = None) -> None:
        self.popup_open = not self.popup_open
        self.popup_data = dict(data or {})

    def popup_update(self, name: str, data: Any) -> bool:
        self.popup_data = dict(data)
        return True

    def values(self) -> dict[str, Any]:
        self.pump.drain()
        self.rig.store.flush()
        return dict(self.rig.store.values.get("Wifi_List@u1", {}))

    def wait(self, predicate: Any, timeout: float = 5.0) -> bool:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if predicate(self.values()):
                return True
            time.sleep(0.02)
        return False

    def act(self, name: str, *args: Any) -> None:
        getattr(self.instance, name)(Event("click", "Wifi_List@u1"), *args)
        self.pump.drain()


@pytest.fixture
def world(tmp_path: Path) -> Iterator[World]:
    if not HAVE_DAEMON:
        pytest.skip("dbus-daemon is not installed")
    with fake_bus() as bus:
        w = World(bus, tmp_path)
        try:
            yield w
        finally:
            w.rig.host.stop_all()
            w.service.stop()


def change(world: World, prop: str, value: bool, key: str) -> bool:
    """Set a property of the fake NetworkManager and wait for the module's value ``key`` to follow;
    set again if the first signal came before the module's match rule was on the bus."""
    for _ in range(5):  # a loaded runner answers late: wait longer before setting again
        world.nm.root.set(prop, value)
        if world.wait(lambda v: v.get(key) is (value if key != "blocked" else not value), 2.0):
            return True
    return False


def refresh(world: World) -> list[dict[str, Any]]:
    """Open the popup (the first open reads the saved connections) and return the rows."""
    world.act("open")
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline and not world.instance.net.known:
        world.pump.drain()
        time.sleep(0.02)
    world.act("close")
    world.act("open")
    return list(world.popup_data["networks"])


def test_with_no_owner_the_module_is_absent_and_calls_nothing_then_it_appears(world: World) -> None:
    time.sleep(0.3)
    assert world.values().get("present") is False and world.nm.calls == []
    world.nm.service.up()
    # present comes first; the glyph and the tooltip follow the access points that are read after it
    assert world.wait(
        lambda v: v.get("present") is True and v.get("glyph") == "mdi:wifi-strength-3", 10.0
    )
    v = world.values()
    assert v["enabled"] is True and v["blocked"] is False and v["glyph"] == "mdi:wifi-strength-3"
    assert v["tooltip"] == "Wi-Fi: HomeNet"


def test_the_popup_lists_connected_then_saved_then_unknown_and_scans_once(world: World) -> None:
    world.nm.service.up()
    assert world.wait(lambda v: v.get("present") is True and v.get("count") == 3)
    rows = refresh(world)
    assert [(r["name"], r["state"], r["action"]) for r in rows] == [
        ("HomeNet", "Connected", "Disconnect"),
        ("CafeNet", "Saved", "Join"),
        ("GuestNet", W.NOT_SAVED, "Settings"),
    ]  # the hidden access point is not listed
    world.act("close")
    world.act("open")  # rapid opens: one scan in ten seconds
    time.sleep(0.2)
    assert world.nm.calls.count("RequestScan") == 1


def test_only_a_press_on_a_saved_row_activates_exactly_that_connection(world: World) -> None:
    world.nm.service.up()
    assert world.wait(lambda v: v.get("present") is True)
    rows = {r["name"]: r["id"] for r in refresh(world)}
    world.act("join", rows["GuestNet"])  # not saved: nothing
    world.act("join", "../../etc")  # not a row: nothing
    world.act("join", rows["HomeNet"])  # already connected: nothing
    time.sleep(0.2)
    assert world.nm.activations == []
    world.act("join", rows["CafeNet"])
    deadline = time.monotonic() + 3
    while time.monotonic() < deadline and not world.nm.activations:
        time.sleep(0.02)
    assert world.nm.activations == [(CONN_CAFE, DEVICE, AP_CAFE)]
    assert world.nm.calls.count("ActivateConnection") == 1
    row = next(r for r in world.popup_data["networks"] if r["name"] == "CafeNet")
    assert row["state"] == "Connecting"


def join_cafe(world: World) -> None:
    world.nm.service.up()
    assert world.wait(lambda v: v.get("present") is True)
    rows = {r["name"]: r["id"] for r in refresh(world)}
    world.act("join", rows["CafeNet"])
    deadline = time.monotonic() + 3
    while time.monotonic() < deadline and not (world.nm.activations and world.instance.act_subs):
        world.pump.drain()
        time.sleep(0.02)
    time.sleep(0.2)  # the match rule of the activation's signal is on the bus


def said(world: World, text: str, politeness: str, seconds: float = 3.0) -> bool:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline and (text, politeness) not in world.said:
        world.pump.drain()
        time.sleep(0.02)
    return (text, politeness) in world.said


def test_a_join_that_ends_in_no_secrets_says_so_assertively(world: World) -> None:
    join_cafe(world)
    world.nm.active.emit("StateChanged", 4, W.ACTIVE_NO_SECRETS)
    assert said(world, W.NEEDS_PASSWORD, "assertive")
    row = next(r for r in world.popup_data["networks"] if r["name"] == "CafeNet")
    assert row["state"] == W.NEEDS_PASSWORD and row["has_error"]


def test_a_device_failure_that_is_not_this_activation_does_not_fail_the_join(
    world: World,
) -> None:
    join_cafe(world)
    world.nm.device.emit("StateChanged", 120, 50, 7)  # the device failed for another reason
    time.sleep(0.3)
    world.pump.drain()
    assert world.instance.connecting != b"" and (W.NEEDS_PASSWORD, "assertive") not in world.said
    for _ in range(12):  # this activation is up (again while the match rule is on its way)
        world.nm.active.emit("StateChanged", 2, 0)
        if said(world, "Wi-Fi connected", "polite", 1.0):
            break
    assert said(world, "Wi-Fi connected", "polite")
    assert world.instance.connecting == b""


def test_a_join_that_never_ends_says_still_not_connected(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(W, "JOIN_TIMEOUT", 0.3)
    join_cafe(world)
    assert said(world, W.STILL_NOT, "assertive")
    assert world.instance.connecting == b"" and not world.instance.act_subs


def test_a_wifi_device_that_is_unplugged_and_plugged_again_is_followed(world: World) -> None:
    world.nm.service.up()
    assert world.wait(lambda v: v.get("present") is True)
    time.sleep(0.3)
    world.nm.devices = [ETH]
    world.nm.root.emit("DeviceRemoved", DEVICE)
    assert world.wait(lambda v: v.get("present") is False)
    assert world.instance.dev_subs == []  # the old device's watches are gone
    world.nm.devices = [ETH, DEVICE]
    world.nm.root.emit("DeviceAdded", DEVICE)
    assert world.wait(lambda v: v.get("present") is True)
    assert world.instance.dev_subs


def test_access_point_signals_are_read_only_while_the_popup_is_open(world: World) -> None:
    world.nm.service.up()
    assert world.wait(lambda v: v.get("present") is True)
    time.sleep(0.3)
    reads: list[int] = []
    world.instance.schedule_refresh = lambda: reads.append(1)  # type: ignore[method-assign]
    world.nm.wireless.emit("AccessPointAdded", AP_GUEST)
    time.sleep(0.3)
    world.pump.drain()
    assert reads == []  # closed: nothing is read for a busy neighborhood
    world.act("open")
    assert len(reads) >= 1  # opened: a read (a late signal of the closed time may add one)
    world.nm.wireless.emit("AccessPointAdded", AP_GUEST)
    deadline = time.monotonic() + 2
    while time.monotonic() < deadline and len(reads) < 2:
        world.pump.drain()
        time.sleep(0.02)
    assert len(reads) >= 2


def test_a_saved_connection_is_matched_by_the_bytes_of_its_name() -> None:
    odd = b"Caf\xe9"  # not UTF-8: shown with a replacement, matched by the bytes
    aps = [
        W.AccessPoint("a", W.ssid_text(odd), 50, True, odd),
        W.AccessPoint("b", "Caf?", 80, True, b"Caf?"),
    ]
    rows = W.build_rows(aps, {odd}, b"", b"", {}, 20, True)
    assert [(r.raw, r.known) for r in rows] == [(odd, True), (b"Caf?", False)]


def test_the_module_source_has_no_secret_or_agent_call() -> None:
    import ast

    tree = ast.parse(Path(W.__file__).read_text())
    docstrings = {id(n.value) for n in ast.walk(tree) if isinstance(n, ast.Expr)}
    words = {
        n.value
        for n in ast.walk(tree)
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docstrings
    }
    names = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)} | {
        n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)
    }
    text = " ".join(words | names)
    for banned in ("GetSecrets", "AddAndActivateConnection", "RegisterAgent", "AgentManager"):
        assert banned not in text, banned


def test_a_refused_activation_returns_the_row_and_says_so(world: World) -> None:
    world.nm.service.up()
    assert world.wait(lambda v: v.get("present") is True)
    world.nm.join_error = True
    rows = {r["name"]: r["id"] for r in refresh(world)}
    world.act("join", rows["CafeNet"])
    deadline = time.monotonic() + 3
    while time.monotonic() < deadline and (W.COULD_NOT_JOIN, "assertive") not in world.said:
        world.pump.drain()
        time.sleep(0.02)
    assert (W.COULD_NOT_JOIN, "assertive") in world.said
    assert world.instance.connecting == b""


def test_no_secret_call_is_ever_made_and_no_name_is_logged(world: World) -> None:
    from loguru import logger

    lines: list[str] = []
    sink = logger.add(lambda m: lines.append(str(m)), level="DEBUG")
    try:
        world.nm.service.up()
        assert world.wait(lambda v: v.get("present") is True)
        rows = {r["name"]: r["id"] for r in refresh(world)}
        world.act("join", rows["CafeNet"])
        world.act("join", rows["GuestNet"])
        world.act("disconnect")
        world.act("rescan")
        time.sleep(0.4)
        world.pump.drain()
    finally:
        logger.remove(sink)
    assert "FORBIDDEN" not in world.nm.calls
    text = "\n".join(lines)
    for name in ("HomeNet", "CafeNet", "GuestNet"):
        assert name not in text


def test_the_switch_writes_wireless_enabled_and_follows_a_change_made_elsewhere(
    world: World,
) -> None:
    world.nm.service.up()
    assert world.wait(lambda v: v.get("present") is True)
    world.act("set_enabled", False)
    assert world.wait(lambda v: v.get("enabled") is False)
    assert world.nm.root.sets[-1] == ("WirelessEnabled", False)
    assert world.values()["glyph"] == "mdi:wifi-off"
    assert change(world, "WirelessEnabled", True, "enabled")  # another client switches it on


def test_a_hardware_switch_disables_the_switch_with_the_reason(world: World) -> None:
    world.nm.service.up()
    assert world.wait(lambda v: v.get("present") is True)
    assert change(world, "WirelessHardwareEnabled", False, "blocked")
    world.act("open")
    assert world.popup_data["switch_enabled"] is False
    assert world.popup_data["reason"] == "Turned off by a switch"
    before = len(world.nm.root.sets)
    world.act("set_enabled", False)
    time.sleep(0.2)
    assert len(world.nm.root.sets) == before


def test_with_wifi_off_the_list_is_empty_and_no_scan_is_asked(world: World) -> None:
    world.nm.service.up()
    assert world.wait(lambda v: v.get("present") is True)
    assert change(world, "WirelessEnabled", False, "enabled")
    world.act("open")
    assert world.popup_data["networks"] == [] and world.popup_data["empty"] == "Wi-Fi is off"
    time.sleep(0.2)
    assert "RequestScan" not in world.nm.calls


def test_a_network_that_is_not_saved_has_a_row_button_that_opens_the_network_settings(
    world: World,
) -> None:
    world.nm.service.up()
    assert world.wait(lambda v: v.get("present") is True)
    rows = {r["name"]: r for r in refresh(world)}
    assert [rows[n]["action"] for n in ("HomeNet", "CafeNet", "GuestNet")] == [
        "Disconnect", "Join", "Settings",
    ]  # fmt: skip
    world.act("open_settings")  # what the row's button calls
    assert world.launched == [("kcm_networkmanagement", "token-1")]  # by id, nothing else
    assert not world.popup_open  # the popup closes
    assert world.nm.calls.count("ActivateConnection") == 0 and "FORBIDDEN" not in world.nm.calls


def test_a_failed_start_of_the_settings_is_said_and_no_setting_app_means_no_button(
    world: World,
) -> None:
    world.nm.service.up()
    assert world.wait(lambda v: v.get("present") is True)
    world.launch_fails = True
    world.act("open_settings")
    assert ("Could not start the network settings", "assertive") in world.said
    world.instance.settings_app = ""
    assert {r["action"] for r in refresh(world)} == {"Disconnect", "Join", ""}
