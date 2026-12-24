"""The Brightness module (Brightness Module) against a fake PowerDevil on a private session bus (the
real brightness is never touched)."""

from __future__ import annotations

import threading
import time
from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from tess_shell.module import Event
from tess_shell.modules import brightness as B
from tess_shell.services.bus import ServiceThread
from tess_shell.services.layer import Layer
from tests.fake_dbus import HAVE_DAEMON, FakeBus, FakeObject, FakeService, fake_bus
from tests.test_dbus_layer import Pump
from tests.test_module_host import Rig as HostRig


def test_the_pure_parts() -> None:
    assert [B.percent_of(v, 100) for v in (0, 50, 100, 150, -5)] == [0, 50, 100, 100, 0]
    assert B.percent_of(5, 0) == 0
    assert [B.level_icon(p) for p in (0, 33, 34, 66, 67, 100)] == [
        "mdi:brightness-5", "mdi:brightness-5", "mdi:brightness-6", "mdi:brightness-6",
        "mdi:brightness-7", "mdi:brightness-7",
    ]  # fmt: skip
    assert B.target_raw(0, 1000, 5) == 50 and B.target_raw(120, 1000, 5) == 1000
    assert B.target_raw(40, 255, 5) == 102
    for bad in ({"Step": 0}, {"Step": 26}, {"Minimum": 51}, {"Minimum": -1}, {"Step": True}):
        with pytest.raises(ValueError):
            B.check_params(bad)
    B.check_params({"Step": 25, "Minimum": 0})


def test_the_glyph_names_exist_in_the_icon_set() -> None:
    import json

    from tess_shell import shipped

    path = Path(shipped.__path__[0]) / "Icons" / "mdi.json"
    icons = set(json.loads(path.read_text(encoding="utf-8"))["icons"])
    assert {B.level_icon(p).removeprefix("mdi:") for p in (0, 50, 100)} <= icons


class FakePowerDevil:
    """PowerDevil's brightness control: level and maximum, the calls, and the change signal (sent
    from another thread after a set, as PowerDevil does)."""

    def __init__(self, bus: FakeBus) -> None:
        self.service: FakeService = bus.service(B.SERVICE)
        self.level, self.maximum = 500, 1000
        self.calls: list[tuple[str, int]] = []
        self.fail = False
        self.obj: FakeObject = self.service.add(
            B.PATH, B.INTERFACE,
            methods={
                "brightness": ([], "i", lambda: self.level),
                "brightnessMax": ([], "i", lambda: self.maximum),
                "setBrightness": (["i"], "", lambda v: self.set("setBrightness", v)),
                "setBrightnessSilent": (["i"], "", lambda v: self.set("setBrightnessSilent", v)),
            },
            signals={"brightnessChanged": "i", "brightnessMaxChanged": "i"},
        )  # fmt: skip

    def set(self, method: str, value: int) -> None:
        from dbus_fast import DBusError

        self.calls.append((method, value))
        if self.fail:
            raise DBusError("org.freedesktop.DBus.Error.Failed", "no")
        self.level = value
        self.signal(value)

    def signal(self, value: int) -> None:
        def emit() -> None:
            try:
                self.obj.emit("brightnessChanged", value)
            except Exception:
                pass  # the test is over

        threading.Timer(0.02, emit).start()


class World:
    def __init__(self, bus: FakeBus, tmp: Path) -> None:
        self.pd = FakePowerDevil(bus)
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
        code = (Path(B.__file__).parents[1] / "shipped/Brightness/Brightness_Module.py").read_text()
        self.loaded, findings = self.rig.load("Brightness", code)
        assert self.loaded is not None and findings == [], findings
        self.instance: Any = self.loaded.instance
        self.backlight = tmp / "backlight"  # never the machine's own /sys/class/backlight
        self.instance.backlight_root = self.backlight

    def start(self, **params: Any) -> None:
        self.loaded.ctx.uses["Brightness@u1"].params.update(params)  # type: ignore[union-attr]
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
        return dict(self.rig.store.values.get("Brightness@u1", {}))

    def wait(self, predicate: Any, timeout: float = 5.0) -> bool:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if predicate(self.values()):
                return True
            time.sleep(0.02)
        return False

    def act(self, name: str, *args: Any) -> None:
        getattr(self.instance, name)(Event("click", "Brightness@u1"), *args)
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


def wait_calls(world: World, n: int) -> bool:
    deadline = time.monotonic() + 3
    while time.monotonic() < deadline and len(world.pd.calls) < n:
        world.pump.drain()
        time.sleep(0.02)
    return len(world.pd.calls) >= n


def test_without_powerdevil_the_module_is_hidden_with_one_warning_and_then_appears(
    world: World,
) -> None:
    world.start()
    time.sleep(0.3)
    assert world.values().get("ready") is False and world.pd.calls == []
    world.pd.service.up()
    assert world.wait(lambda v: v.get("ready") is True)
    v = world.values()
    assert (
        v["percent"] == 50 and v["icon"] == "mdi:brightness-6" and v["label"] == "Brightness, 50 %"
    )


def test_the_signal_updates_the_level_and_the_percent_shows_only_when_asked(world: World) -> None:
    world.pd.service.up()
    world.start(Show_Percent=True)
    assert world.wait(lambda v: v.get("readout") == "50 %")
    time.sleep(0.3)
    for _ in range(4):
        world.pd.level = 900
        world.pd.signal(900)
        if world.wait(lambda v: v.get("percent") == 90, 1.0):
            break
    v = world.values()
    assert v["percent"] == 90 and v["icon"] == "mdi:brightness-7" and v["readout"] == "90 %"


