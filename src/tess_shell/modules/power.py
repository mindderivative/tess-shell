"""The Power Menu: what it asks logind and KDE, and the menu's state (Power Menu Module).

The pure parts (the action table, which actions are offered, the questions) are plain functions;
:class:`Logind` is the D-Bus side and :class:`PowerMixin` the module's state and actions. The
shipped module extends ``Module`` directly and keeps its ``@action`` methods."""

from __future__ import annotations

import asyncio
import os
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from tess_shell.modules.calls import caller_use, toggle_off

if TYPE_CHECKING:
    from tess_shell.modules.context import UseRecord
    from tess_shell.modules.ticks import Cancellable

LOGIND = "org.freedesktop.login1"
LOGIND_PATH = "/org/freedesktop/login1"
LOGIND_MANAGER = "org.freedesktop.login1.Manager"
KDE_SHUTDOWN = "org.kde.Shutdown"
KDE_SHUTDOWN_PATH = "/Shutdown"
POPUP = "Power_Menu_Popup"
AVAILABILITY_TIMEOUT = 0.3  # seconds the menu waits for logind's answers before it shows
CALL_TIMEOUT = 5.0


@dataclass(frozen=True, slots=True)
class Action:
    name: str
    label: str
    icon: str
    question: str
    can: str | None  # the logind method that says whether the machine can do it, if any
    call: str | None  # the logind method that does it (None: handled apart)


TABLE: dict[str, Action] = {
    a.name: a
    for a in (
        Action("Lock", "Lock", "mdi:lock", "", None, None),
        Action("Log_Out", "Log out", "mdi:logout", "Log out now?", None, None),
        Action("Suspend", "Suspend", "mdi:power-sleep", "", "CanSuspend", "Suspend"),
        Action(
            "Hibernate",
            "Hibernate",
            "mdi:power-sleep",
            "Hibernate now?",
            "CanHibernate",
            "Hibernate",
        ),
        Action("Restart", "Restart", "mdi:restart", "Restart now?", "CanReboot", "Reboot"),
        Action("Shut_Down", "Shut down", "mdi:power", "Shut down now?", "CanPowerOff", "PowerOff"),
        # not in the default list: a user adds it by name; it always asks (ALWAYS_CONFIRM)
        Action(
            "Reboot_To_Firmware",
            "Restart into firmware setup",
            "mdi:chip",
            "Restart into the firmware setup?",
            "CanRebootToFirmwareSetup",
            None,
        ),
    )
}
DEFAULT_ACTIONS = "Lock, Log_Out, Suspend, Hibernate, Restart, Shut_Down"
DEFAULT_CONFIRM = "Log_Out, Hibernate, Restart, Shut_Down"
ALWAYS_CONFIRM = ("Reboot_To_Firmware",)  # asks whatever the ``Confirm`` param says
OFFER = ("yes", "challenge")  # the answers of a Can... call that show the item


def names_of(text: str) -> list[str]:
    """The names of a comma separated param (``"Lock, Shut_Down"``), in order, blanks dropped."""
    return [part.strip() for part in str(text).split(",") if part.strip()]


def check_names(text: str, param: str) -> list[str]:
    names = names_of(text)
    unknown = [n for n in names if n not in TABLE]
    if unknown:
        raise ValueError(
            f"{param}: unknown action {unknown[0]} (the actions are {', '.join(TABLE)})"
        )
    return names


def offered(actions: Sequence[str], answers: Mapping[str, str]) -> list[str]:
    """The actions to show: the ones that need no answer, and the others only when logind said
    ``yes`` or ``challenge`` (an answer that is missing, ``no`` or ``na`` hides one)."""
    out: list[str] = []
    for name in actions:
        can = TABLE[name].can
        if can is None or answers.get(can) in OFFER:
            out.append(name)
    return out


def items_of(shown: Sequence[str], confirm: Sequence[str]) -> list[dict[str, Any]]:
    return [
        {
            "id": name,
            "name": TABLE[name].label,
            "icon": TABLE[name].icon,
            "confirm": name in confirm,
        }
        for name in shown
    ]


def is_kde(environ: Mapping[str, str] | None = None) -> bool:
    env = os.environ if environ is None else environ
    return "KDE" in env.get("XDG_CURRENT_DESKTOP", "").upper().split(":")


def session_id(environ: Mapping[str, str] | None = None) -> str:
    """The session logind knows this process by: ``XDG_SESSION_ID``, else ``auto`` (logind's
    own word for the caller's session)."""
    env = os.environ if environ is None else environ
    return env.get("XDG_SESSION_ID") or "auto"


