"""The Brightness module's logind fallback: a fake backlight folder and a fake logind on a private
bus. Nothing reads ``/sys`` or changes the real brightness."""

from __future__ import annotations

import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from tess_shell.modules import brightness_logind as L
from tess_shell.modules.brightness import step_raw, target_raw
from tests.fake_dbus import HAVE_DAEMON, FakeBus, fake_bus
from tests.test_brightness import World
from tests.widgets_live import running

SESSION_PATH = "/org/freedesktop/login1/session/_31"


def device(root: Path, name: str, kind: str, raw: int = 40, maximum: int = 100) -> Path:
    folder = root / name
    folder.mkdir(parents=True)
    for file, value in (("type", kind), ("brightness", raw), ("max_brightness", maximum)):
        (folder / file).write_text(f"{value}\n")
    return folder


class FakeLogind:
    def __init__(self, bus: FakeBus, root: Path) -> None:
        self.root = root
        self.calls: list[tuple[str, str, int]] = []
        self.sessions = 0
        self.refuse = False
        self.service = bus.service(L.LOGIND)
        self.service.add(
            L.MANAGER_PATH, L.MANAGER,
            methods={"GetSessionByPID": (["u"], "o", self.session)},
        )  # fmt: skip
        self.service.add(
            SESSION_PATH, L.SESSION,
            methods={"SetBrightness": (["s", "s", "u"], "", self.set)},
        )  # fmt: skip

    def session(self, pid: int) -> str:
        self.sessions += 1
        return SESSION_PATH

    def set(self, subsystem: str, name: str, value: int) -> None:
        from dbus_fast import DBusError

        self.calls.append((subsystem, name, value))
        if self.refuse:
            raise DBusError("org.freedesktop.DBus.Error.AccessDenied", "no")
        (self.root / name / "brightness").write_text(f"{value}\n")


@pytest.fixture
def rig(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple[Any, ...]]:
    if not HAVE_DAEMON:
        pytest.skip("dbus-daemon is not installed")
    reads: list[Path] = []
    real = L.read_level

    def counted(folder: Path) -> Any:
        reads.append(folder)
        return real(folder)

    monkeypatch.setattr(L, "read_level", counted)
    with fake_bus() as bus:
        world = World(bus, tmp_path)
        logind = FakeLogind(bus, world.backlight)
        try:
            yield world, logind, reads
        finally:
            world.rig.host.stop_all()
            world.service.stop()


def settled(world: Any, predicate: Any) -> bool:
    return bool(world.wait(predicate))


def until(world: Any, predicate: Any) -> bool:
    return bool(world.wait(lambda _values: predicate()))


def test_the_device_order_and_the_floor(tmp_path: Path) -> None:
    device(tmp_path, "a_raw", "raw")
    assert L.pick_device(tmp_path) == tmp_path / "a_raw"
    device(tmp_path, "b_platform", "platform")
    device(tmp_path, "c_firmware", "firmware")
    assert L.pick_device(tmp_path) == tmp_path / "c_firmware"
    assert L.pick_device(tmp_path / "none") is None
    assert target_raw(0, 255, 5) == 13 and target_raw(120, 255, 5) == 255
    assert target_raw(0, 7, 5) == 1 and target_raw(0, 100, 0) == 0


def test_the_step_rule() -> None:
    assert step_raw(5, 10, -5, 5) == 4 and step_raw(5, 10, 5, 5) == 6
    assert step_raw(3, 7, 5, 5) == 4 and step_raw(6, 15, 5, 5) == 7
    assert step_raw(1, 10, -5, 5) is None and step_raw(0, 10, -5, 5) is None
    assert step_raw(10, 10, 5, 5) is None
    assert step_raw(2, 100, 5, 20) == 20  # up from below the floor: at least the floor
    assert step_raw(1, 10, -5, 0) == 0


