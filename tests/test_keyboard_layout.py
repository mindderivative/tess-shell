"""The Keyboard Layout module (Keyboard Layout Module) against a fake ``org.kde.keyboard`` on a
private session bus (the real one is never touched)."""

from __future__ import annotations

import threading
import time
from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from tess_shell.module import Event
from tess_shell.modules import keyboard_layout as K
from tess_shell.services.bus import ServiceThread
from tess_shell.services.layer import Layer
from tests.fake_dbus import HAVE_DAEMON, FakeBus, FakeObject, FakeService, fake_bus
from tests.test_dbus_layer import Pump
from tests.test_module_host import Rig as HostRig

LAYOUTS = [("us", "", "English (US)"), ("de", "nodeadkeys", "German"), ("fr", "", "French")]


def test_params_and_the_label() -> None:
    K.check_params({"Case": "Lower"})
    with pytest.raises(ValueError):
        K.check_params({"Case": "Title"})
    us, de = LAYOUTS[0], LAYOUTS[1]
    assert (
        K.short_label(us, "Upper", False) == "US"
        and K.short_label(de, "Keep", True) == "de-nodeadkeys"
    )
    assert (
        K.short_label(de, "Lower", False) == "de"
        and K.short_label(de, "Upper", True) == "DE-NODEADKEYS"
    )
    assert K.parse_list([("us", "", "English"), ("x", "y"), 5, None]) == [("us", "", "English")]
    assert K.parse_list(None) == []
    long = "x" * 500
    assert K.parse_list([(long, long, long)]) == [("x" * 64,) * 3]


class FakeKeyboard:
    """``org.kde.keyboard`` at ``/Layouts``: the list, the active index and the calls (a call does
    not change the layout by itself: the test does, from another thread, as KWin would)."""

    def __init__(self, bus: FakeBus) -> None:
        self.service: FakeService = bus.service(K.KBD)
        self.layouts = list(LAYOUTS)
        self.index = 0
        self.calls: list[tuple[str, Any]] = []
        self.set_result = True
        self.obj: FakeObject = self.service.add(
            K.KBD_PATH, K.KBD_INTERFACE,
            methods={
                "getLayout": ([], "u", lambda: self.index),
                "getLayoutsList": ([], "a(sss)", lambda: [tuple(x) for x in self.layouts]),
                "setLayout": (["u"], "b", self.set_layout),
                "switchToNextLayout": ([], "", lambda: self.calls.append(("next", None))),
                "switchToPreviousLayout": ([], "", lambda: self.calls.append(("previous", None))),
            },
            signals={"layoutChanged": "u", "layoutListChanged": ""},
        )  # fmt: skip

    def set_layout(self, index: int) -> bool:
        self.calls.append(("set", index))
        return self.set_result

    def switch_to(self, index: int) -> None:
        """What KWin does: the layout changes, then the signal (from another thread)."""
        self.index = index

        def emit() -> None:
            try:
                self.obj.emit("layoutChanged", index)
            except Exception:
                pass

        threading.Timer(0.02, emit).start()


class World:
    def __init__(self, bus: FakeBus, tmp: Path) -> None:
        self.kbd = FakeKeyboard(bus)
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
            Path(K.__file__).parents[1] / "shipped/Keyboard_Layout/Keyboard_Layout_Module.py"
        ).read_text()
        self.loaded, findings = self.rig.load("Keyboard_Layout", code)
        assert self.loaded is not None and findings == [], findings
        self.instance: Any = self.loaded.instance

    def start(self, **params: Any) -> None:
        self.loaded.ctx.uses["Keyboard_Layout@u1"].params.update(params)  # type: ignore[union-attr]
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
        return dict(self.rig.store.values.get("Keyboard_Layout@u1", {}))

    def wait(self, predicate: Any, timeout: float = 5.0) -> bool:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if predicate(self.values()):
                return True
            time.sleep(0.02)
        return False

    def act(self, name: str, *args: Any) -> None:
        getattr(self.instance, name)(Event("click", "Keyboard_Layout@u1"), *args)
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


def test_with_no_service_the_module_is_hidden_and_then_appears(world: World) -> None:
    world.start()
    time.sleep(0.3)
    assert world.values().get("present") is False and world.kbd.calls == []
    world.kbd.service.up()
    assert world.wait(lambda v: v.get("present") is True)
    v = world.values()
    assert v["layout"] == "US" and v["name"] == "English (US)" and v["count"] == 3
    assert v["tooltip"] == "English (US)" and v["can_act"] is True


def test_a_press_calls_next_once_and_the_label_changes_only_with_the_signal(world: World) -> None:
    world.kbd.service.up()
    world.start()
    assert world.wait(lambda v: v.get("present") is True)
    world.act("activate")
    deadline = time.monotonic() + 3
    while time.monotonic() < deadline and not world.kbd.calls:
        time.sleep(0.02)
    assert world.kbd.calls == [("next", None)]
    time.sleep(0.2)
    assert world.values()["layout"] == "US"  # the call alone changed nothing
    world.kbd.switch_to(1)  # the compositor switches (a shortcut would do the same)
    assert world.wait(lambda v: v.get("layout") == "DE" and v.get("index") == 1)


def test_a_switch_made_by_a_shortcut_is_seen_without_any_call(world: World) -> None:
    world.kbd.service.up()
    world.start(Show_Variant=True, Case="Lower")
    assert world.wait(lambda v: v.get("present") is True)
    time.sleep(0.3)  # the match rule is on the bus
    for _ in range(4):
        world.kbd.switch_to(1)
        if world.wait(lambda v: v.get("layout") == "de-nodeadkeys", 1.0):
            break
    assert world.values()["layout"] == "de-nodeadkeys" and world.kbd.calls == []


