"""The Notification Mirror: the list and its rules, the read-only monitor on a private bus (it sees
the notification traffic and nothing else, and follows the server when it restarts), and the module
on a headless Bar with a stub bus. Nothing here touches the real session bus."""

from __future__ import annotations

import asyncio
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

import pytest
from dbus_fast import Message, Variant
from dbus_fast.aio import MessageBus

from tess_shell.modules import notification_mirror as N
from tess_shell.services import notification_monitor as NM
from tess_shell.services.notification_monitor import Notify
from tests.fake_dbus import HAVE_DAEMON, FakeBus, fake_bus, wait_for
from tests.launcher_rig import Loop
from tests.test_power_menu import StubPort, acts
from tests.widgets_live import running

# -- the text --


def test_a_body_is_shown_as_plain_text_never_as_markup_or_a_picture() -> None:
    assert N.safe_text("Hello <b>bold</b> &amp; <i>more</i>") == "Hello bold & more"
    assert N.safe_text('<img src="file:///etc/passwd"/>caption') == "caption"
    assert N.safe_text("one<br>two<br/>three") == "one\ntwo\nthree"
    assert N.safe_text('<a href="https://x.example">link</a>') == "link"
    assert N.safe_text("bell\x07 and\x00null") == "bell andnull"
    assert len(N.safe_text("x" * 5000)) == N.MAX_TEXT


# -- the list --


def call(app: str = "App", summary: str = "S", body: str = "B", **more: Any) -> Notify:
    fields: dict[str, Any] = {
        "sender": ":1.9",
        "serial": 1,
        "app": app,
        "replaces_id": 0,
        "icon": "",
        "summary": summary,
        "body": body,
        "actions": (),
        "urgency": 1,
        "expire_ms": -1,
    }
    fields.update(more)
    return Notify(**fields)


def test_a_notification_is_listed_unread_and_its_id_comes_from_the_method_return() -> None:
    mirror = N.Mirror(clock=lambda: 0.0)
    entry = mirror.on_notify(call(summary="Hi", urgency=2))
    assert entry is not None and entry.id is None and entry.urgency == "CRITICAL"
    assert mirror.unread() == 1 and mirror.values()["tooltip"] == "1 unread"
    assert mirror.on_return(":1.9", 1, 42) and entry.id == 42
    assert not mirror.on_return(":1.9", 1, 43)  # answered once
    assert not mirror.on_return(":1.8", 5, 7)  # not an entry of ours


def test_a_call_that_replaces_another_updates_it_in_place_and_makes_it_unread_again() -> None:
    mirror = N.Mirror()
    first = mirror.on_notify(call(summary="Downloading 10%"))
    assert first is not None
    mirror.on_return(":1.9", 1, 7)
    mirror.mark_read()
    mirror.on_notify(call(summary="Downloading 90%", replaces_id=7, serial=2))
    assert len(mirror.entries) == 1 and mirror.entries[0].summary == "Downloading 90%"
    assert mirror.unread() == 1


def test_a_close_marks_the_entry_with_the_reason_and_keeps_it() -> None:
    mirror = N.Mirror()
    entry = mirror.on_notify(call())
    assert entry is not None
    mirror.on_return(":1.9", 1, 3)
    assert mirror.on_closed(3, 2) and entry.closed == "dismissed"
    assert mirror.values()["entries"][0]["name"] == "App: S, dismissed"
    assert not mirror.on_closed(99, 1)


def test_opening_the_list_reads_everything_and_dismiss_and_clear_change_only_the_list() -> None:
    mirror = N.Mirror()
    for n in range(3):
        mirror.on_notify(call(summary=str(n), serial=n + 1))
        mirror.on_return(":1.9", n + 1, 10 + n)
    assert mirror.unread() == 3 and mirror.mark_read() and mirror.unread() == 0
    assert mirror.values()["count_text"] == ""
    newest = mirror.entries[0]
    assert mirror.dismiss(newest.key) == newest.id and len(mirror.entries) == 2
    assert mirror.dismiss(12345) is None
    mirror.clear()
    assert mirror.entries == [] and mirror.values()["tooltip"] == "No notifications"


def test_the_list_is_bounded_ignored_apps_are_left_out_and_a_body_can_stay_unstored() -> None:
    mirror = N.Mirror(max_entries=2, show_body=False, ignore=N.names_of("Noisy, Other"))
    for n in range(4):
        mirror.on_notify(call(summary=str(n), body="secret"))
    assert [e.summary for e in mirror.entries] == ["3", "2"]
    assert all(e.body == "" for e in mirror.entries)
    assert mirror.on_notify(call(app="Noisy")) is None and mirror.unread() == 2
    assert mirror.on_notify(call(app="noisy")) is not None  # matched exactly, case sensitive


# -- the monitor, on a private bus --

needs_daemon = pytest.mark.skipif(not HAVE_DAEMON, reason="dbus-daemon is not installed")