class Logind:
    """The calls on logind (system bus) and, for a KDE log out, on ``org.kde.Shutdown`` (session
    bus). Every method is a coroutine for the bus's service thread."""

    def __init__(self, system: Any, session: Any) -> None:
        self.system = system
        self.session = session
        self.manager = system.proxy(LOGIND, LOGIND_PATH, LOGIND_MANAGER)

    async def can(self, method: str) -> str:
        try:
            return str(await self.manager.call(method, timeout=CALL_TIMEOUT)).lower()
        except Exception:  # one that fails is one that is hidden for this opening
            return "na"

    async def availability(self, actions: Sequence[str]) -> dict[str, str]:
        """Logind's answers for the actions that need one, within ``AVAILABILITY_TIMEOUT``; the
        ones that did not answer in time are left out (so hidden)."""
        methods = sorted({c for a in actions if (c := TABLE[a].can) is not None})
        tasks = {m: asyncio.ensure_future(self.can(m)) for m in methods}
        await asyncio.wait(tasks.values(), timeout=AVAILABILITY_TIMEOUT)
        answers = {m: t.result() for m, t in tasks.items() if t.done()}
        for task in tasks.values():
            task.cancel()
        return answers

    async def run(self, action: str, environ: Mapping[str, str] | None = None) -> None:
        """Do ``action``; raises when the call fails (the module shows the reason)."""
        found = TABLE[action]
        sid = session_id(environ)
        if action == "Lock":
            await self.manager.call("LockSession", [sid], "s", timeout=CALL_TIMEOUT)
        elif action == "Log_Out":
            if is_kde(environ):
                try:  # KDE's own logout, so the session saves its state
                    kde = self.session.proxy(
                        KDE_SHUTDOWN, KDE_SHUTDOWN_PATH, KDE_SHUTDOWN, optional=True
                    )
                    await kde.call("logout", timeout=CALL_TIMEOUT)
                    return
                except Exception:
                    pass  # no KDE service: the plain logind way
            await self.manager.call("TerminateSession", [sid], "s", timeout=CALL_TIMEOUT)
        elif action == "Reboot_To_Firmware":
            await self.reboot_to_firmware()
        else:
            assert found.call is not None
            await self.manager.call(found.call, [True], "b", timeout=CALL_TIMEOUT)

    async def reboot_to_firmware(self) -> None:
        """Arm the firmware flag, then reboot. The flag stays set in the firmware until the next
        boot, so a reboot that fails or is denied clears it again before the error is shown. If
        arming fails nothing else is called."""
        await self.manager.call("SetRebootToFirmwareSetup", [True], "b", timeout=CALL_TIMEOUT)
        try:
            await self.manager.call("Reboot", [True], "b", timeout=CALL_TIMEOUT)
        except Exception:
            try:
                await self.manager.call(
                    "SetRebootToFirmwareSetup", [False], "b", timeout=CALL_TIMEOUT
                )
            except Exception:
                pass  # the reboot's own error is the one to show
            raise


