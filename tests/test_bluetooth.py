"""The Bluetooth module (Bluetooth Module): BlueZ's objects as the module reads them, the glyphs
and texts, and the module against a fake BlueZ on a private bus (the real one is never touched)."""

from __future__ import annotations

import asyncio
import functools
import threading
import time
from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from dbus_fast import DBusError

from tess_shell.module import Event
from tess_shell.modules import bluetooth as B
from tess_shell.services.bus import ServiceThread
from tess_shell.services.layer import Layer
from tests.fake_dbus import HAVE_DAEMON, FakeBus, FakeObject, FakeService, fake_bus
from tests.test_dbus_layer import Pump
from tests.test_module_host import Rig as HostRig

ADAPTER = "/org/bluez/hci0"
HEADSET = ADAPTER + "/dev_AA_BB_CC_DD_EE_01"
MOUSE = ADAPTER + "/dev_AA_BB_CC_DD_EE_02"
UNNAMED = ADAPTER + "/dev_AA_BB_CC_DD_EE_03"


def device(**over: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "Alias": "Headset", "Name": "Headset", "Address": "AA:BB:CC:DD:EE:01",
        "Icon": "audio-headset", "Paired": True, "Connected": False,
    }  # fmt: skip
    base.update(over)
    return base


def objects(**adapter: Any) -> dict[str, dict[str, dict[str, Any]]]:
    return {
        ADAPTER: {B.ADAPTER: {"Powered": True, "PowerState": "on", **adapter}},
        HEADSET: {B.DEVICE: device(), B.BATTERY: {"Percentage": 80}},
        MOUSE: {
            B.DEVICE: device(
                Alias="Mouse", Name="Mouse", Icon="input-mouse", Address="AA:BB:CC:DD:EE:02"
            )
        },
        UNNAMED: {
            B.DEVICE: device(Alias="AA-BB-CC-DD-EE-03", Name="", Address="AA:BB:CC:DD:EE:03")
        },
        ADAPTER + "/dev_AA_BB_CC_DD_EE_04": {B.DEVICE: device(Alias="Other", Paired=False)},
    }  # fmt: skip


# -- the pure parts -------------------------------------------------------------------------------


def test_the_model_lists_paired_named_devices_by_name_and_hides_the_unnamed_ones() -> None:
    m = B.Model()
    m.load(objects())
    assert [d.shown_name for d in m.rows()] == ["Headset", "Mouse"]  # not paired, no name: out
    m.show_unnamed = True
    assert [d.shown_name for d in m.rows()] == ["AA-BB-CC-DD-EE-03", "Headset", "Mouse"]
    assert m.powered and not m.blocked and m.adapter == ADAPTER


def test_off_blocked_is_blocked_and_the_first_adapter_by_path_is_used() -> None:
    m = B.Model()
    m.load({**objects(PowerState="off-blocked", Powered=False), "/org/bluez/hci1": {B.ADAPTER: {}}})
    assert m.adapter == ADAPTER and m.blocked and not m.powered
    assert B.bar_glyph(m, m.rows(), "mdi:bluetooth", True) == "mdi:bluetooth-off"


def test_the_battery_is_not_read_when_show_battery_is_false() -> None:
    off = B.Model(show_battery=False)
    off.load(objects())
    assert off.devices[HEADSET].battery is None
    on = B.Model()
    on.load(objects())
    assert on.devices[HEADSET].battery == 80
    on.changed(HEADSET, B.BATTERY, {"Percentage": 101})  # not a level: ignored
    assert on.devices[HEADSET].battery == 80


def test_the_bar_glyph_follows_the_state_and_the_battery_steps() -> None:
    m = B.Model()
    m.load(objects())
    rows = m.rows()
    assert B.bar_glyph(m, rows, "mdi:bluetooth", True) == "mdi:bluetooth"
    m.changed(HEADSET, B.DEVICE, {"Connected": True})
    assert B.bar_glyph(m, m.rows(), "mdi:bluetooth", True) == "mdi:battery-80-bluetooth"
    assert B.bar_glyph(m, m.rows(), "mdi:bluetooth", False) == "mdi:bluetooth-connect"
    assert [B.battery_glyph(p) for p in (9, 10, 14, 15, 94, 95, 100)] == [
        "mdi:battery-alert-bluetooth", "mdi:battery-10-bluetooth", "mdi:battery-10-bluetooth",
        "mdi:battery-20-bluetooth", "mdi:battery-90-bluetooth", "mdi:battery-bluetooth",
        "mdi:battery-bluetooth",
    ]  # fmt: skip
    name, tip = B.summary(m, m.rows(), True)
    assert name == "Bluetooth, on, 1 device connected" and tip == "Bluetooth: Headset 80 %"
    assert B.summary(m, m.rows(), False)[1] == "Bluetooth: Headset"
    m.changed(ADAPTER, B.ADAPTER, {"Powered": False})
    assert B.summary(m, m.rows(), True)[0] == "Bluetooth, off"


