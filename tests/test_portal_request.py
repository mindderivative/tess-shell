"""``Bus.request``: a portal call that ends in a Request. The match for the ``Response`` is on the
bus before the call goes out, ``handle_token`` is added, and ``close_request`` ends a wait. A fake
portal on a private bus (the real one is never touched)."""

from __future__ import annotations

import threading
from collections.abc import Iterator
from typing import Any

import pytest
from dbus_fast import Variant

from tess_shell.services.bus import REQUEST_INTERFACE, Bus, ServiceThread
from tests.fake_dbus import HAVE_DAEMON, FakeBus, FakeObject, fake_bus

pytestmark = pytest.mark.skipif(not HAVE_DAEMON, reason="dbus-daemon is not installed")

PORTAL = "org.freedesktop.portal.Desktop"
PATH = "/org/freedesktop/portal/desktop"
SHOT = "org.freedesktop.portal.Screenshot"
TOKEN = "tess_test_1"


class World:
    def __init__(self, bus: FakeBus, answer: bool) -> None:
        self.service = ServiceThread(bus.address)
        self.service.start()
        self.bus: Bus = self.service.bus("session")
        unique = self.service.submit(self.bus.connection()).result(5).unique_name
        self.handle = Bus.request_path(unique or "", TOKEN)
        self.seen: list[dict[str, Any]] = []
        fake = bus.service(PORTAL)
        self.request: FakeObject = fake.add(
            self.handle,
            REQUEST_INTERFACE,
            methods={"Close": ([], "", self.close)},
            signals={"Response": "ua{sv}"},
        )
        self.answer = answer
        fake.add(PATH, SHOT, methods={"Screenshot": (["s", "a{sv}"], "o", self.screenshot)})
        fake.up()

    def respond(self, code: int, results: dict[str, Variant]) -> None:
        self.request.emit("Response", code, results)

    def screenshot(self, parent: str, options: dict[str, Variant]) -> str:
        self.seen.append({k: v.value for k, v in options.items()})
        if self.answer:  # right after the reply, as a portal that is quick
            threading.Timer(
                0.02, self.respond, (0, {"uri": Variant("s", "file:///tmp/x.png")})
            ).start()
        return self.handle

    def close(self) -> None:
        threading.Timer(0.02, self.respond, (1, {})).start()


@pytest.fixture
def quick() -> Iterator[World]:
    with fake_bus() as bus:
        w = World(bus, True)
        try:
            yield w
        finally:
            w.service.stop()


@pytest.fixture
def slow() -> Iterator[World]:
    with fake_bus() as bus:
        w = World(bus, False)
        try:
            yield w
        finally:
            w.service.stop()


def ask(w: World) -> Any:
    return w.service.submit(
        w.bus.request(
            PORTAL, PATH, SHOT, "Screenshot", [""], "s", {"interactive": ("b", True)}, TOKEN
        )
    )


def test_a_quick_response_is_not_lost_and_the_options_carry_the_token(quick: World) -> None:
    code, results = ask(quick).result(5)
    assert code == 0 and results == {"uri": "file:///tmp/x.png"}
    assert quick.seen == [{"interactive": True, "handle_token": TOKEN}]


def test_close_request_ends_a_wait_with_the_cancel_code(slow: World) -> None:
    future = ask(slow)
    deadline = threading.Event()
    deadline.wait(0.3)
    assert not future.done()
    slow.service.submit(slow.bus.close_request(PORTAL, TOKEN)).result(5)
    assert future.result(5) == (1, {})
    assert [name for name, _ in slow.request.calls] == ["Close"]