class PowerMixin:
    """The state of the menu and its actions. ``ctx`` is the module's context."""

    ctx: Any

    def __init__(self) -> None:
        self.logind: Logind | None = None
        self.state: dict[str, Any] = {}  # the open menu: its use, the data it shows
        self.countdown: Cancellable | None = None
        self.left = 0
        self.inflight = False

    def validate_use(self, use: UseRecord) -> None:
        check_names(str(use.params.get("Actions", DEFAULT_ACTIONS)), "Actions")
        check_names(str(use.params.get("Confirm", DEFAULT_CONFIRM)), "Confirm")
        timeout = use.params.get("Confirm_Timeout", 10)
        if (
            isinstance(timeout, bool)
            or not isinstance(timeout, (int, float))
            or not 0 <= timeout <= 120
        ):
            raise ValueError("Confirm_Timeout is 0 to 120 seconds (0 is no timeout)")

    def stop(self) -> None:
        self.stop_countdown()

    def client(self) -> Logind:
        if self.logind is None:
            dbus = self.ctx.dbus
            self.logind = Logind(dbus.system(), dbus.session())
        return self.logind

    # -- open --------------------------------------------------------------------------------------

    def do_open(self, event: Any) -> None:
        use = caller_use(self.ctx, event)
        if use is None:
            return
        if self.ctx.is_popup_open(POPUP):
            toggle_off(self.ctx, event, use, POPUP)  # the same press closes it
            self.stop_countdown()
            return
        actions = check_names(str(use.params.get("Actions", DEFAULT_ACTIONS)), "Actions")
        try:
            logind = self.client()
            future = self.ctx.dbus.system().run(logind.availability(actions))
        except Exception as exc:
            self.ctx.log.warning(f"the Power Menu could not ask logind ({exc})")
            self.show(use, actions, {})
            return

        def done(f: Any) -> None:
            try:
                answers = f.result()
            except Exception as exc:
                self.ctx.log.warning(f"logind did not answer ({exc})")
                answers = {}
            self.ctx.call_soon(lambda: self.show(use, actions, answers))

        future.add_done_callback(done)

    def show(self, use: UseRecord, actions: Sequence[str], answers: Mapping[str, str]) -> None:
        confirm = check_names(str(use.params.get("Confirm", DEFAULT_CONFIRM)), "Confirm")
        confirm = [*confirm, *ALWAYS_CONFIRM]
        shown = offered(actions, answers)
        self.state = {
            "use": use.key,
            "items": items_of(shown, confirm),
            "timeout": int(use.params.get("Confirm_Timeout", 10)),
        }
        self.set_view("LIST", "", "")
        self.ctx.popup(POPUP, data=self.data(), use=use)

    def data(self) -> dict[str, Any]:
        s = self.state
        return {
            "state": s.get("view", "LIST"),
            "items": s.get("items", []),
            "pending": s.get("pending", ""),
            "question": s.get("question", ""),
            "confirm_text": s.get("confirm_text", ""),
            "error": s.get("error", ""),
        }

    def set_view(self, view: str, pending: str, error: str) -> None:
        found = TABLE.get(pending)
        self.state.update(
            view=view,
            pending=pending,
            error=error,
            question=found.question if found else "",
            confirm_text=found.label if found else "",
        )

    def refresh(self) -> None:
        if self.ctx.is_popup_open(POPUP):
            self.ctx.update_popup(POPUP, self.data())

    # -- the actions' work -------------------------------------------------------------------------

    def do_choose(self, event: Any, id: str) -> None:
        if id not in TABLE or self.inflight or not self.state:
            return
        item = next((i for i in self.state["items"] if i["id"] == id), None)
        if item is None:
            return
        if item["confirm"]:
            self.set_view("CONFIRM", id, "")
            self.refresh()
            self.ctx.announce(TABLE[id].question, politeness="polite")
            self.start_countdown()
        else:
            self.run(id)

    def do_confirm(self, event: Any) -> None:
        pending = self.state.get("pending", "") if self.state else ""
        if pending and not self.inflight:
            self.stop_countdown()
            self.run(pending)

    def do_cancel(self, event: Any) -> None:
        if not self.state:
            return
        self.stop_countdown()
        self.set_view("LIST", "", "")
        self.refresh()

    def run(self, action: str) -> None:
        self.inflight = True
        try:
            future = self.ctx.dbus.system().run(self.client().run(action))
        except Exception as exc:
            self.inflight = False
            self.failed(f"{TABLE[action].label} did not start: {exc}")
            return

        def done(f: Any) -> None:
            try:
                f.result()
            except Exception as exc:
                message = f"{TABLE[action].label}: {exc}"
                self.ctx.call_soon(lambda: self.failed(message))
                return
            self.ctx.call_soon(self.succeeded)

        future.add_done_callback(done)

    def succeeded(self) -> None:
        self.inflight = False
        if self.ctx.is_popup_open(POPUP) and self.state.get("use"):
            use = self.ctx.uses.get(self.state["use"])
            if use is not None:
                self.ctx.popup(POPUP, use=use)  # closes it

    def failed(self, message: str) -> None:
        """Back to the list with the reason, said at once (assertive); the menu stays usable."""
        self.inflight = False
        self.ctx.log.warning(message)
        self.set_view("LIST", "", message)
        self.refresh()
        self.ctx.announce(message, politeness="assertive")

    # -- the confirmation's timeout ----------------------------------------------------------------

    def start_countdown(self) -> None:
        self.stop_countdown()
        timeout = int(self.state.get("timeout", 0))
        if timeout > 0:
            self.left = timeout
            self.countdown = self.ctx.on_tick("second", self.count_down)

    def stop_countdown(self) -> None:
        if self.countdown is not None:
            self.countdown.cancel()
            self.countdown = None

    def count_down(self) -> None:
        self.left -= 1
        if self.left <= 0:
            self.do_cancel(None)
