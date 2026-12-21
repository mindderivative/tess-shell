"""The Peripherals module (Peripherals Module) against a fake UPower on a private bus (the real
one is never touched): which devices are shown, the filters, no UPower, names never logged."""

from __future__ import annotations

import time
from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from tess_shell.module import Event
from tess_shell.modules import peripherals as P
from tess_shell.services.bus import ServiceThread
from tess_shell.services.layer import Layer
from tests.fake_dbus import HAVE_DAEMON, FakeBus, FakeObject, FakeService, fake_bus
from tests.test_dbus_layer import Pump
from tests.test_module_host import Rig as HostRig

MOUSE, KEYBOARD, LAPTOP, LINE = 5, 6, 2, 1


def test_params_ids_and_the_filters() -> None:
    P.check_params({"Threshold": 20})
    for bad in (0, 100, "x", True, None):
        with pytest.raises(ValueError):
            P.check_params({"Threshold": bad})
    assert P.short_id("/a/b") == P.short_id("/a/b") and "/" not in P.short_id("/a/b")
    mouse = {"Type": 5, "Model": "Secret Mouse", "Percentage": 15.0, "State": 2, "IsPresent": True}
    assert P.is_peripheral(mouse)
    assert not P.is_peripheral({**mouse, "Type": 2})  # a laptop battery
    assert not P.is_peripheral({**mouse, "PowerSupply": True})
    assert not P.is_peripheral({**mouse, "IsPresent": False})
    assert not P.is_peripheral({"Type": True})
    r = P.record("/p", mouse, 20)
    assert r["low"] and r["percent"] == 15 and r["state"] == "Discharging" and r["kind"] == "Mouse"
    assert P.record("/p", {**mouse, "Percentage": 80.0}, 20)["low"] is False
    assert P.record("/p", {**mouse, "Percentage": 80.0, "WarningLevel": 3}, 20)["low"] is True
    assert P.record("/p", {**mouse, "Percentage": float("nan")}, 20)["percent"] == -1
    assert P.record("/p", {**mouse, "Model": ""}, 20)["name"] == "Mouse"
    assert len(P.record("/p", {**mouse, "Model": "x" * 500}, 20)["name"]) == P.MAX_NAME


def test_sorting_and_the_two_filters() -> None:
    a = P.record("/a", {"Type": 5, "Model": "B", "Percentage": 80.0, "State": 1}, 20)
    b = P.record("/b", {"Type": 6, "Model": "A", "Percentage": 10.0, "State": 2}, 20)
    c = P.record("/c", {"Type": 17, "Model": "C", "State": 4}, 20)  # unknown percentage
    assert [d["name"] for d in P.shown([a, b, c], False, False)] == ["A", "B", "C"]
    assert [d["name"] for d in P.shown([a, b, c], True, False)] == ["A"]
    assert [d["name"] for d in P.shown([a, b, c], False, True)] == ["A"]  # charging, full hidden
    assert P.label_text([b, a]) == "Peripheral batteries, lowest 10 %"
    assert P.label_text([]) == "Peripheral batteries"
    assert P.row_label(b) == "A, 10 percent, discharging"
    assert "unknown" in P.row_label(c)


class FakeUPower:
    def __init__(self, bus: FakeBus) -> None:
        self.service: FakeService = bus.service(P.UPOWER)
        self.paths: list[str] = []
        self.objects: dict[str, FakeObject] = {}
        self.root: FakeObject = self.service.add(
            P.UPOWER_PATH, P.UPOWER_INTERFACE,
            methods={"EnumerateDevices": ([], "ao", lambda: list(self.paths))},
            signals={"DeviceAdded": "o", "DeviceRemoved": "o"},
        )  # fmt: skip

    def device(
        self, name: str, kind: int, percent: float, state: int = 2, listed: bool = True, **more: Any
    ) -> str:
        path = f"/org/freedesktop/UPower/devices/{name}"
        props = {
            "Type": ("u", kind), "Model": ("s", more.pop("model", name)),
            "Percentage": ("d", percent), "State": ("u", state),
            "PowerSupply": ("b", more.pop("supply", False)), "IsPresent": ("b", True),
            "WarningLevel": ("u", more.pop("warning", 1)),
        }  # fmt: skip
        self.objects[path] = self.service.add(path, P.DEVICE_INTERFACE, properties=props)
        if listed:
            self.paths.append(path)
        return path


class World:
    def __init__(self, bus: FakeBus, tmp: Path) -> None:
        self.up = FakeUPower(bus)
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
            announce=lambda keys, text, politeness: self.said.append((text, politeness)) or True
        )
        code = (
            Path(P.__file__).parents[1] / "shipped/Peripherals/Peripherals_Module.py"
        ).read_text()
        self.loaded, findings = self.rig.load("Peripherals", code)
        assert self.loaded is not None and findings == [], findings
        self.instance: Any = self.loaded.instance

    def start(self, **params: Any) -> None:
        self.loaded.ctx.uses["Peripherals@u1"].params.update(params)  # type: ignore[union-attr]
        self.rig.host.start(self.loaded)  # type: ignore[arg-type]

    def popup_call(self, module: str, use: Any, name: str, data: Any, anchor: Any = None) -> None:
        self.popup_open = not self.popup_open
        self.popup_data = dict(data or {})

    def popup_update(self, name: str, data: Any) -> bool:
        self.popup_data = dict(data)
        return True

    def values(self) -> dict[str, Any]:
        self.pump.drain()
        self.rig.store.flush()
        return dict(self.rig.store.values.get("Peripherals@u1", {}))

    def wait(self, predicate: Any, timeout: float = 5.0) -> bool:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if predicate(self.values()):
                return True
            time.sleep(0.02)
        return False

    def act(self, name: str) -> None:
        getattr(self.instance, name)(Event("click", "Peripherals@u1"))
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


