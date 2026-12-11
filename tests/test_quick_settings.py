"""The Quick Settings module (Quick Settings Module): the tiles and their rules as functions, and
the module against fake services on a private bus (NetworkManager, UPower, the power profiles,
KWin's Night Light, KDE's brightness and BlueZ). Nothing writes a real setting."""

from __future__ import annotations

import concurrent.futures
import time
from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from dbus_fast import Variant

from tess_shell.module import Event
from tess_shell.modules import quick_settings as Q
from tess_shell.services.bus import ServiceThread
from tess_shell.services.layer import Layer
from tests.fake_dbus import HAVE_DAEMON, FakeBus, FakeObject, fake_bus
from tests.test_bluetooth import FakeBlueZ
from tests.test_dbus_layer import Pump
from tests.test_module_host import Rig as HostRig

NM_DEVICE = "/org/freedesktop/NetworkManager/Devices/1"


# -- the pure parts -------------------------------------------------------------------------------


def test_the_lists_are_read_in_order_and_an_unknown_name_warns_once_per_name() -> None:
    warned: list[str] = []
    got = Q.names_of("Power_Profile, Wifi, Nope, Wifi", Q.TILE_NAMES, warned.append)
    assert got == ["Power_Profile", "Wifi"] and len(warned) == 1 and "Nope" in warned[0]
    assert Q.names_of("", Q.SLIDER_NAMES) == [] and Q.names_of(" , ", Q.SLIDER_NAMES) == []


def state(**over: Any) -> Q.State:
    s = Q.State(nm_present=True, wifi_device=True, wifi_on=True, wwan_on=False)
    s.profile, s.profiles = "balanced", ["power-saver", "balanced", "performance"]
    for key, value in over.items():
        setattr(s, key, value)
    return s


def test_a_tile_whose_service_is_absent_is_not_shown_whatever_the_list_says() -> None:
    wanted = list(Q.TILE_NAMES)
    shown = [r["name"] for r in Q.tiles_of(Q.State(), wanted)]
    assert shown == []  # nothing is there
    shown = [r["name"] for r in Q.tiles_of(state(), wanted)]
    assert shown == ["Wifi", "Power_Profile", "Airplane"]  # no BlueZ, no Night Light
    ordered = [r["name"] for r in Q.tiles_of(state(), ["Power_Profile", "Wifi"])]
    assert ordered == ["Power_Profile", "Wifi"]


def test_wifi_is_disabled_with_the_reason_when_a_switch_turned_it_off() -> None:
    (row,) = Q.tiles_of(state(wifi_hardware=False, wifi_on=True), ["Wifi"])
    assert row["enabled"] is False and row["subtitle"] == "Turned off by a switch"
    (row,) = Q.tiles_of(state(wifi_name="Home"), ["Wifi"])
    assert row["on"] and row["subtitle"] == "Home" and row["icon"] == "mdi:wifi"


def test_night_light_is_disabled_when_off_in_the_settings_or_paused_by_another_application() -> (
    None
):
    base = {"night_available": True, "night_enabled": True}
    (row,) = Q.tiles_of(state(**base), ["Night_Light"])
    assert row["on"] and row["enabled"] and row["subtitle"] == "On"
    (row,) = Q.tiles_of(state(night_available=True), ["Night_Light"])
    assert not row["enabled"] and "system settings" in row["subtitle"]
    (row,) = Q.tiles_of(state(**base, night_inhibited=True), ["Night_Light"])
    assert not row["enabled"] and row["subtitle"] == "Paused by another application"
    (row,) = Q.tiles_of(state(**base, night_inhibited=True, night_cookie=7), ["Night_Light"])
    assert row["enabled"] and not row["on"]  # paused by this module: it can undo it
    assert Q.tiles_of(state(night_enabled=True), ["Night_Light"]) == []  # not available: hidden


def test_airplane_turns_off_only_what_is_on_and_gives_back_only_that() -> None:
    radios = Q.Radios(wifi=True, wwan=False, bluetooth=True)
    assert radios.to_turn_off() == ["wifi", "bluetooth"] and not radios.on
    radios.saved = {"wifi", "bluetooth"}
    radios.wifi = radios.bluetooth = False
    assert radios.on and sorted(radios.to_restore()) == ["bluetooth", "wifi"]
    radios.wifi = True  # someone turned a radio on again
    assert radios.blocked and not radios.on and radios.to_restore() == ["bluetooth"]
    assert not Q.Radios().switchable and not Q.Radios().on