class Seen:
    def __init__(self) -> None:
        self.notified: list[Notify] = []
        self.returned: list[tuple[str, int, int]] = []
        self.closed: list[tuple[int, int]] = []
        self.states: list[bool] = []


@contextmanager
def server(bus: FakeBus) -> Iterator[Any]:
    """A fake notification server (what plasmashell is) with the standard interface."""
    service = bus.service(NM.NAME)
    counter = {"id": 100}

    def notify(*args: Any) -> int:
        counter["id"] += 1
        return counter["id"]

    service.add(
        NM.PATH,
        NM.NAME,
        methods={
            "Notify": (["s", "u", "s", "s", "s", "as", "a{sv}", "i"], "u", notify),
            "GetServerInformation": ([], "ssss", lambda: ["Fake", "Test", "1", "1.2"]),
            "CloseNotification": (["u"], "", lambda i: None),
        },
        signals={"NotificationClosed": "uu"},
    )
    service.up()
    yield service


def send(bus: FakeBus, member: str, signature: str, body: list[Any]) -> tuple[str, Any]:
    """A client of the server: one call on a connection of its own (its name, the reply)."""

    async def go() -> tuple[str, Any]:
        client = await MessageBus(bus_address=bus.address).connect()
        try:
            reply = await client.call(
                Message(
                    destination=NM.NAME,
                    path=NM.PATH,
                    interface=NM.NAME,
                    member=member,
                    signature=signature,
                    body=body,
                )
            )
            return str(client.unique_name), reply
        finally:
            client.disconnect()

    return bus.thread.run(go())


def notify_args(app: str = "notify-send", summary: str = "A", urgency: int = 1) -> list[Any]:
    return [app, 0, "", summary, "B", [], {"urgency": Variant("y", urgency)}, -1]


def monitor_of(bus: FakeBus, seen: Seen) -> NM.NotificationMonitor:
    monitor = NM.NotificationMonitor(
        seen.notified.append,
        lambda dest, serial, id: seen.returned.append((dest, serial, id)),
        lambda id, reason: seen.closed.append((id, reason)),
        seen.states.append,
        address=bus.address,
    )
    bus.thread.run(monitor.start())
    return monitor


@needs_daemon
def test_the_monitor_sees_a_notification_its_id_and_its_close_and_nothing_else() -> None:
    with fake_bus() as bus, server(bus) as service:
        seen = Seen()
        monitor = monitor_of(bus, seen)
        try:
            assert wait_for(lambda: seen.states == [True])
            # only the notification traffic is named: the server's returns, never everyone's
            assert len(monitor.rules) == 3 and all(
                "Notifications" in r or "sender=" in r for r in monitor.rules
            )
            name, reply = send(
                bus, "Notify", "susssasa{sv}i", notify_args(summary="Hello", urgency=2)
            )
            assert reply is not None and wait_for(lambda: len(seen.returned) == 1)
            (got,) = seen.notified
            assert (got.app, got.summary, got.body, got.urgency) == ("notify-send", "Hello", "B", 2)
            (dest, serial, id) = seen.returned[0]
            assert dest == name and serial == got.serial and id == reply.body[0]
            service.objects[0].emit("NotificationClosed", id, 2)
            assert wait_for(lambda: seen.closed == [(id, 2)])
            # other traffic of the same server, and of anyone else, is not delivered
            send(bus, "GetServerInformation", "", [])
            send(bus, "CloseNotification", "u", [id])
            asyncio.run(asyncio.sleep(0.05))
            assert len(seen.notified) == 1 and len(seen.returned) == 1 and len(seen.closed) == 1
        finally:
            monitor.stop()


@needs_daemon
def test_a_monitor_with_no_server_does_not_start_and_never_opens_an_unrestricted_one() -> None:
    with fake_bus() as bus:
        seen = Seen()
        monitor = monitor_of(bus, seen)
        try:
            assert seen.states == [False] and monitor.rules == []
        finally:
            monitor.stop()


@needs_daemon
def test_the_monitor_follows_the_server_when_it_restarts() -> None:
    with fake_bus() as bus, server(bus) as service:
        seen = Seen()
        monitor = monitor_of(bus, seen)
        try:
            assert wait_for(lambda: seen.states == [True])
            first = list(monitor.rules)
            service.restart()  # a new connection: a new unique name
            assert wait_for(lambda: monitor.rules and monitor.rules != first, 5.0)
            send(bus, "Notify", "susssasa{sv}i", notify_args(summary="After"))
            assert wait_for(lambda: [n.summary for n in seen.notified] == ["After"])
        finally:
            monitor.stop()


def test_a_malformed_notify_is_not_a_notification() -> None:
    message = Message(
        destination=NM.NAME, path=NM.PATH, interface=NM.NAME, member="Notify",
        signature="s", body=["x"],
    )  # fmt: skip
    assert NM.parse_notify(message) is None
    rules = NM.match_rules(":1.5")
    assert all(":1.5" in r or "Notify" in r for r in rules) and len(rules) == 3


