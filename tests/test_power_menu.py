"""The Power Menu: which actions are offered, what each one calls on logind (and on KDE for a log
out), the confirmation in the menu, a failed call, and the module on a headless Bar with a stub
bus. Nothing here calls a real power action."""

from __future__ import annotations

import asyncio
import concurrent.futures
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

import pytest

from tess_shell.module import Event
from tess_shell.modules import power as P
from tests.launcher_rig import Loop
from tests.widgets_live import running

LOOP = Loop()


def test_the_names_of_a_param_are_split_checked_and_kept_in_order() -> None:
    assert P.names_of(" Lock,Shut_Down , ") == ["Lock", "Shut_Down"]
    assert P.check_names("Lock, Shut_Down", "Actions") == ["Lock", "Shut_Down"]
    with pytest.raises(ValueError, match="unknown action Sleep"):
        P.check_names("Lock, Sleep", "Actions")


def test_an_action_logind_cannot_do_is_left_out_and_lock_and_log_out_need_no_answer() -> None:
    actions = P.names_of(P.DEFAULT_ACTIONS)
    none = P.offered(actions, {})
    assert none == ["Lock", "Log_Out"]  # no answer in time: only what needs none
    answers = {
        "CanSuspend": "yes",
        "CanHibernate": "na",
        "CanReboot": "challenge",
        "CanPowerOff": "no",
    }
    assert P.offered(actions, answers) == ["Lock", "Log_Out", "Suspend", "Restart"]
    # the list is the user's: order and subset are kept
    assert P.offered(["Shut_Down", "Lock"], {"CanPowerOff": "yes"}) == ["Shut_Down", "Lock"]


def test_the_items_say_which_ones_ask_first() -> None:
    items = P.items_of(["Lock", "Shut_Down"], ["Shut_Down"])
    assert [(i["id"], i["name"], i["confirm"]) for i in items] == [
        ("Lock", "Lock", False),
        ("Shut_Down", "Shut down", True),
    ]


def test_a_kde_session_is_found_by_the_desktop_name_and_the_session_id_has_a_fallback() -> None:
    assert P.is_kde({"XDG_CURRENT_DESKTOP": "KDE"}) and P.is_kde(
        {"XDG_CURRENT_DESKTOP": "X-Foo:KDE"}
    )
    assert not P.is_kde({"XDG_CURRENT_DESKTOP": "GNOME"}) and not P.is_kde({})
    assert P.session_id({"XDG_SESSION_ID": "7"}) == "7" and P.session_id({}) == "auto"


# -- a stub bus ------------------------------------------------------------------------------------


class StubProxy:
    def __init__(
        self, name: str, answers: dict[str, Any], calls: list[tuple[str, str, Any]]
    ) -> None:
        self.name, self.answers, self.calls = name, answers, calls

    def on_property_changed(self, callback: Any, **_: Any) -> None:
        self.callbacks = getattr(self, "callbacks", [])
        self.callbacks.append(callback)

    async def call(self, method: str, args: Any = (), signature: str = "", **_: Any) -> Any:
        self.calls.append((self.name, method, list(args)))
        result = self.answers.get(method, None)
        if isinstance(result, Exception):
            raise result
        return result


class StubBus:
    def __init__(self, answers: dict[str, Any], calls: list[tuple[str, str, Any]]) -> None:
        self.answers, self.calls = answers, calls

    def proxy(self, name: str, path: str, interface: str | None = None, **_: Any) -> StubProxy:
        return StubProxy(name, self.answers, self.calls)

    def run(self, coro: Any) -> concurrent.futures.Future[Any]:
        future: concurrent.futures.Future[Any] = concurrent.futures.Future()
        try:
            future.set_result(asyncio.run(coro))
        except Exception as exc:  # the real one sets it on the future too
            future.set_exception(exc)
        return future


class StubDBus:
    available = True

    def __init__(self, answers: dict[str, Any], calls: list[tuple[str, str, Any]]) -> None:
        self.bus = StubBus(answers, calls)

    def session(self) -> StubBus:
        return self.bus

    def system(self) -> StubBus:
        return self.bus

    def close(self) -> None:
        pass


class StubPort:
    call_soon = staticmethod(LOOP.call_soon)

    def __init__(self, answers: dict[str, Any]) -> None:
        self.calls: list[tuple[str, str, Any]] = []
        self.answers = answers

    def for_module(self, module: str, send: Any, hooks: Any) -> StubDBus:
        return StubDBus(self.answers, self.calls)


YES = {"CanSuspend": "yes", "CanHibernate": "na", "CanReboot": "challenge", "CanPowerOff": "yes"}