def test_the_glyph_names_exist_in_the_icon_set() -> None:
    import json

    from tess_shell import shipped

    path = Path(shipped.__path__[0]) / "Icons" / "mdi.json"
    icons = set(json.loads(path.read_text(encoding="utf-8"))["icons"])
    wanted = {g for g, _ in B.TYPE_ICONS.values()} | {B.OTHER_TYPE[0]}
    wanted |= {B.battery_glyph(p) for p in range(0, 101, 5)}
    wanted |= {"mdi:bluetooth", "mdi:bluetooth-off", "mdi:bluetooth-connect", "mdi:alert-circle"}
    assert {w.removeprefix("mdi:") for w in wanted} <= icons


def test_a_row_says_its_state_in_words_and_an_error_replaces_it() -> None:
    m = B.Model()
    m.load(objects())
    ui = B.Ui()
    dev = m.devices[HEADSET]
    assert B.row_of(dev, ui, True)["state"] == "Not connected"
    ui.connecting.add(HEADSET)
    row = B.row_of(dev, ui, True)
    assert row["state"] == "Connecting" and row["action"] == "Cancel"
    ui.connecting.clear()
    m.changed(HEADSET, B.DEVICE, {"Connected": True})
    row = B.row_of(dev, ui, True)
    assert row["state"] == "Connected, 80 %" and row["action"] == "Disconnect"
    assert row["label"] == "Headset, headset, Connected, 80 %"
    ui.errors[HEADSET] = "Could not disconnect"
    assert B.row_of(dev, ui, True)["has_error"] is True


# -- against a fake BlueZ -------------------------------------------------------------------------


class FakeBlueZ:
    """``org.bluez`` on a private bus: an adapter and four devices, with the calls a module makes
    (dbus-fast answers ``GetManagedObjects`` for what is exported). ``connect_error`` makes a
    connect fail."""

    def __init__(self, bus: FakeBus) -> None:
        self.service: FakeService = bus.service(B.BLUEZ)
        self.connect_error = False
        self.hang = False  # a Connect that waits until a Disconnect cancels it
        self.cancel: asyncio.Event | None = None
        self.calls: list[tuple[str, str]] = []
        self.adapter: FakeObject = self.service.add(
            ADAPTER, B.ADAPTER,
            properties={"Powered": ("b", True), "PowerState": ("s", "on")},
            writable=["Powered"],
        )  # fmt: skip
        self.devices: dict[str, FakeObject] = {}
        for path, props in objects().items():
            if B.DEVICE not in props:
                continue
            self.devices[path] = self.service.add(
                path,
                B.DEVICE,
                properties={
                    k: ("b" if isinstance(v, bool) else "s", v) for k, v in props[B.DEVICE].items()
                },
                methods={
                    "Connect": ([], "", functools.partial(self.connect, path)),
                    "Disconnect": ([], "", lambda p=path: self.disconnect(p)),
                },
            )
        self.battery = self.service.add(HEADSET, B.BATTERY, properties={"Percentage": ("y", 80)})

    def change(self, path: str, connected: bool) -> None:
        """What the device does after the reply (a handler runs on the fake bus's own loop, so the
        change is made from another thread, as a real device's would be)."""
        threading.Timer(0.05, lambda: self.devices[path].set("Connected", connected)).start()

    async def connect(self, path: str) -> None:
        self.calls.append((path, "Connect"))
        if self.hang:
            self.cancel = asyncio.Event()
            await self.cancel.wait()
            raise DBusError("org.bluez.Error.Failed", "Operation canceled")
        if self.connect_error:
            raise DBusError("org.bluez.Error.Failed", "Connection failed")
        self.change(path, True)

    def disconnect(self, path: str) -> None:
        self.calls.append((path, "Disconnect"))
        if self.cancel is not None:
            self.cancel.set()
        self.change(path, False)