def test_only_peripherals_are_shown_and_the_laptop_battery_never(world: World) -> None:
    world.up.device("battery_BAT0", LAPTOP, 55.0, supply=True)
    world.up.device("line_power_AC", LINE, 0.0, supply=True)
    world.up.device("mouse", MOUSE, 15.0, model="Tiny Mouse")
    world.up.service.up()
    world.start()
    assert world.wait(lambda v: v.get("count") == 1 and v.get("available") is True)
    v = world.values()
    assert v["lowest"] == 15 and v["icon"] == "mouse" and v["text"] == "15 %"
    assert [d["name"] for d in v["devices"]] == ["Tiny Mouse"]
    assert v["label"] == "Peripheral batteries, lowest 15 %"


def test_only_low_and_hide_charging_filter_what_is_shown(world: World) -> None:
    world.up.device("mouse", MOUSE, 80.0)
    world.up.device("kbd", KEYBOARD, 10.0, state=1)  # charging
    world.up.service.up()
    world.start()
    assert world.wait(lambda v: v.get("count") == 2)
    world.instance.params().update({"Only_Low": True})
    world.instance.publish()
    assert world.wait(lambda v: v.get("count") == 1 and v["devices"][0]["kind"] == "Keyboard")
    world.instance.params().update({"Only_Low": False, "Hide_Charging": True})
    world.instance.publish()
    assert world.wait(lambda v: v.get("count") == 1 and v["devices"][0]["kind"] == "Mouse")


def test_no_device_and_no_upower_are_hidden_without_asking_the_bus_to_start_it(
    world: World,
) -> None:
    later = world.up.device("mouse", MOUSE, 40.0, listed=False)  # exists, not listed yet
    world.start()
    time.sleep(0.3)
    assert world.values().get("available") is False  # nobody owns the name
    world.up.service.up()
    deadline = time.monotonic() + 5
    while not world.instance.owner and time.monotonic() < deadline:
        world.pump.drain()  # the module has seen the owner and listed the (no) devices
        time.sleep(0.02)
    assert world.instance.owner and world.values().get("count") == 0
    world.up.paths.append(later)
    for _ in range(4):
        world.up.root.emit("DeviceAdded", later)
        if world.wait(lambda v: v.get("count") == 1, 1.0):
            break
    assert world.values()["count"] == 1
    world.up.root.emit("DeviceRemoved", later)
    assert world.wait(lambda v: v.get("count") == 0 and v.get("available") is False)


def test_a_property_change_updates_the_value_and_the_open_popup(world: World) -> None:
    path = world.up.device("mouse", MOUSE, 50.0, model="Pop Mouse")
    world.up.service.up()
    world.start()
    assert world.wait(lambda v: v.get("lowest") == 50)
    world.act("open")
    assert world.popup_open and world.popup_data["devices"][0]["name"] == "Pop Mouse"
    assert world.popup_data["devices"][0]["label"] == "Pop Mouse, 50 percent, discharging"
    world.up.objects[path].set("Percentage", 12.0)
    assert world.wait(lambda v: v.get("lowest") == 12)
    assert world.popup_data["devices"][0]["percent"] == 12
    world.act("close")
    assert not world.popup_open


def test_a_device_name_is_never_logged_and_announce_names_the_kind(world: World) -> None:
    lines: list[str] = []
    ctx = world.loaded.ctx
    ctx.log = SimpleNamespace(  # type: ignore[assignment,union-attr]
        debug=lines.append, warning=lines.append, error=lines.append, info=lines.append,
        opt=lambda **k: SimpleNamespace(error=lines.append),
    )  # fmt: skip
    path = world.up.device("mouse", MOUSE, 60.0, model="Zebra Secret 9000")
    world.up.service.up()
    world.start(Announce=True)
    assert world.wait(lambda v: v.get("lowest") == 60)
    time.sleep(0.3)
    world.up.objects[path].set("Percentage", 10.0)
    assert world.wait(lambda v: v.get("lowest") == 10)
    assert any(text == "Low battery: mouse" for text, _ in world.said)
    assert not any("Zebra" in line for line in lines) and not any(
        "Zebra" in t for t, _ in world.said
    )


def test_after_stop_nothing_changes(world: World) -> None:
    world.up.device("mouse", MOUSE, 30.0)
    world.up.service.up()
    world.start()
    assert world.wait(lambda v: v.get("count") == 1)
    world.instance.stop()
    world.instance.changed("/x", {"Type": 5})
    world.instance.listed(world.instance.generation, ["/y"])
    assert world.instance.props == {} and world.instance.subs == {} and not world.instance.owner