@contextmanager
def menu(answers: dict[str, Any], params: str = "") -> Iterator[Any]:
    port = StubPort(answers)
    with running(f"Power_Menu {{ {params} }}", dbus=port, call_soon=LOOP.call_soon) as w:
        w.port = port
        yield w


def acts(w: Any) -> list[tuple[str, Any]]:
    """The logind calls that did something (the Can... questions left out)."""
    return [(m, a) for _, m, a in w.port.calls if not m.startswith("Can")]


def settle(w: Any) -> None:
    for _ in range(5):
        LOOP.drain()
        w.flush()
        w.advance(16)


def open_menu(w: Any) -> tuple[Any, Any]:
    loaded = w.host.loaded["Power_Menu"]
    (use,) = list(loaded.ctx.uses.values())
    instance = loaded.instance
    instance.open(Event("click", use.key))
    settle(w)
    return instance, use


def test_the_menu_opens_with_what_logind_allows_and_a_real_click_on_the_button_does_it() -> None:
    with menu(YES) as w:
        (button,) = [n for k, n in w.view.nodes.items() if k.endswith("Open/Root")][:1]
        w.window.simulate("click", node=button)
        settle(w)
        op = w.manager.popups.current
        assert op is not None and op.plan.popup.name == "Power_Menu_Popup", w.log()[-1500:]
        texts = [str(n.get("text")) for n in op.view.nodes.values() if n.get("kind") == "text"]
        texts = [t for t in texts if t]  # a row has empty texts of its own (a shortcut, a hint)
        assert texts == ["Lock", "Log out", "Suspend", "Restart", "Shut down"]  # no Hibernate
        asked = sorted(m for _, m, _ in w.port.calls if m.startswith("Can"))
        assert asked == ["CanHibernate", "CanPowerOff", "CanReboot", "CanSuspend"]
        assert acts(w) == []
        w.host.stop_all()


def test_suspend_runs_at_once_with_interactive_and_closes_the_menu() -> None:
    with menu(YES) as w:
        instance, use = open_menu(w)
        instance.choose(Event("click", use.key), "Suspend")
        settle(w)
        assert acts(w) == [("Suspend", [True])]
        assert w.manager.popups.current is None
        w.host.stop_all()


def test_shut_down_asks_first_and_only_confirm_calls_it_once() -> None:
    with menu(YES) as w:
        instance, use = open_menu(w)
        event = Event("click", use.key)
        instance.choose(event, "Shut_Down")
        settle(w)
        assert (
            instance.data()["state"] == "CONFIRM"
            and instance.data()["question"] == "Shut down now?"
        )
        assert acts(w) == []
        instance.cancel(event)
        settle(w)
        assert instance.data()["state"] == "LIST" and acts(w) == []
        instance.choose(event, "Shut_Down")
        instance.confirm(event)
        instance.confirm(event)  # a second one while the first is in flight: ignored
        settle(w)
        assert acts(w) == [("PowerOff", [True])]
        w.host.stop_all()


def test_a_question_goes_back_to_the_list_when_its_time_is_up_and_calls_nothing() -> None:
    with menu(YES, "Confirm_Timeout: 3") as w:
        instance, use = open_menu(w)
        instance.choose(Event("click", use.key), "Restart")
        assert instance.countdown is not None and instance.left == 3
        for _ in range(3):
            instance.count_down()
        settle(w)
        assert instance.data()["state"] == "LIST" and instance.countdown is None
        assert acts(w) == []
        w.host.stop_all()


def test_a_denied_call_returns_to_the_list_with_the_reason_and_the_menu_stays_usable() -> None:
    with menu({**YES, "PowerOff": RuntimeError("Interactive authentication required")}) as w:
        instance, use = open_menu(w)
        event = Event("click", use.key)
        instance.choose(event, "Shut_Down")
        instance.confirm(event)
        settle(w)
        data = instance.data()
        assert data["state"] == "LIST" and "authentication required" in data["error"]
        assert instance.inflight is False
        instance.choose(event, "Suspend")  # still usable
        settle(w)
        assert ("Suspend", [True]) in acts(w)
        w.host.stop_all()