def test_the_handle_goes_back_after_a_refused_set(rig: tuple[Any, ...]) -> None:
    world, logind, _reads = rig
    device(world.backlight, "panel", "firmware")
    logind.service.up()
    world.start()
    assert settled(world, lambda v: v.get("ready") is True)
    world.act("open")
    told: list[int] = []
    real = world.popup_update
    world.rig.host.popups.update_data = lambda name, data: (
        told.append(data["percent"]) or real(name, data)
    )
    logind.refuse = True
    world.act("set_percent", 60, True)
    assert until(world, lambda: told[-2:] == [60, 40])
    assert world.values()["percent"] == 40


def test_a_slider_follows_a_value_that_returns() -> None:
    """What the module relies on: told where the handle stands, then the real value, a slider
    that was moved by hand goes back."""
    driver = (
        "Module { Values { level { Type: number } } Slider { Name: Root, Value: <| level |> } }"
    )
    code = (
        "from tess_shell import Module\nclass Driver(Module):\n"
        "    def start(self):\n        self.ctx.send('level', 40)\n"
    )
    with running("Driver {}", driver=driver, driver_py=code) as w:
        root = w.of_use("Slider", "Root")
        root.focus()
        w.window.simulate("key_down", key="arrow_right")  # moved by hand; the value stays 40
        assert root.get("value") == 41
        w.send("level", 41)
        w.send("level", 40)
        assert root.get("value") == 40


def test_the_level_the_steps_and_no_events(rig: tuple[Any, ...]) -> None:
    world, logind, reads = rig
    folder = device(world.backlight, "panel", "firmware")
    logind.service.up()
    world.start()
    assert settled(world, lambda v: v.get("ready") is True)
    v = world.values()
    assert v["source"] == "LOGIND" and v["percent"] == 40 and logind.sessions == 1

    before = len(reads)
    (folder / "brightness").write_text("70\n")  # a hardware key: no signal
    time.sleep(1.0)
    assert world.values()["percent"] == 40 and len(reads) == before and logind.calls == []
    world.act("open")  # one read
    assert settled(world, lambda v: v["percent"] == 70) and len(reads) == before + 1

    (folder / "brightness").write_text("40\n")
    world.act("scroll", -1)  # the step starts from the level read now
    assert settled(world, lambda v: v["percent"] == 45)
    assert logind.calls == [("backlight", "panel", 45)]

    (folder / "brightness").write_text("5\n")
    world.act("scroll", 1)  # at the floor: nothing is sent
    assert settled(world, lambda v: v["percent"] == 5)
    time.sleep(0.3)
    assert len(logind.calls) == 1

    logind.refuse = True
    world.act("set_percent", 60, True)
    assert settled(world, lambda v: v["error"] == "Not allowed to change the brightness")
    assert world.values()["percent"] == 5
    assert world.said == [("Not allowed to change the brightness", "assertive")]


@pytest.mark.parametrize("missing", ["device", "maximum", "logind", "fallback"])
def test_it_stays_hidden(rig: tuple[Any, ...], missing: str) -> None:
    world, logind, _reads = rig
    if missing != "device":
        device(world.backlight, "panel", "raw", maximum=0 if missing == "maximum" else 100)
    if missing != "logind":
        logind.service.up()
    world.start(Fallback=missing != "fallback")
    assert until(world, lambda: world.instance.warned and world.instance.logind is None)
    assert world.values().get("ready") is False and logind.calls == []


def test_with_powerdevil_the_fallback_is_not_started(rig: tuple[Any, ...]) -> None:
    world, logind, reads = rig
    device(world.backlight, "panel", "firmware")
    logind.service.up()
    world.pd.service.up()
    world.start()
    assert settled(world, lambda v: v.get("ready") is True)
    world.act("open")
    world.act("scroll", -1)
    time.sleep(0.3)
    assert world.values()["source"] == "POWERDEVIL" and world.instance.logind is None
    assert reads == [] and logind.sessions == 0 and logind.calls == []
