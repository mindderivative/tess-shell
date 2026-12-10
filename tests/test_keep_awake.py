"""The Keep Awake module (Keep Awake Module) against a fake KWin ScreenSaver and powerdevil inhibit
on a private session bus (the real ones are never touched)."""

from __future__ import annotations

import asyncio
import threading
import time
from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from dbus_fast import DBusError

from tess_shell.module import Event
from tess_shell.modules import keep_awake as K
from tess_shell.services.bus import ServiceThread
from tess_shell.services.layer import Layer
from tests.fake_dbus import HAVE_DAEMON, FakeBus, FakeObject, FakeService, fake_bus
from tests.test_dbus_layer import Pump
from tests.test_module_host import Rig as HostRig


def test_params_are_checked_at_load() -> None:
    K.check_params({"Mode": "Both", "Duration": 60})
    for bad in ({"Mode": "All"}, {"Duration": 1441}, {"Duration": -1}, {"Duration": True}):
        with pytest.raises(ValueError):
            K.check_params(bad)


def test_the_remaining_time_is_text() -> None:
    assert K.remaining_text(59 * 60 + 12) == "59:12" and K.remaining_text(3600) == "1:00:00"
    assert K.remaining_text(-5) == "0:00"


class FakeInhibit:
    """KWin's ScreenSaver and powerdevil's inhibit: ``Inhibit`` hands out cookies (after ``delay``
    seconds when set), ``UnInhibit`` takes them back, ``HasInhibit`` says whether anybody holds
    sleep (``others`` is another application); ``calls`` records them."""

    def __init__(self, bus: FakeBus) -> None:
        self.screen: FakeService = bus.service(K.SCREEN)
        self.sleep: FakeService = bus.service(K.SLEEP)
        self.calls: list[tuple[str, str, Any]] = []
        self.fail_sleep = False
        self.delay = 0.0
        self.others = False
        self.holding: set[int] = set()
        self.next_cookie = 100
        self.screen_obj: FakeObject = self.screen.add(
            K.SCREEN_PATH, K.SCREEN,
            methods={
                "Inhibit": (["s", "s"], "u", self.inhibit_screen),
                "UnInhibit": (["u"], "", lambda c: self.calls.append(("screen", "UnInhibit", c))),
            },
        )  # fmt: skip
        self.sleep_obj: FakeObject = self.sleep.add(
            K.SLEEP_PATH, K.SLEEP,
            methods={
                "Inhibit": (["s", "s"], "u", self.inhibit_sleep),
                "UnInhibit": (["u"], "", self.uninhibit_sleep),
                "HasInhibit": ([], "b", lambda: self.others or bool(self.holding)),
            },
            signals={"HasInhibitChanged": "b"},
        )  # fmt: skip

    def changed(self) -> None:
        """What powerdevil does after the reply: the signal, from another thread."""

        def emit() -> None:
            try:
                self.sleep_obj.emit("HasInhibitChanged", self.others or bool(self.holding))
            except Exception:
                pass  # the test is over and the fake bus is gone

        threading.Timer(0.02, emit).start()

    async def inhibit_screen(self, app: str, reason: str) -> int:
        return await self.inhibit("screen", app, reason)

    async def inhibit_sleep(self, app: str, reason: str) -> int:
        return await self.inhibit("sleep", app, reason)

    async def inhibit(self, part: str, app: str, reason: str) -> int:
        if self.delay:
            await asyncio.sleep(self.delay)
        if part == "sleep" and self.fail_sleep:
            raise DBusError("org.freedesktop.DBus.Error.Failed", "no")
        self.next_cookie += 1
        self.calls.append((part, "Inhibit", (app, reason)))
        if part == "sleep":
            self.holding.add(self.next_cookie)
            self.changed()
        return self.next_cookie

    def uninhibit_sleep(self, cookie: int) -> None:
        self.calls.append(("sleep", "UnInhibit", cookie))
        self.holding.discard(cookie)
        self.changed()

    def inhibits(self) -> list[tuple[str, str, Any]]:
        return [c for c in self.calls if c[1] == "Inhibit"]

    def uninhibits(self) -> list[tuple[str, str, Any]]:
        return [c for c in self.calls if c[1] == "UnInhibit"]


class World:
    def __init__(self, bus: FakeBus, tmp: Path) -> None:
        self.fake = FakeInhibit(bus)
        self.service = ServiceThread(bus.address, bus.address)
        self.service.start()
        self.pump = Pump()
        self.layer = Layer(self.service, self.pump.call_soon)
        self.rig = HostRig(tmp)
        self.rig.host.dbus = self.layer
        self.rig.host.call_soon = self.pump.call_soon
        self.said: list[tuple[str, str]] = []
        self.rig.host.surfaces = SimpleNamespace(  # type: ignore[assignment]
            announce=lambda keys, text, politeness: self.said.append((text, politeness)) or True
        )
        code = (Path(K.__file__).parents[1] / "shipped/Keep_Awake/Keep_Awake_Module.py").read_text()
        self.loaded, findings = self.rig.load("Keep_Awake", code)
        assert self.loaded is not None and findings == [], findings
        self.instance: Any = self.loaded.instance

    def start(self, **params: Any) -> None:
        self.loaded.ctx.uses["Keep_Awake@u1"].params.update(params)  # type: ignore[union-attr]
        self.rig.host.start(self.loaded)  # type: ignore[arg-type]

    def values(self) -> dict[str, Any]:
        self.pump.drain()
        self.rig.store.flush()
        return dict(self.rig.store.values.get("Keep_Awake@u1", {}))

    def wait(self, predicate: Any, timeout: float = 5.0) -> bool:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if predicate(self.values()):
                return True
            time.sleep(0.02)
        return False

    def act(self, name: str) -> None:
        getattr(self.instance, name)(Event("click", "Keep_Awake@u1"))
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