def test_with_menu_the_list_marks_the_active_layout_and_choose_sets_that_index(
    world: World,
) -> None:
    world.kbd.service.up()
    world.start(Menu=True)
    assert world.wait(lambda v: v.get("present") is True)
    world.act("activate")
    rows = world.popup_data["layouts"]
    assert [r["name"] for r in rows] == ["English (US)", "German", "French"]
    assert [r["active"] for r in rows] == [True, False, False] and "active" in rows[0]["label"]
    assert world.kbd.calls == []  # a press only opened the list
    world.act("choose", 2)
    deadline = time.monotonic() + 3
    while time.monotonic() < deadline and not world.kbd.calls:
        time.sleep(0.02)
    assert world.kbd.calls == [("set", 2)]
    world.act("choose", 7)  # not in the list: never sent
    world.act("choose", "x")
    world.act("choose", True)
    time.sleep(0.3)
    assert world.kbd.calls == [("set", 2)]


def test_a_refused_set_layout_shows_the_error_and_says_so(world: World) -> None:
    world.kbd.service.up()
    world.start(Menu=True)
    assert world.wait(lambda v: v.get("present") is True)
    world.kbd.set_result = False
    world.act("choose", 1)
    assert world.wait(lambda v: v.get("error") == "Could not change the keyboard layout")
    assert world.said[-1] == ("Could not change the keyboard layout", "assertive")
    assert world.values()["layout"] == "US"


def test_one_layout_is_hidden_by_default_and_a_plain_label_without_an_action_otherwise(
    world: World,
) -> None:
    world.kbd.layouts = LAYOUTS[:1]
    world.kbd.service.up()
    world.start()
    time.sleep(0.4)
    assert world.wait(lambda v: v.get("count") == 1) and world.values()["present"] is False
    world.instance.params().update({"Hide_When_Single": False})
    world.instance.publish()
    assert world.wait(lambda v: v.get("present") is True) and world.values()["can_act"] is False
    world.act("activate")
    world.act("next")
    time.sleep(0.2)
    assert world.kbd.calls == []


def test_a_changed_list_is_read_again_and_a_bad_index_triggers_one_reread(world: World) -> None:
    world.kbd.service.up()
    world.start()
    assert world.wait(lambda v: v.get("present") is True)
    time.sleep(0.3)
    world.kbd.layouts = LAYOUTS[:2]
    for _ in range(4):
        world.kbd.obj.emit("layoutListChanged")
        if world.wait(lambda v: v.get("count") == 2, 1.0):
            break
    assert world.values()["count"] == 2
    world.instance.layout_changed(9)  # not in the list: one re-read, then an error if still bad
    world.kbd.index = 9
    assert world.wait(lambda v: bool(v.get("error")), 4)


def test_scroll_switches_next_or_previous_and_scroll_false_does_nothing(world: World) -> None:
    world.kbd.service.up()
    world.start()
    assert world.wait(lambda v: v.get("present") is True)
    world.act("scroll", 1)
    world.act("scroll", -1)
    deadline = time.monotonic() + 3
    while time.monotonic() < deadline and len(world.kbd.calls) < 2:
        time.sleep(0.02)
    assert world.kbd.calls == [("next", None), ("previous", None)]
    world.instance.params().update({"Scroll": False})
    world.act("scroll", 1)
    time.sleep(0.2)
    assert len(world.kbd.calls) == 2


def test_a_restart_of_the_service_reads_the_list_again_and_announce_says_a_change(
    world: World,
) -> None:
    world.kbd.service.up()
    world.start(Announce=True)
    assert world.wait(lambda v: v.get("present") is True)
    time.sleep(0.3)
    for _ in range(4):
        world.kbd.switch_to(2)
        if world.wait(lambda v: v.get("layout") == "FR", 1.0):
            break
    assert ("Keyboard layout French", "polite") in world.said
    world.kbd.service.down()
    assert world.wait(lambda v: v.get("present") is False)
    world.kbd.index = 1
    world.kbd.service.up()
    assert world.wait(lambda v: v.get("present") is True and v.get("layout") == "DE")


def test_after_stop_nothing_changes_and_a_failed_reread_can_be_tried_again(world: World) -> None:
    world.kbd.service.up()
    world.start(Menu=True)
    assert world.wait(lambda v: v.get("present") is True)
    world.act("open")
    assert world.popup_open
    world.instance.rereading = True  # a re-read that failed would leave this set
    world.instance.gone()
    assert world.instance.rereading is False  # the next bad index may try again
    world.kbd.service.down()
    world.kbd.service.up()
    assert world.wait(lambda v: v.get("present") is True)
    world.instance.stop()
    assert not world.popup_open and world.instance.layouts == [] and world.instance.owner is False
    world.instance.layout_changed(1)
    world.instance.call_failed()
    world.instance.read_done(list(LAYOUTS), 1)
    assert world.instance.layouts == [] and world.instance.error == ""


def test_no_call_is_made_while_nobody_owns_the_name(world: World) -> None:
    world.start()
    time.sleep(0.3)
    world.instance.layouts = list(LAYOUTS)  # as if a list were still held
    world.act("next")
    world.act("choose", 1)
    time.sleep(0.3)
    assert world.kbd.calls == []