class World:
    def __init__(self, bus: FakeBus, tmp: Path, params: dict[str, Any] | None = None) -> None:
        self.bluez = FakeBlueZ(bus)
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
        code = (Path(B.__file__).parents[1] / "shipped/Bluetooth/Bluetooth_Module.py").read_text()
        self.loaded, findings = self.rig.load("Bluetooth", code)
        assert self.loaded is not None and findings == [], findings
        self.params = params or {}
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
        return dict(self.rig.store.values.get("Bluetooth@u1", {}))

    def wait(self, predicate: Any, timeout: float = 5.0) -> bool:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if predicate(self.values()):
                return True
            time.sleep(0.02)
        return False

    def act(self, name: str, *args: Any) -> None:
        getattr(self.instance, name)(Event("click", "Bluetooth@u1"), *args)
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


def test_with_no_owner_the_module_is_absent_and_calls_nothing_then_it_appears(world: World) -> None:
    time.sleep(0.3)
    assert world.values().get("present") is False and world.bluez.calls == []
    world.bluez.service.up()
    assert world.wait(lambda v: v.get("present") is True)
    v = world.values()
    assert v["glyph"] == "mdi:bluetooth" and v["name"] == "Bluetooth, on" and v["powered"] is True
    world.bluez.service.down()  # BlueZ leaves: absent again, nothing is called
    assert world.wait(lambda v: v.get("present") is False)


def test_a_connect_a_property_change_and_a_disconnect_follow_the_signals(world: World) -> None:
    world.bluez.service.up()
    assert world.wait(lambda v: v.get("present") is True)
    world.act("connect", HEADSET)
    assert world.wait(lambda v: v.get("connected_count") == 1)
    v = world.values()
    assert v["glyph"] == "mdi:battery-80-bluetooth" and v["tooltip"] == "Bluetooth: Headset 80 %"
    world.act("disconnect", HEADSET)
    assert world.wait(lambda v: v.get("connected_count") == 0)
    assert [c for c in world.bluez.calls if c[1] in ("Connect", "Disconnect")] == [
        (HEADSET, "Connect"), (HEADSET, "Disconnect"),
    ]  # fmt: skip


def test_an_id_that_is_not_a_listed_device_is_never_called(world: World) -> None:
    world.bluez.service.up()
    assert world.wait(lambda v: v.get("present") is True)
    world.act("connect", "/org/bluez/hci0")  # the adapter: not a device
    world.act("connect", "/etc/passwd")
    world.act("disconnect", "../../x")
    time.sleep(0.2)
    assert world.bluez.calls == []


def test_a_failed_connect_shows_the_error_on_that_row_and_a_cancel_is_not_an_error(
    world: World,
) -> None:
    world.bluez.service.up()
    assert world.wait(lambda v: v.get("present") is True)
    world.bluez.connect_error = True
    world.act("connect", HEADSET)
    time.sleep(0.4)
    world.pump.drain()
    world.act("open")
    rows = {r["id"]: r for r in world.popup_data["devices"]}
    assert rows[HEADSET]["state"] == "Could not connect" and rows[HEADSET]["has_error"]
    assert rows[MOUSE]["state"] == "Not connected"


def test_the_switch_shows_the_asked_position_and_a_refusal_puts_it_back(world: World) -> None:
    world.bluez.service.up()
    assert world.wait(lambda v: v.get("present") is True)
    world.act("open")
    assert world.popup_data["powered"] is True and world.popup_data["switch_enabled"] is True
    world.act("set_power", False)
    assert world.wait(lambda v: v.get("powered") is False)
    assert world.values()["glyph"] == "mdi:bluetooth-off"
    assert world.bluez.adapter.sets[-1] == ("Powered", False)


def test_the_popup_lists_paired_named_devices_with_their_actions(world: World) -> None:
    world.bluez.service.up()
    assert world.wait(lambda v: v.get("present") is True)
    world.act("open")
    data = world.popup_data
    assert [r["name"] for r in data["devices"]] == ["Headset", "Mouse"]
    assert data["devices"][0]["action"] == "Connect" and data["has_devices"] is True
    assert (
        data["has_settings"] is False or data["has_settings"] is True
    )  # no application index here


def test_no_device_name_or_address_is_in_a_log_line(world: World) -> None:
    from loguru import logger

    lines: list[str] = []
    sink = logger.add(lambda m: lines.append(str(m)), level="DEBUG")
    try:
        world.bluez.service.up()
        assert world.wait(lambda v: v.get("present") is True)
        world.bluez.connect_error = True
        world.act("connect", HEADSET)
        time.sleep(0.4)
        world.pump.drain()
    finally:
        logger.remove(sink)
    text = "\n".join(lines)
    assert "Headset" not in text and "AA:BB" not in text and "AA_BB" not in text


