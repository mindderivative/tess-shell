"""A read-only monitor of the desktop's notifications (Notification Mirror Module).

The shell does not own ``org.freedesktop.Notifications`` (ADR-0026): plasmashell does. This opens
a dedicated session-bus connection, makes it a monitor (``org.freedesktop.DBus.Monitoring``) with
match rules that name only the notification traffic, and reads what it sees. A monitor cannot
send, and sees only what its rules match: the ``Notify`` calls to the notification server, the
method returns FROM the server (to learn each notification's id) and its ``NotificationClosed``
signals. If the daemon refuses, or there is no server to name in the rules, the monitor does not
start: it never opens an unrestricted one.

A second, ordinary connection watches the owner of the name: the rules name the server's unique
name (a monitor cannot change them), so when the server restarts the monitor is made again.
Everything runs on the coroutine loop of the service thread; the callbacks are called there.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from dbus_fast import BusType, Message, MessageType
from dbus_fast.aio import MessageBus
from loguru import logger

NAME = "org.freedesktop.Notifications"
NOTIFICATIONS_NAME = NAME
PATH = "/org/freedesktop/Notifications"
DBUS = "org.freedesktop.DBus"


@dataclass(frozen=True, slots=True)
class Notify:
    """One ``Notify`` call as the server received it."""

    sender: str  # the unique name of the application's connection
    serial: int  # the call's serial: its method return answers it
    app: str
    replaces_id: int
    icon: str
    summary: str
    body: str
    actions: tuple[str, ...]
    urgency: int  # the ``urgency`` hint: 0 low, 1 normal, 2 critical (1 when absent)
    expire_ms: int


def match_rules(owner: str) -> list[str]:
    """The rules a monitor is given for the server whose unique name is ``owner``: the ``Notify``
    calls, the server's method returns and its ``NotificationClosed`` signals, nothing else."""
    return [
        f"type='method_call',destination='{NAME}',interface='{NAME}',member='Notify'",
        f"type='method_return',sender='{owner}'",
        f"type='signal',sender='{owner}',interface='{NAME}',member='NotificationClosed'",
    ]


def parse_notify(message: Message) -> Notify | None:
    """A ``Notify`` call, or ``None`` when it is not well formed (the caller logs it once)."""
    body = message.body
    if message.signature != "susssasa{sv}i" or len(body) != 8:
        return None
    app, replaces, icon, summary, text, actions, hints, expire = body
    urgency = hints.get("urgency")
    level = getattr(urgency, "value", urgency)
    return Notify(
        message.sender or "",
        message.serial,
        str(app),
        int(replaces),
        str(icon),
        str(summary),
        str(text),
        tuple(str(a) for a in actions),
        int(level) if isinstance(level, int) and 0 <= level <= 2 else 1,
        int(expire),
    )