def up(world: World, both: bool = True) -> None:
    world.fake.sleep.up()
    if both:
        world.fake.screen.up()


def test_with_no_interface_the_module_is_hidden_and_calls_nothing(world: World) -> None:
    world.start()
    time.sleep(0.3)
    assert world.values().get("present") is False
    world.act("toggle")
    time.sleep(0.2)
    assert world.fake.calls == [] and world.values()["active"] is False


def test_toggle_takes_one_cookie_per_part_and_gives_exactly_those_back(world: World) -> None:
    up(world)
    world.start()
    assert world.wait(lambda v: v.get("present") is True)
    assert world.values()["glyph"] == K.DEFAULT_OFF
    world.act("toggle")
    assert world.wait(lambda v: v.get("active") is True)
    assert sorted(c[0] for c in world.fake.inhibits()) == ["screen", "sleep"]
    assert world.fake.inhibits()[0][2] == (K.APPLICATION, K.REASON)
    v = world.values()
    assert v["partial"] is False and v["glyph"] == K.DEFAULT_ON and "on" in v["name"]
    world.act("toggle")
    assert world.wait(lambda v: v.get("active") is False)
    deadline = time.monotonic() + 3
    while time.monotonic() < deadline and len(world.fake.uninhibits()) < 2:
        time.sleep(0.02)
    given = {c[0]: c[2] for c in world.fake.uninhibits()}
    taken = {c[0]: 101 + i for i, c in enumerate(world.fake.inhibits())}
    assert given == taken  # each part got back the number its own Inhibit returned


def test_with_one_interface_missing_only_that_part_is_taken_and_it_is_partial(
    world: World,
) -> None:
    up(world, both=False)  # no ScreenSaver
    world.start()
    assert world.wait(lambda v: v.get("present") is True)
    world.act("on")
    assert world.wait(lambda v: v.get("active") is True)
    assert [c[0] for c in world.fake.inhibits()] == ["sleep"]
    assert world.values()["partial"] is True


def test_a_failed_second_inhibit_releases_the_first(world: World) -> None:
    up(world)
    world.fake.fail_sleep = True
    world.start()
    assert world.wait(lambda v: v.get("present") is True)
    world.act("on")
    deadline = time.monotonic() + 4
    while time.monotonic() < deadline and not world.said:
        world.pump.drain()
        time.sleep(0.02)
    assert world.values()["active"] is False and world.values()["error"]
    assert world.said and world.said[-1][1] == "assertive"
    assert [c[0] for c in world.fake.uninhibits()] == ["screen"]  # the first was given back


def test_a_timed_run_ends_by_itself_and_says_so_once(world: World) -> None:
    up(world)
    world.start(Duration=1, Announce=True)
    assert world.wait(lambda v: v.get("present") is True)
    now = [1000.0]
    world.instance.clock = lambda: now[0]
    world.act("on")
    assert world.wait(lambda v: v.get("active") is True)
    v = world.values()
    assert v["remaining"] == 60 and v["label"] == "1:00" and "1:00 left" in v["name"]
    now[0] += 30
    world.instance.on_second()
    assert world.values()["remaining"] == 30
    now[0] += 31
    world.instance.on_second()
    assert world.wait(lambda v: v.get("active") is False)
    assert [t for t, _ in world.said].count("Keep awake ended") == 1
    assert world.values()["remaining"] == 0 and world.instance.tick is None


def test_stop_gives_the_cookies_back(world: World) -> None:
    up(world)
    world.start()
    assert world.wait(lambda v: v.get("present") is True)
    world.act("on")
    assert world.wait(lambda v: v.get("active") is True)
    world.instance.stop()
    deadline = time.monotonic() + 3
    while time.monotonic() < deadline and len(world.fake.uninhibits()) < 2:
        time.sleep(0.02)
    assert len(world.fake.uninhibits()) == 2


def test_a_desktop_service_that_restarts_while_on_releases_with_one_error(world: World) -> None:
    up(world)
    world.start()
    assert world.wait(lambda v: v.get("present") is True)
    world.act("on")
    assert world.wait(lambda v: v.get("active") is True)
    world.fake.sleep.down()
    world.fake.screen.down()
    assert world.wait(lambda v: v.get("active") is False)
    assert world.values()["error"] == K.RELEASED
    assert [t for t, _ in world.said].count(K.RELEASED) == 1