def test_the_profile_row_names_the_reduced_mode() -> None:
    (row,) = Q.tiles_of(state(degraded="lap-detected"), ["Power_Profile"])
    assert row["subtitle"] == Q.DEGRADED_WORDS["lap-detected"]
    assert [c["id"] for c in row["profiles"]] == ["power-saver", "balanced", "performance"]
    assert [c["id"] for c in row["profiles"] if c["on"]] == ["balanced"]


def test_the_brightness_never_goes_below_the_safe_minimum() -> None:
    assert Q.brightness_target(0, 1000, 50) == 50 and Q.brightness_target(100, 1000, 50) == 1000
    assert Q.brightness_target(150, 1000, 0) == 1000 and Q.brightness_target(-5, 1000, 0) == 0


def test_the_cluster_has_up_to_three_glyphs_and_airplane_replaces_the_network_one() -> None:
    s = state(
        volume=40, muted=False, battery_present=True, battery_percent=83, battery_charging=True
    )
    assert Q.cluster_of(s) == ["mdi:wifi", "mdi:volume-medium", "mdi:battery-charging-80"]
    s.volume, s.muted = 40, True
    assert Q.cluster_of(s)[1] == "mdi:volume-mute"
    off = state(wifi_on=False, wwan_on=False)
    assert Q.cluster_of(off)[0] == "mdi:airplane"  # every radio it can switch is off


def test_the_glyph_names_exist_in_the_icon_set() -> None:
    import json

    from tess_shell import shipped

    path = Path(shipped.__path__[0]) / "Icons" / "mdi.json"
    icons = set(json.loads(path.read_text(encoding="utf-8"))["icons"])
    wanted = {Q.battery_glyph(p, c) for p in range(0, 101, 5) for c in (True, False)}
    wanted |= {Q.volume_glyph(v, m) for v in (0, 20, 50, 90) for m in (True, False)}
    wanted |= {"mdi:wifi", "mdi:wifi-off", "mdi:airplane", "mdi:bluetooth", "mdi:bluetooth-off"}
    wanted |= {"mdi:weather-night", "mdi:white-balance-sunny", "mdi:brightness-6"}
    assert {w.removeprefix("mdi:") for w in wanted} <= icons


# -- the fake services ----------------------------------------------------------------------------


class Fakes:
    """The services a Quick Settings talks to, on one private bus."""

    def __init__(self, bus: FakeBus) -> None:
        self.calls: list[tuple[str, tuple[Any, ...]]] = []
        nm = bus.service(Q.NM)
        self.nm: FakeObject = nm.add(
            Q.NM_PATH, Q.NM,
            properties={
                "WirelessEnabled": ("b", True), "WirelessHardwareEnabled": ("b", True),
                "WwanEnabled": ("b", False), "PrimaryConnection": ("o", "/"),
            },
            methods={"GetDevices": ([], "ao", lambda: [NM_DEVICE])},
            writable=["WirelessEnabled", "WwanEnabled"],
        )  # fmt: skip
        nm.add(NM_DEVICE, Q.NM_ROOT, properties={"DeviceType": ("u", 2)})
        nm.up()
        up = bus.service(Q.UPOWER)
        up.add(
            Q.DISPLAY_DEVICE, Q.DEVICE_INTERFACE,
            properties={"IsPresent": ("b", True), "Percentage": ("d", 80.0), "State": ("u", 2)},
        )  # fmt: skip
        up.up()
        name, path = Q.PROFILE_SERVICES[0]
        pp = bus.service(name)
        self.profiles: FakeObject = pp.add(
            path, name,
            properties={
                "ActiveProfile": ("s", "balanced"),
                "Profiles": ("aa{sv}", [{"Profile": Variant("s", p)} for p in Q.PROFILES]),
                "PerformanceDegraded": ("s", ""),
            },
            writable=["ActiveProfile"],
        )  # fmt: skip
        pp.up()
        kwin = bus.service(Q.NIGHT)
        self.night: FakeObject = kwin.add(
            Q.NIGHT_PATH, Q.NIGHT_INTERFACE,
            properties={
                "available": ("b", True), "enabled": ("b", True), "inhibited": ("b", False),
            },
            methods={
                "inhibit": ([], "u", lambda: self.record("inhibit", result=42)),
                "uninhibit": (["u"], "", lambda c: self.record("uninhibit", c)),
            },
        )  # fmt: skip
        kwin.up()
        pm = bus.service(Q.POWER)
        pm.add(
            Q.BRIGHTNESS_PATH, Q.BRIGHTNESS_INTERFACE,
            methods={
                "brightness": ([], "i", lambda: 500),
                "brightnessMax": ([], "i", lambda: 1000),
                "knownSafeBrightnessMin": ([], "i", lambda: 50),
                "setBrightnessSilent": (["i"], "", lambda v: self.record("setBrightnessSilent", v)),
            },
            signals={"brightnessChanged": "i"},
        )  # fmt: skip
        pm.up()
        self.bluez = FakeBlueZ(bus)

    def record(self, name: str, *args: Any, result: Any = None) -> Any:
        self.calls.append((name, args))
        return result

    def named(self, name: str) -> list[tuple[Any, ...]]:
        return [a for n, a in self.calls if n == name]


