"""The Notification Mirror: the list of what the desktop notified, read only (Notification Mirror
Module, ADR-0026). :class:`Mirror` is the list and its rules (pure); :class:`MirrorMixin` is the
module's side: the monitor on the service thread, the values sent and the actions.

The mirror owns no bus name and cannot stop a popup: it only reads and keeps a bounded list in
memory (nothing is written to disk)."""

from __future__ import annotations

import html
import re
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from tess_shell.modules.calls import caller_use, toggle_off

if TYPE_CHECKING:
    from tess_shell.modules.context import UseRecord
    from tess_shell.services.notification_monitor import Notify

POPUP = "Notification_Mirror_Popup"
URGENCY = {0: "LOW", 1: "NORMAL", 2: "CRITICAL"}
REASONS = {1: "expired", 2: "dismissed", 3: "closed by a call", 4: "undefined"}
MAX_TEXT = 2000
_TAG = re.compile(r"<[^>]*>")
_BREAK = re.compile(r"<\s*(br\s*/?|/p|/div)\s*>", re.IGNORECASE)
_CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")


def safe_text(body: str) -> str:
    """The text of a notification body, plain: line breaks kept, every tag dropped (an ``<img>``
    too: a sender's picture is never drawn), the entities decoded, control characters removed and
    the length capped. The mirror never shows markup a sender wrote."""
    text = _BREAK.sub("\n", body)
    text = _TAG.sub("", text)
    text = html.unescape(text)
    text = _CONTROL.sub("", text)
    return text.strip()[:MAX_TEXT]


@dataclass(slots=True)
class Entry:
    key: int  # by arrival: an id alone is not enough (a server that restarts counts again)
    id: int | None
    app: str
    summary: str
    body: str
    urgency: str
    time: float
    read: bool = False
    closed: str = ""  # why it closed: "expired", "dismissed", ...; empty while it is open
    sender: str = ""  # the connection that sent it, to match the method return
    serial: int = 0


def names_of(text: str) -> frozenset[str]:
    """The names of a comma separated param, blanks dropped (matching is exact, case sensitive)."""
    return frozenset(part.strip() for part in str(text).split(",") if part.strip())


class Mirror:
    def __init__(
        self,
        max_entries: int = 50,
        show_body: bool = True,
        ignore: frozenset[str] = frozenset(),
        clock: Callable[[], float] = time.time,
    ) -> None:
        self.max_entries = max_entries
        self.show_body = show_body
        self.ignore = ignore
        self.clock = clock
        self.entries: list[Entry] = []  # newest first
        self._next = 1

    def _find_id(self, id: int) -> Entry | None:
        return next((e for e in self.entries if e.id == id), None)

    def on_notify(self, call: Notify) -> Entry | None:
        """A ``Notify`` the server received. An application on the ignore list is neither listed nor
        counted. A call that replaces another updates it where it is and makes it unread again."""
        if call.app in self.ignore:
            return None
        body = safe_text(call.body) if self.show_body else ""
        urgency = URGENCY.get(call.urgency, "NORMAL")
        old = self._find_id(call.replaces_id) if call.replaces_id else None
        if old is not None:
            old.summary, old.body, old.urgency = call.summary, body, urgency
            old.time, old.read, old.closed = self.clock(), False, ""
            old.sender, old.serial = call.sender, call.serial
            return old
        entry = Entry(
            self._next,
            None,
            call.app,
            call.summary,
            body,
            urgency,
            self.clock(),
            sender=call.sender,
            serial=call.serial,
        )
        self._next += 1
        self.entries.insert(0, entry)
        del self.entries[self.max_entries :]
        return entry

    def on_return(self, destination: str, reply_serial: int, id: int) -> bool:
        """The server's answer to a ``Notify``: the id of the notification it made."""
        for entry in self.entries:
            if entry.id is None and entry.sender == destination and entry.serial == reply_serial:
                entry.id = id
                return True
        return False

    def on_closed(self, id: int, reason: int) -> bool:
        entry = self._find_id(id)
        if entry is None:
            return False
        entry.closed = REASONS.get(reason, "undefined")
        return True

    def dismiss(self, key: int) -> int | None:
        """Remove an entry from the shell's list; the id it had, so the module may close the
        server's popup too (``None`` when it never learned the id)."""
        for i, entry in enumerate(self.entries):
            if entry.key == key:
                del self.entries[i]
                return entry.id
        return None

    def clear(self) -> None:
        self.entries.clear()

    def mark_read(self) -> bool:
        changed = any(not e.read for e in self.entries)
        for entry in self.entries:
            entry.read = True
        return changed

    def unread(self) -> int:
        return sum(1 for e in self.entries if not e.read)

    def values(self) -> dict[str, Any]:
        unread = self.unread()
        return {
            "count": unread,
            "entries": [
                {
                    "key": e.key,
                    "id": e.id if e.id is not None else 0,
                    "app": e.app,
                    "summary": e.summary,
                    "body": e.body,
                    "has_body": bool(e.body),
                    "urgency": e.urgency,
                    "critical": e.urgency == "CRITICAL",
                    "time": time.strftime("%H:%M", time.localtime(e.time)),
                    "read": e.read,
                    "closed": e.closed,
                    "name": f"{e.app}: {e.summary}" + (f", {e.closed}" if e.closed else ""),
                }
                for e in self.entries
            ],
            "count_text": str(unread) if unread else "",
            "tooltip": f"{unread} unread" if unread else "No notifications",
            "has_entries": bool(self.entries),
        }