# -- the module --

LOOP = Loop()


def settle(w: Any) -> None:
    for _ in range(5):
        LOOP.drain()
        w.flush()
        w.advance(16)


class FakeMonitor:
    """What the module starts instead of the real monitor: it keeps the callbacks."""

    last: FakeMonitor | None = None

    def __init__(self, on_notify: Any, on_return: Any, on_closed: Any, on_state: Any) -> None:
        self.on_notify, self.on_return, self.on_closed, self.on_state = (
            on_notify, on_return, on_closed, on_state,
        )  # fmt: skip
        self.stopped = False
        FakeMonitor.last = self

    async def start(self) -> None:
        self.on_state(True)

    def stop(self) -> None:
        self.stopped = True


@contextmanager
def mirror_module(monkeypatch: pytest.MonkeyPatch, params: str = "") -> Iterator[Any]:
    monkeypatch.setattr(NM, "NotificationMonitor", FakeMonitor)
    port = StubPort({})
    with running(f"Notification_Mirror {{ {params} }}", dbus=port, call_soon=LOOP.call_soon) as w:
        w.port = port
        settle(w)
        yield w


def values(w: Any) -> dict[str, Any]:
    (key,) = [u for u in w.uses if u.startswith("Notification_Mirror@")]
    return dict(w.store.values.get(key, {}))


def test_the_button_counts_unread_opens_the_list_and_reading_it_clears_the_count(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    with mirror_module(monkeypatch) as w:
        monitor = FakeMonitor.last
        assert monitor is not None and values(w)["active"] is True
        monitor.on_notify(call(app="mail", summary="New message"))
        monitor.on_return(":1.9", 1, 5)
        settle(w)
        assert values(w)["count_text"] == "1" and values(w)["tooltip"] == "1 unread"
        (button,) = [n for k, n in w.view.nodes.items() if k.endswith("Open/Root")][:1]
        w.window.simulate("click", node=button)
        settle(w)
        op = w.manager.popups.current
        assert op is not None and op.plan.popup.name == "Notification_Mirror_Popup", w.log()[-1500:]
        texts = [str(n.get("text")) for n in op.view.nodes.values() if n.get("kind") == "text"]
        assert "New message" in texts
        assert values(w)["count_text"] == ""  # opening it read everything
        w.host.stop_all()
        assert monitor.stopped


def test_dismiss_closes_it_on_the_server_once_and_clear_calls_nothing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    with mirror_module(monkeypatch) as w:
        monitor = FakeMonitor.last
        assert monitor is not None
        for n in range(2):
            monitor.on_notify(call(summary=str(n), serial=n + 1))
            monitor.on_return(":1.9", n + 1, 20 + n)
        settle(w)
        loaded = w.host.loaded["Notification_Mirror"]
        instance = loaded.instance
        (use,) = list(loaded.ctx.uses.values())
        from tess_shell.module import Event

        newest = instance.mirror.entries[0]
        instance.dismiss(Event("click", use.key), newest.key)
        settle(w)
        assert [(m, a) for _, m, a in w.port.calls if m == "CloseNotification"] == [
            ("CloseNotification", [21])
        ]
        instance.clear(Event("click", use.key))
        settle(w)
        assert values(w)["tooltip"] == "No notifications"
        assert [m for _, m, _ in w.port.calls if m == "CloseNotification"] == ["CloseNotification"]
        assert acts(w) == [("CloseNotification", [21])]
        w.host.stop_all()


def test_an_announcement_is_made_only_while_plasma_shows_no_popups(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    with mirror_module(monkeypatch) as w:
        monitor = FakeMonitor.last
        assert monitor is not None
        ctx = w.host.loaded["Notification_Mirror"].ctx
        said: list[tuple[str, str]] = []
        ctx.announce = lambda text, politeness="polite", use=None: said.append((text, politeness))
        monitor.on_notify(call(app="a", summary="quiet"))
        settle(w)
        assert said == []  # Plasma shows it itself
        w.host.loaded["Notification_Mirror"].instance.inhibit(True)
        monitor.on_notify(call(app="b", summary="hidden", urgency=2, serial=2))
        settle(w)
        assert said == [("b: hidden", "assertive")]
        assert "not showing popups" in values(w)["tooltip"]
        w.host.stop_all()


def test_a_refused_monitor_leaves_the_button_saying_so(monkeypatch: pytest.MonkeyPatch) -> None:
    with mirror_module(monkeypatch) as w:
        monitor = FakeMonitor.last
        assert monitor is not None
        monitor.on_state(False)
        settle(w)
        assert values(w)["active"] is False
        assert values(w)["tooltip"] == "Notifications are not available"
        w.host.stop_all()