class FakeAudio:
    def __init__(self) -> None:
        outs = [
            SimpleNamespace(name="a", description="Speakers"),
            SimpleNamespace(name="b", description="Headphones"),
        ]
        self.state = SimpleNamespace(volume=50, muted=False, output=outs[0], outputs=outs)
        self.outputs: list[str] = []
        self.volumes: list[float] = []
        self.mutes: list[bool] = []
        self.callbacks: list[Any] = []

    def close(self) -> None:
        pass

    def on_changed(self, callback: Any) -> Any:
        callback(self.state)
        return SimpleNamespace(cancel=lambda: None)

    def done(self) -> concurrent.futures.Future[None]:
        future: concurrent.futures.Future[None] = concurrent.futures.Future()
        future.set_result(None)
        return future

    def set_volume(self, percent: float) -> concurrent.futures.Future[None]:
        self.volumes.append(percent)
        return self.done()

    def set_output(self, name: str) -> concurrent.futures.Future[None]:
        self.outputs.append(name)
        return self.done()

    def set_muted(self, muted: bool) -> concurrent.futures.Future[None]:
        self.mutes.append(muted)
        return self.done()


class World:
    def __init__(self, bus: FakeBus, tmp: Path, bluez_up: bool = True) -> None:
        self.fakes = Fakes(bus)
        if bluez_up:
            self.fakes.bluez.service.up()
        self.service = ServiceThread(bus.address, bus.address)
        self.service.start()
        self.pump = Pump()
        self.layer = Layer(self.service, self.pump.call_soon)
        self.audio = FakeAudio()
        self.rig = HostRig(tmp)
        self.rig.host.dbus = self.layer
        self.rig.host.call_soon = self.pump.call_soon
        self.rig.host.audio = SimpleNamespace(for_module=lambda module: self.audio)  # type: ignore[assignment]
        self.popup_open = False
        self.popup_data: dict[str, Any] = {}
        self.rig.host.popups = SimpleNamespace(  # type: ignore[assignment]
            call=self.popup_call,
            close_named=lambda name=None: None,
            update_data=self.popup_update,
            is_open=lambda name: self.popup_open,
        )
        code = (
            Path(Q.__file__).parents[1] / "shipped/Quick_Settings/Quick_Settings_Module.py"
        ).read_text()
        self.loaded, findings = self.rig.load("Quick_Settings", code)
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
        return dict(self.rig.store.values.get("Quick_Settings@u1", {}))

    def wait(self, predicate: Any, timeout: float = 5.0) -> bool:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            self.pump.drain()
            if predicate():
                return True
            time.sleep(0.02)
        return False

    def act(self, name: str, *args: Any) -> None:
        getattr(self.instance, name)(Event("click", "Quick_Settings@u1"), *args)
        self.pump.drain()

    def row(self, name: str) -> dict[str, Any] | None:
        return next((r for r in self.popup_data.get("rows", []) if r["name"] == name), None)

    def open(self) -> None:
        self.act("open")
        assert self.wait(lambda: self.row("Power_Profile") is not None)
        if self.fakes.bluez.service.unique_name is not None:  # BlueZ is on the bus: its tile comes
            assert self.wait(lambda: self.row("Bluetooth") is not None)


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