def test_lock_calls_logind_with_the_session_and_log_out_follows_the_desktop(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("XDG_SESSION_ID", "9")
    monkeypatch.setenv("XDG_CURRENT_DESKTOP", "KDE")
    with menu(YES) as w:
        instance, use = open_menu(w)
        event = Event("click", use.key)
        instance.choose(event, "Lock")
        settle(w)
        assert ("LockSession", ["9"]) in acts(w)
        instance, use = open_menu(w)
        instance.choose(event, "Log_Out")
        instance.confirm(event)
        settle(w)
        names = [(n, m) for n, m, _ in w.port.calls if m in ("logout", "TerminateSession")]
        assert names == [("org.kde.Shutdown", "logout")]  # KDE's own, not logind's
        w.host.stop_all()
    monkeypatch.setenv("XDG_CURRENT_DESKTOP", "GNOME")
    with menu(YES) as w:
        instance, use = open_menu(w)
        event = Event("click", use.key)
        instance.choose(event, "Log_Out")
        instance.confirm(event)
        settle(w)
        assert ("TerminateSession", ["9"]) in acts(w)
        assert not [m for _, m, _ in w.port.calls if m == "logout"]
        w.host.stop_all()


def test_a_log_out_that_kde_cannot_do_falls_back_to_logind(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("XDG_SESSION_ID", "9")
    monkeypatch.setenv("XDG_CURRENT_DESKTOP", "KDE")
    with menu({**YES, "logout": RuntimeError("no such service")}) as w:
        instance, use = open_menu(w)
        event = Event("click", use.key)
        instance.choose(event, "Log_Out")
        instance.confirm(event)
        settle(w)
        assert ("TerminateSession", ["9"]) in acts(w)
        w.host.stop_all()


def test_an_unknown_action_or_a_bad_timeout_is_reported_at_load() -> None:
    for params in ('Actions: "Lock, Sleep"', 'Confirm: "Nope"', "Confirm_Timeout: 500"):
        with menu(YES, params) as w:
            assert [
                f.message
                for f in w.problems
                if "Power_Menu" in f.message or "Confirm" in f.message or "Actions" in f.message
            ], (params, w.problems)
            w.host.stop_all()


FIRMWARE = {**YES, "CanRebootToFirmwareSetup": "yes"}
ACTIONS = 'Actions: "Lock, Restart, Reboot_To_Firmware"'


def test_reboot_to_firmware_is_listed_only_when_asked_for_and_logind_says_yes() -> None:
    assert "Reboot_To_Firmware" not in P.names_of(P.DEFAULT_ACTIONS)
    assert P.offered(["Reboot_To_Firmware"], {"CanRebootToFirmwareSetup": "yes"}) == [
        "Reboot_To_Firmware"
    ]
    assert P.offered(["Reboot_To_Firmware"], {"CanRebootToFirmwareSetup": "no"}) == []
    assert P.offered(["Reboot_To_Firmware"], {}) == []
    with menu(YES, ACTIONS) as w:  # logind does not offer it here
        instance, use = open_menu(w)
        assert [i["id"] for i in instance.data()["items"]] == ["Lock", "Restart"]
        w.host.stop_all()


def test_reboot_to_firmware_always_asks_even_when_confirm_is_empty_and_arms_then_reboots() -> None:
    with menu(FIRMWARE, f'{ACTIONS}, Confirm: ""') as w:
        instance, use = open_menu(w)
        event = Event("click", use.key)
        instance.choose(event, "Reboot_To_Firmware")
        settle(w)
        data = instance.data()
        assert data["state"] == "CONFIRM" and data["question"] == "Restart into the firmware setup?"
        assert acts(w) == []  # nothing is armed before the confirmation
        instance.confirm(event)
        settle(w)
        assert acts(w) == [("SetRebootToFirmwareSetup", [True]), ("Reboot", [True])]
        w.host.stop_all()


def test_a_failed_reboot_clears_the_firmware_flag_and_a_failed_arming_calls_nothing_else() -> None:
    with menu({**FIRMWARE, "Reboot": RuntimeError("denied")}, ACTIONS) as w:
        instance, use = open_menu(w)
        event = Event("click", use.key)
        instance.choose(event, "Reboot_To_Firmware")
        instance.confirm(event)
        settle(w)
        assert acts(w) == [
            ("SetRebootToFirmwareSetup", [True]),
            ("Reboot", [True]),
            ("SetRebootToFirmwareSetup", [False]),
        ]
        assert "denied" in instance.data()["error"] and instance.inflight is False
        w.host.stop_all()
    with menu({**FIRMWARE, "SetRebootToFirmwareSetup": RuntimeError("no")}, ACTIONS) as w:
        instance, use = open_menu(w)
        event = Event("click", use.key)
        instance.choose(event, "Reboot_To_Firmware")
        instance.confirm(event)
        settle(w)
        assert acts(w) == [("SetRebootToFirmwareSetup", [True])]  # nothing else
        assert "no" in instance.data()["error"]
        w.host.stop_all()


def test_a_confirmation_that_times_out_never_arms_the_flag() -> None:
    with menu(FIRMWARE, f"{ACTIONS}, Confirm_Timeout: 2") as w:
        instance, use = open_menu(w)
        instance.choose(Event("click", use.key), "Reboot_To_Firmware")
        for _ in range(2):
            instance.count_down()
        settle(w)
        assert instance.data()["state"] == "LIST" and acts(w) == []
        w.host.stop_all()