class MirrorMixin:
    """The module's side. ``ctx`` is the module's context."""

    ctx: Any

    def __init__(self) -> None:
        self.mirror = Mirror()
        self.monitor: Any = None
        self.running = False
        self.inhibited = False
        self.use_key = ""
        self.proxy: Any = None

    # -- the lifecycle --

    def validate_use(self, use: UseRecord) -> None:
        limit = use.params.get("Max_Entries", 50)
        if isinstance(limit, bool) or not isinstance(limit, (int, float)) or not 1 <= limit <= 500:
            raise ValueError("Max_Entries is 1 to 500")

    def start(self) -> None:
        uses = list(self.ctx.uses.values())
        if not uses:
            return
        use = uses[0]  # one monitor serves every use; the list follows the first use's params
        self.use_key = use.key
        self.mirror = Mirror(
            int(use.params.get("Max_Entries", 50)),
            bool(use.params.get("Show_Body", True)),
            names_of(str(use.params.get("Ignore_Apps", ""))),
        )
        self.publish()
        self.start_monitor()

    def start_monitor(self) -> None:
        from tess_shell.services.notification_monitor import (
            NOTIFICATIONS_NAME,
            PATH,
            NotificationMonitor,
        )

        hop = self.ctx.call_soon
        monitor = NotificationMonitor(
            lambda call: hop(lambda: self.notified(call)),
            lambda dest, serial, id: hop(lambda: self.returned(dest, serial, id)),
            lambda id, reason: hop(lambda: self.closed(id, reason)),
            lambda up: hop(lambda: self.state(up)),
        )
        self.monitor = monitor
        try:
            bus = self.ctx.dbus.session()
            self.proxy = bus.proxy(NOTIFICATIONS_NAME, PATH, NOTIFICATIONS_NAME, optional=True)
            # Plasma's own ``Inhibited`` (its Do Not Disturb), read only: a mark on the button
            self.proxy.on_property_changed(
                lambda changed: hop(lambda: self.inhibit(changed.get("Inhibited"))),
                interface=NOTIFICATIONS_NAME,
            )
            bus.run(monitor.start())
        except Exception as exc:
            self.ctx.log.warning(f"the notification monitor could not start ({exc})")
            self.state(False)

    def use_added(self, use: UseRecord) -> None:
        self.publish()

    def reload(self) -> None:
        self.publish()  # the list is kept

    def stop(self) -> None:
        if self.monitor is not None:
            self.monitor.stop()
            self.monitor = None

    # -- what the monitor says --

    def state(self, running: bool) -> None:
        self.running = running
        self.ctx.send("active", running)
        self.publish()

    def inhibit(self, value: object) -> None:
        if isinstance(value, bool) and value != self.inhibited:
            self.inhibited = value
            self.publish()

    def notified(self, call: Any) -> None:
        entry = self.mirror.on_notify(call)
        if entry is None:
            return
        self.publish()
        if self.inhibited:  # Plasma showed no popup: say it, as the user saw nothing
            level = "assertive" if entry.urgency == "CRITICAL" else "polite"
            self.ctx.announce(f"{entry.app}: {entry.summary}", politeness=level)

    def returned(self, destination: str, serial: int, id: int) -> None:
        if self.mirror.on_return(destination, serial, id):
            self.publish()

    def closed(self, id: int, reason: int) -> None:
        if self.mirror.on_closed(id, reason):
            self.publish()

    # -- what is shown --

    def values(self) -> dict[str, Any]:
        values = self.mirror.values()
        if not self.running:
            values["tooltip"] = "Notifications are not available"
        elif self.inhibited:
            values["tooltip"] += "; Plasma is not showing popups"
        return values

    def publish(self) -> None:
        values = self.values()
        for key, value in values.items():
            self.ctx.send(key, value)
        self.ctx.send("inhibited", self.inhibited)
        if self.ctx.is_popup_open(POPUP):
            self.ctx.update_popup(POPUP, values)

    # -- the actions' work --

    def do_open(self, event: Any) -> None:
        use = caller_use(self.ctx, event)
        if use is None:
            return
        if self.ctx.is_popup_open(POPUP):
            toggle_off(self.ctx, event, use, POPUP)  # the same press closes it
            return
        self.ctx.popup(POPUP, data=self.values(), use=use)
        if self.mirror.mark_read():  # opening the list reads everything
            self.publish()

    def do_dismiss(self, event: Any, key: int) -> None:
        id = self.mirror.dismiss(int(key))
        self.publish()
        if id:
            self.close_on_server(id)

    def close_on_server(self, id: int) -> None:
        """``CloseNotification(id)`` on the server, a call any client may make: the server's popup
        goes. A failure is logged at debug; the shell's own list is already clear."""
        if self.proxy is None:
            return
        try:
            future = self.ctx.dbus.session().run(self.proxy.call("CloseNotification", [id], "u"))
            future.add_done_callback(self._closed_call)
        except Exception as exc:
            self.ctx.log.debug(f"CloseNotification could not be sent ({exc})")

    def _closed_call(self, future: Any) -> None:
        try:
            future.result()
        except Exception as exc:
            self.ctx.log.debug(f"CloseNotification failed ({exc})")

    def do_clear(self, event: Any) -> None:
        self.mirror.clear()  # the shell's list only: nothing is called
        self.publish()

    def do_mark_read(self, event: Any) -> None:
        if self.mirror.mark_read():
            self.publish()


def reasons() -> Mapping[int, str]:
    return REASONS