def test_the_cluster_follows_the_radios_the_sound_and_the_battery(world: World) -> None:
    assert world.wait(lambda: len(world.values().get("cluster", [])) == 3)
    glyphs = [c["glyph"] for c in world.values()["cluster"]]
    assert glyphs == ["mdi:wifi", "mdi:volume-medium", "mdi:battery-80"]
    world.fakes.nm.set("WirelessEnabled", False)
    # Wi-Fi is the only radio the module knows while the panel is closed: off is airplane mode
    assert world.wait(lambda: world.values()["cluster"][0]["glyph"] == "mdi:airplane")


def test_the_default_panel_has_wifi_bluetooth_and_profile_and_both_sliders(world: World) -> None:
    world.open()
    assert [r["name"] for r in world.popup_data["rows"]] == ["Wifi", "Bluetooth", "Power_Profile"]
    assert world.wait(
        lambda: [s["name"] for s in world.popup_data["sliders"]] == ["Volume", "Brightness"]
    )
    assert world.popup_data["sliders"][1]["value"] == 50


def test_wifi_writes_wireless_enabled_and_follows_a_change_from_elsewhere(world: World) -> None:
    world.open()
    world.act("toggle", "Wifi")
    assert world.wait(lambda: world.fakes.nm.values["WirelessEnabled"] is False)
    assert world.wait(lambda: world.row("Wifi")["on"] is False)  # type: ignore[index]
    world.fakes.nm.set("WirelessHardwareEnabled", False)
    assert world.wait(lambda: world.row("Wifi")["subtitle"] == "Turned off by a switch")  # type: ignore[index]
    assert world.row("Wifi")["enabled"] is False  # type: ignore[index]


def test_the_profile_row_writes_the_active_profile(world: World) -> None:
    world.open()
    world.act("set_profile", "performance")
    assert world.wait(lambda: world.fakes.profiles.values["ActiveProfile"] == "performance")
    assert world.wait(lambda: world.row("Power_Profile")["profile"] == "performance")  # type: ignore[index]
    world.act("set_profile", "turbo")  # not a profile: nothing is written
    time.sleep(0.2)
    assert world.fakes.profiles.values["ActiveProfile"] == "performance"


def test_night_light_inhibits_once_keeps_the_cookie_and_uninhibits_with_it(world: World) -> None:
    world.open()
    state = world.instance.state  # the default Tiles has no Night_Light: say what it would read
    state.night_available = state.night_enabled = True
    world.act("toggle", "Night_Light")
    assert world.wait(lambda: world.instance.state.night_cookie == 42)
    assert world.fakes.named("inhibit") == [()]
    world.act("toggle", "Night_Light")
    assert world.wait(lambda: world.fakes.named("uninhibit") == [(42,)])
    assert world.instance.state.night_cookie is None


def test_the_cookie_is_released_when_the_module_stops(world: World) -> None:
    world.open()
    world.instance.state.night_enabled = True
    world.act("toggle", "Night_Light")
    assert world.wait(lambda: world.instance.state.night_cookie == 42)
    world.rig.host.stop_all()
    assert world.wait(lambda: world.fakes.named("uninhibit") == [(42,)])


def test_airplane_turns_off_the_radios_that_were_on_and_restores_only_those(world: World) -> None:
    world.open()
    assert world.wait(lambda: world.instance.state.bluez.powered)
    world.fakes.nm.set("WwanEnabled", False)  # the user had this one off
    world.act("toggle", "Airplane")
    assert world.wait(lambda: world.fakes.nm.values["WirelessEnabled"] is False)
    assert world.wait(lambda: world.fakes.bluez.adapter.values["Powered"] is False)
    assert world.fakes.nm.values["WwanEnabled"] is False
    assert world.instance.state.saved == {"wifi", "bluetooth"}
    # the module has to have SEEN both radios go off (their signals), or the second press is read
    # as "something is on": turn them off again instead of restoring
    assert world.wait(
        lambda: world.instance.state.wifi_on is False and not world.instance.state.bluez.powered
    )
    world.act("toggle", "Airplane")
    assert world.wait(lambda: world.fakes.nm.values["WirelessEnabled"] is True)
    assert world.wait(lambda: world.fakes.bluez.adapter.values["Powered"] is True)
    assert world.fakes.nm.values["WwanEnabled"] is False  # still off: it was never turned off by it