class NotificationMonitor:
    """``on_notify(Notify)``, ``on_return(destination, reply_serial, id)``,
    ``on_closed(id, reason)`` and ``on_state(running)``: called on the monitor's own loop."""

    def __init__(
        self,
        on_notify: Callable[[Notify], None],
        on_return: Callable[[str, int, int], None],
        on_closed: Callable[[int, int], None],
        on_state: Callable[[bool], None],
        address: str | None = None,
    ) -> None:
        self._on_notify = on_notify
        self._on_return = on_return
        self._on_closed = on_closed
        self._on_state = on_state
        self._address = address
        self._control: MessageBus | None = None
        self._monitor: MessageBus | None = None
        self._owner = ""
        self._stopped = False
        self._seen: dict[str, int] = {}  # the malformed Notify calls, once per application
        self.rules: list[str] = []  # the rules the running monitor holds (for the tests)

    def _bus(self) -> MessageBus:
        if self._address:
            return MessageBus(bus_address=self._address)
        return MessageBus(bus_type=BusType.SESSION)

    # -- start and stop --------------------------------------------------------------------------

    async def start(self) -> None:
        """Connect, find the server and become a monitor of its traffic; stays up until stopped.
        Whatever fails is logged once and leaves the monitor off (``on_state(False)``)."""
        self._stopped = False
        try:
            control = await self._bus().connect()
            self._control = control
            await self._call(
                control,
                "AddMatch",
                "s",
                [
                    f"type='signal',sender='{DBUS}',interface='{DBUS}',member='NameOwnerChanged',"
                    f"arg0='{NAME}'"
                ],
            )
            control.add_message_handler(self._on_control)
            owner = await self._owner_of(control)
            if owner:
                await self._become_monitor(owner)
            else:
                logger.info("notifications: no server owns the name yet; the monitor waits")
                self._on_state(False)
        except Exception as exc:
            logger.warning(f"notifications: the monitor could not start ({exc})")
            self._on_state(False)

    def stop(self) -> None:
        self._stopped = True
        for bus in (self._monitor, self._control):
            if bus is not None:
                try:
                    bus.disconnect()
                except Exception:
                    pass
        self._monitor = self._control = None
        self.rules = []

    # -- the control connection ------------------------------------------------------------------

    async def _call(self, bus: MessageBus, member: str, signature: str, body: list[Any]) -> Any:
        reply = await bus.call(
            Message(
                destination=DBUS,
                path="/org/freedesktop/DBus",
                interface=DBUS,
                member=member,
                signature=signature,
                body=body,
            )
        )
        if reply is None or reply.message_type != MessageType.METHOD_RETURN:
            raise RuntimeError(f"{member} was refused: {getattr(reply, 'body', '')}")
        return reply.body

    async def _owner_of(self, bus: MessageBus) -> str:
        try:
            (owner,) = await self._call(bus, "GetNameOwner", "s", [NAME])
        except Exception:
            return ""
        return str(owner)

    def _on_control(self, message: Message) -> bool:
        """The owner of the notification name changed: the monitor's rules name the old one, so it
        is made again (or left off when nobody owns the name now)."""
        if message.member == "NameOwnerChanged" and message.body and message.body[0] == NAME:
            new = str(message.body[2])
            asyncio.ensure_future(self._owner_changed(new))
        return False

    async def _owner_changed(self, new: str) -> None:
        if self._stopped or new == self._owner:
            return
        self._drop_monitor()
        if new:
            try:
                await self._become_monitor(new)
            except Exception as exc:
                logger.warning(f"notifications: the monitor could not restart ({exc})")
                self._on_state(False)
        else:
            self._on_state(False)

    # -- the monitor -----------------------------------------------------------------------------

    def _drop_monitor(self) -> None:
        if self._monitor is not None:
            try:
                self._monitor.disconnect()
            except Exception:
                pass
        self._monitor = None
        self.rules = []

    async def _become_monitor(self, owner: str) -> None:
        bus = await self._bus().connect()
        rules = match_rules(owner)
        try:
            reply = await bus.call(
                Message(
                    destination=DBUS,
                    path="/org/freedesktop/DBus",
                    interface="org.freedesktop.DBus.Monitoring",
                    member="BecomeMonitor",
                    signature="asu",
                    body=[rules, 0],
                )
            )
            if reply is None or reply.message_type != MessageType.METHOD_RETURN:
                raise RuntimeError(f"BecomeMonitor was refused: {getattr(reply, 'body', '')}")
        except Exception:
            bus.disconnect()
            raise
        bus.add_message_handler(self._on_message)
        self._monitor = bus
        self._owner = owner
        self.rules = rules
        logger.info("notifications: the monitor is running")
        self._on_state(True)

    def _on_message(self, message: Message) -> bool:
        try:
            self._handle(message)
        except Exception:
            logger.opt(exception=True).warning("notifications: a message could not be read")
        # a monitor must not send: a truthy result means handled, so no error reply is made
        return message.message_type == MessageType.METHOD_CALL

    def _handle(self, message: Message) -> None:
        if message.message_type == MessageType.METHOD_CALL and message.member == "Notify":
            found = parse_notify(message)
            if found is None:
                sender = message.sender or "?"
                if sender not in self._seen:
                    self._seen[sender] = 1
                    logger.warning(f"notifications: a malformed Notify from {sender}; ignored")
                return
            self._on_notify(found)
        elif message.message_type == MessageType.METHOD_RETURN:
            if (
                message.signature == "u"
                and message.body
                and message.reply_serial
                and message.destination
            ):
                self._on_return(message.destination, message.reply_serial, int(message.body[0]))
        elif message.message_type == MessageType.SIGNAL and message.member == "NotificationClosed":
            if message.signature == "uu" and len(message.body) == 2:
                self._on_closed(int(message.body[0]), int(message.body[1]))