def test_a_scroll_steps_with_set_brightness_silent_and_never_below_minimum(world: World) -> None:
    world.pd.service.up()
    world.start(Step=10, Minimum=20)
    assert world.wait(lambda v: v.get("ready") is True)
    world.act("scroll", -1)  # the wheel up: brighter
    assert wait_calls(world, 1) and world.pd.calls == [("setBrightnessSilent", 600)]
    assert world.wait(lambda v: v.get("percent") == 60)
    for _ in range(6):  # the wheel down, far below the floor
        world.act("scroll", 1)
        time.sleep(0.1)
        world.pump.drain()  # the signal of the last set reaches the module
    assert wait_calls(world, 5)
    time.sleep(0.2)
    # 600 down to the floor (20 % of 1000) in four sets; at the floor nothing more is sent
    assert [v for _, v in world.pd.calls] == [600, 500, 400, 300, 200]


def test_silent_false_uses_set_brightness_and_the_shown_level_waits_for_the_signal(
    world: World,
) -> None:
    world.pd.service.up()
    world.start(Silent=False)
    assert world.wait(lambda v: v.get("ready") is True)
    world.act("set_percent", 70, True)
    assert wait_calls(world, 1) and world.pd.calls == [("setBrightness", 700)]
    assert world.wait(lambda v: v.get("percent") == 70)


def test_a_drag_sets_at_most_every_50_ms_and_the_release_always_sets(world: World) -> None:
    world.pd.service.up()
    world.start()
    assert world.wait(lambda v: v.get("ready") is True)
    now = [100.0]
    world.instance.clock = lambda: now[0]
    for n in (51, 52, 53, 54):  # four moves inside 50 ms: one set
        world.act("set_percent", n, False)
        now[0] += 0.01
    assert wait_calls(world, 1)
    time.sleep(0.2)
    assert len(world.pd.calls) == 1
    world.act("set_percent", 60, True)  # the release: always
    assert wait_calls(world, 2) and world.pd.calls[-1] == ("setBrightnessSilent", 600)
    now[0] += 0.06
    world.act("set_percent", 61, False)  # 50 ms passed: allowed again
    assert wait_calls(world, 3)


def test_a_failed_set_says_so_assertively_and_keeps_the_real_level(world: World) -> None:
    world.pd.service.up()
    world.start()
    assert world.wait(lambda v: v.get("ready") is True)
    world.pd.fail = True
    world.act("step", 1)
    assert world.wait(lambda v: v.get("error") == "Could not change the brightness")
    assert world.said[-1] == ("Could not change the brightness", "assertive")
    assert world.values()["percent"] == 50


def test_the_popup_opens_with_the_slider_and_a_slider_false_does_not(world: World) -> None:
    world.pd.service.up()
    world.start()
    assert world.wait(lambda v: v.get("ready") is True)
    world.act("open")
    assert world.popup_open and world.popup_data["percent"] == 50 and world.popup_data["step"] == 5
    world.act("close")
    assert not world.popup_open
    world.instance.params().update({"Slider": False})
    world.act("open")
    assert not world.popup_open


def test_announce_says_the_level_but_at_most_once_a_second(world: World) -> None:
    world.pd.service.up()
    world.start(Announce=True)
    assert world.wait(lambda v: v.get("ready") is True)
    now = [10.0]
    world.instance.clock = lambda: now[0]
    world.instance.changed(600)
    world.instance.changed(700)  # inside a second: not said
    now[0] += 1.1
    world.instance.changed(800)
    world.pump.drain()
    assert world.said == [("Brightness 60 percent", "polite"), ("Brightness 80 percent", "polite")]


def test_a_non_finite_percent_is_never_sent_and_an_older_read_does_not_replace_a_newer_level(
    world: World,
) -> None:
    world.pd.service.up()
    world.start()
    assert world.wait(lambda v: v.get("ready") is True)
    for bad in (float("nan"), float("inf"), float("-inf")):
        world.act("set_percent", bad, True)
        world.act("step", bad)
        world.act("scroll", bad)
    time.sleep(0.3)
    assert world.pd.calls == []
    seen = world.instance.seen
    world.instance.changed(800)  # PowerDevil reported a newer level while a read was on its way
    world.instance.read_done(1000, 100, seen)  # the older read arrives late
    assert world.instance.raw == 800


def test_no_call_is_made_after_the_service_left_or_the_module_stopped(world: World) -> None:
    world.pd.service.up()
    world.start()
    assert world.wait(lambda v: v.get("ready") is True)
    world.instance.owner = False  # as after on_service_lost
    world.act("step", 1)
    time.sleep(0.2)
    assert world.pd.calls == []
    world.instance.stop()
    world.instance.gone_once()
    world.instance.read_done(1000, 100)
    assert world.instance.proxy is None


def test_an_unknown_maximum_sends_nothing_and_stop_changes_nothing(world: World) -> None:
    world.pd.maximum = 0
    world.pd.service.up()
    world.start()
    time.sleep(0.5)
    world.act("step", 1)
    time.sleep(0.2)
    assert world.pd.calls == [] and world.values().get("ready") is False