def test_a_slider_moves_the_volume_and_the_brightness_never_below_the_minimum(world: World) -> None:
    world.open()
    assert world.wait(lambda: world.instance.state.brightness is not None)
    world.act("set_slider", "Volume", 30, True)
    assert world.audio.volumes == [30.0]
    world.act("set_slider", "Brightness", 0, True)
    assert world.wait(lambda: world.fakes.named("setBrightnessSilent") == [(50,)])
    world.act("set_mute", True)
    assert world.audio.mutes == [True]


def test_a_drag_writes_at_most_twenty_a_second_and_the_release_writes_the_last(
    world: World,
) -> None:
    assert world.wait(lambda: world.instance.state.volume is not None)
    now = [100.0]
    world.instance.clock = lambda: now[0]
    for n in range(10):  # ten moves inside 20 ms
        world.act("set_slider", "Volume", 10 + n, False)
        now[0] += 0.002
    assert len(world.audio.volumes) == 1
    world.act("set_slider", "Volume", 19, True)
    assert world.audio.volumes == [10.0, 19.0]
    now[0] += 0.06
    world.act("set_slider", "Volume", 25, False)
    assert len(world.audio.volumes) == 3


def test_a_refused_write_shows_the_real_state_and_the_reason(world: World) -> None:
    world.open()
    world.instance.profile_service = ("org.example.Gone", "/gone")
    world.act("set_profile", "performance")
    assert world.wait(lambda: world.popup_data.get("error") == "Could not change the power profile")
    assert world.row("Power_Profile")["profile"] == "balanced"  # type: ignore[index]


def test_with_no_bluez_owner_there_is_no_bluetooth_tile_and_no_call(tmp_path: Path) -> None:
    if not HAVE_DAEMON:
        pytest.skip("dbus-daemon is not installed")
    with fake_bus() as bus:
        w = World(bus, tmp_path, bluez_up=False)
        try:
            w.open()
            time.sleep(0.3)
            w.pump.drain()
            assert [r["name"] for r in w.popup_data["rows"]] == ["Wifi", "Power_Profile"]
            assert w.fakes.bluez.calls == []
        finally:
            w.rig.host.stop_all()
            w.service.stop()


def test_the_panel_watches_only_while_it_is_open(world: World) -> None:
    world.open()
    assert world.instance.panel_open and world.instance.watching
    world.act("close")
    assert not world.instance.panel_open and world.instance.watching == []
    world.fakes.profiles.set("ActiveProfile", "power-saver")
    time.sleep(0.3)
    world.pump.drain()
    assert world.instance.state.profile == "balanced"  # not followed while the panel is closed


def test_the_tiles_are_two_to_a_line_and_the_profile_row_has_a_line_of_its_own() -> None:
    def tile(n: str) -> dict[str, Any]:
        return {"kind": "tile", "name": n}

    rows = [tile("Wifi"), tile("Bluetooth"), {"kind": "profile", "name": "P"}, tile("Night")]
    lines = Q.lines_of(rows)
    assert [[r["name"] for r in line["items"]] for line in lines] == [
        ["Wifi", "Bluetooth"], ["P"], ["Night"],
    ]  # fmt: skip
    assert len({line["key"] for line in lines}) == 3


def test_the_outputs_list_opens_in_the_panel_and_only_a_listed_output_is_chosen(
    world: World,
) -> None:
    world.open()
    assert world.wait(lambda: any(s["name"] == "Volume" for s in world.popup_data["sliders"]))
    volume = next(s for s in world.popup_data["sliders"] if s["name"] == "Volume")
    assert volume["has_outputs"] and not volume["outputs_open"]
    world.act("show_outputs")
    volume = next(s for s in world.popup_data["sliders"] if s["name"] == "Volume")
    assert volume["outputs_open"] and [o["name"] for o in volume["outputs"]] == [
        "Speakers",
        "Headphones",
    ]
    assert [o["current"] for o in volume["outputs"]] == [True, False]
    world.act("set_output", "../nope")
    assert world.audio.outputs == []
    world.act("set_output", "b")
    assert world.audio.outputs == ["b"]
    volume = next(s for s in world.popup_data["sliders"] if s["name"] == "Volume")
    assert not volume["outputs_open"]