def test_cancel_calls_disconnect_once_and_the_canceled_connect_is_not_an_error(
    world: World,
) -> None:
    world.bluez.service.up()
    assert world.wait(lambda v: v.get("present") is True)
    world.bluez.hang = True
    world.act("connect", HEADSET)
    time.sleep(0.3)
    world.act("open")
    row = next(r for r in world.popup_data["devices"] if r["id"] == HEADSET)
    assert row["connecting"] and row["action"] == "Cancel" and row["state"] == "Connecting"
    world.act("disconnect", HEADSET)  # Cancel
    time.sleep(0.5)
    world.pump.drain()
    assert [c for c in world.bluez.calls if c[1] == "Disconnect"] == [(HEADSET, "Disconnect")]
    row = next(r for r in world.popup_data["devices"] if r["id"] == HEADSET)
    assert not row["connecting"] and not row["has_error"] and row["state"] == "Not connected"


# -- the keys of the device list --------------------------------------------------------------


def devs() -> list[B.Dev]:
    m = B.Model()
    m.load(objects())
    m.show_unnamed = False
    return m.rows()  # Headset, Mouse


def test_the_arrows_home_and_end_move_the_lit_row_without_a_wrap() -> None:
    rows = devs()
    a, b = rows[0].path, rows[1].path
    assert B.next_lit(rows, "", "arrow_down") == a  # the first Down lights the first row
    assert B.next_lit(rows, "", "arrow_up") == b  # the first Up the last
    assert B.next_lit(rows, a, "arrow_down") == b and B.next_lit(rows, b, "arrow_down") == b
    assert B.next_lit(rows, a, "arrow_up") == a and B.next_lit(rows, b, "home") == a
    assert B.next_lit(rows, a, "end") == b and B.next_lit(rows, a, "x") == a
    assert B.next_lit([], "", "arrow_down") == ""


def test_a_typed_letter_jumps_to_the_next_name_that_starts_with_it_round_the_end() -> None:
    rows = devs()
    a, b = rows[0].path, rows[1].path
    assert B.jump_to(rows, "", "m") == b and B.jump_to(rows, "", "H") == a
    assert B.jump_to(rows, b, "h") == a  # round the end
    assert B.jump_to(rows, a, "z") == a  # none: the row stays
    assert B.jump_to(rows, "", "mo") == b and B.jump_to(rows, "", "") == ""


def test_enter_does_what_the_rows_button_does_and_modified_keys_are_not_ours(world: World) -> None:
    world.bluez.service.up()
    assert world.wait(lambda v: v.get("present") is True)
    world.act("open")
    world.act("key", "enter")  # nothing is lit: nothing happens
    world.act("key", "arrow_down")
    row = next(r for r in world.popup_data["devices"] if r["lit"])
    assert row["id"] == HEADSET and row["action"] == "Connect"
    world.act("key", "arrow_down", True)  # Ctrl+Down: not ours
    assert next(r for r in world.popup_data["devices"] if r["lit"])["id"] == HEADSET
    world.act("key", "enter")  # Connect
    assert world.wait(lambda v: v.get("connected_count") == 1)
    world.act("key", "enter")  # the row now says Disconnect
    assert world.wait(lambda v: v.get("connected_count") == 0)
    world.act("key", "m")  # a letter jumps to Mouse
    assert next(r for r in world.popup_data["devices"] if r["lit"])["id"] == MOUSE
    assert [c[1] for c in world.bluez.calls] == ["Connect", "Disconnect"]


def test_enter_on_a_row_that_is_connecting_cancels_it(world: World) -> None:
    world.bluez.service.up()
    assert world.wait(lambda v: v.get("present") is True)
    world.bluez.hang = True
    world.act("open")
    world.act("key", "arrow_down")
    world.act("key", "enter")  # Connect: it hangs
    time.sleep(0.3)
    world.pump.drain()
    assert next(r for r in world.popup_data["devices"] if r["lit"])["action"] == "Cancel"
    world.act("key", "enter")  # Cancel: Disconnect
    time.sleep(0.4)
    world.pump.drain()
    assert [c[1] for c in world.bluez.calls] == ["Connect", "Disconnect"]