def settle(world: World, predicate: Any, seconds: float = 4.0) -> bool:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        world.pump.drain()
        if predicate():
            return True
        time.sleep(0.02)
    return False


def test_others_is_the_desktops_answer_minus_our_own_cookie_and_is_read_at_start(
    world: World,
) -> None:
    world.fake.others = True  # another application already inhibits sleep
    up(world)
    world.start()
    assert world.wait(lambda v: v.get("others") is True)  # read at start, not only from the signal
    world.act("on")
    assert world.wait(lambda v: v.get("active") is True and v.get("others") is False)  # ours counts
    time.sleep(0.2)
    assert world.values()["others"] is False  # the signal our own inhibit caused changes nothing
    world.act("off")
    assert world.wait(lambda v: v.get("active") is False and v.get("others") is True)


def test_our_own_inhibit_alone_never_lights_the_dot_and_screen_mode_ignores_it(
    world: World,
) -> None:
    up(world)
    world.start()
    assert world.wait(lambda v: v.get("present") is True)
    world.act("on")
    assert world.wait(lambda v: v.get("active") is True)
    time.sleep(0.3)
    assert world.values()["others"] is False
    world.act("off")
    assert world.wait(lambda v: v.get("active") is False)
    time.sleep(0.3)
    assert world.values()["others"] is False


def test_screen_mode_does_not_show_what_others_do_to_sleep(world: World) -> None:
    world.fake.others = True
    up(world)
    world.start(Mode="Screen")
    assert world.wait(lambda v: v.get("present") is True)
    time.sleep(0.3)
    assert world.values()["others"] is False


def test_a_part_whose_owner_is_gone_is_never_called(world: World) -> None:
    up(world)
    world.start()
    assert world.wait(lambda v: v.get("present") is True)
    world.fake.screen.down()
    assert settle(world, lambda: K.SCREEN not in world.instance.owners)
    called: list[str] = []

    async def spy(*args: Any, **kwargs: Any) -> None:
        called.append("called")

    world.instance.proxies["Screen"].call = spy
    asyncio.run(world.instance.uninhibit("Screen", 5))
    assert called == []  # nothing is sent to a name nobody owns: it could start the service


def test_off_while_the_cookies_are_on_their_way_gives_them_back(world: World) -> None:
    up(world)
    world.fake.delay = 0.4
    world.start()
    assert world.wait(lambda v: v.get("present") is True)
    world.act("on")
    time.sleep(0.15)  # the first Inhibit is on its way
    world.act("toggle")  # a press while in flight cancels
    assert settle(
        world, lambda: len(world.fake.inhibits()) >= 1 and len(world.fake.uninhibits()) >= 1
    )
    time.sleep(1.0)
    assert world.values()["active"] is False
    assert len(world.fake.uninhibits()) == len(world.fake.inhibits())  # none is left held


def test_stop_while_the_cookies_are_on_their_way_gives_them_back(world: World) -> None:
    up(world)
    world.fake.delay = 0.4
    world.start()
    assert world.wait(lambda v: v.get("present") is True)
    world.act("on")
    time.sleep(0.15)  # the first Inhibit is on its way
    world.instance.stop()
    assert settle(
        world, lambda: len(world.fake.inhibits()) >= 1 and len(world.fake.uninhibits()) >= 1, 5
    )
    time.sleep(1.0)
    assert len(world.fake.uninhibits()) == len(world.fake.inhibits())


def test_a_service_that_goes_between_the_call_and_the_answer_leaves_nothing_held(
    world: World,
) -> None:
    up(world)
    world.fake.delay = 0.4
    world.start()
    assert world.wait(lambda v: v.get("present") is True)
    world.act("on")
    time.sleep(0.15)
    world.fake.screen.down()  # its answer is still on the way
    assert world.wait(lambda v: v.get("error") == K.RELEASED, 6)
    assert world.values()["active"] is False
    assert settle(world, lambda: [c[0] for c in world.fake.uninhibits()] == ["sleep"])  # the rest


def test_with_both_one_lost_part_ends_it_all_and_gives_the_other_back(world: World) -> None:
    up(world)
    world.start()
    assert world.wait(lambda v: v.get("present") is True)
    world.act("on")
    assert world.wait(lambda v: v.get("active") is True)
    world.fake.screen.down()
    assert world.wait(lambda v: v.get("active") is False)
    assert world.values()["error"] == K.RELEASED
    assert settle(world, lambda: [c[0] for c in world.fake.uninhibits()] == ["sleep"])


def test_uses_that_ask_for_different_things_are_told_once() -> None:
    mixin = K.KeepAwakeMixin()
    warnings: list[str] = []
    mixin.ctx = SimpleNamespace(
        uses={
            "a": SimpleNamespace(params={"Mode": "Both"}),
            "b": SimpleNamespace(params={"Mode": "Screen"}),
        },
        log=SimpleNamespace(warning=warnings.append),
    )
    mixin.check_shared()
    mixin.check_shared()
    assert len(warnings) == 1 and "shares one state" in warnings[0]
