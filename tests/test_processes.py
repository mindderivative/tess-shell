"""The Process list (Processes Module): a fake ``/proc`` read, the share of CPU, the top N,
every check before a signal (each its own test), no name in a log, nothing read while the popup is
closed, and the popup's layout on a headless Bar. No real process is ever signaled."""

from __future__ import annotations

import os
import re
import signal
import time
from collections.abc import Callable
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from tess_shell.module import Event
from tess_shell.modules import processes as P
from tests.launcher_rig import Loop
from tests.widgets_live import running

PAGE = 4096
TCK = 100
SRC = Path(P.__file__)
SHIPPED = SRC.parent.parent / "shipped" / "Processes" / "Processes_Module.py"
SECRET = "Secret Project"


def make(
    root: Path,
    pid: int,
    name: str,
    ticks: int = 0,
    start: int = 100,
    pages: int = 10,
    ppid: int = 1000,
) -> None:
    """One ``/proc/<pid>`` with the fields of ``proc(5)`` (ppid, utime, stime and start set)."""
    folder = root / str(pid)
    folder.mkdir(exist_ok=True)
    fields = ["0"] * 50
    fields[1], fields[11], fields[12], fields[19] = str(ppid), str(ticks), "0", str(start)
    (folder / "stat").write_text(f"{pid} ({name}) S " + " ".join(fields[1:]) + "\n")
    (folder / "statm").write_text(f"999 {pages} 1 1 0 1 0\n")


def test_the_name_of_a_stat_line_may_hold_spaces_and_brackets() -> None:
    fields = ["0"] * 30
    fields[1], fields[11], fields[12], fields[19] = "7", "30", "12", "555"
    line = "42 (we ird) (x) S " + " ".join(fields[1:])
    assert P.parse_stat(line) == ("we ird) (x", 7, 42, 555)
    for bad in ("", "no brackets", "1 (x) S 1 2"):
        with pytest.raises(ValueError):
            P.parse_stat(bad)


def test_the_scan_reads_stat_statm_and_the_owner_and_skips_what_is_not_a_process(
    tmp_path: Path,
) -> None:
    make(tmp_path, 10, "a", ticks=5, start=7, pages=3)
    (tmp_path / "self").mkdir()  # not numeric
    (tmp_path / "20").mkdir()  # a process that ended between the listing and the read
    now = P.scan(tmp_path, PAGE, None, lambda: 1.0)
    assert list(now.procs) == [10] and now.at == 1.0
    p = now.procs[10]
    assert (p.name, p.ticks, p.start, p.rss, p.uid) == ("a", 5, 7, 3 * PAGE, os.getuid())
    assert P.scan(tmp_path, PAGE, os.getuid() + 1, lambda: 1.0).procs == {}  # another user's
    assert P.scan(tmp_path / "missing", PAGE, None, lambda: 1.0).procs == {}


def reading(root: Path, at: float) -> P.Reading:
    return P.scan(root, PAGE, None, lambda: at)


def test_the_first_read_has_no_cpu_and_is_sorted_by_memory_then_cpu_is_the_difference(
    tmp_path: Path,
) -> None:
    make(tmp_path, 1, "idle", ticks=0, pages=500)
    make(tmp_path, 2, "busy", ticks=0, pages=20)
    make(tmp_path, 3, "mid", ticks=0, pages=100)
    first = reading(tmp_path, 10.0)
    rows = P.top(first, None, 3, "CPU", os.getuid(), TCK)  # CPU asked, but there is none yet
    assert [r.name for r in rows] == ["idle", "mid", "busy"]
    assert all(r.cpu == -1 for r in rows)
    assert P.row_data(rows[0], True)["cpu_text"] == "\u2014"
    make(tmp_path, 2, "busy", ticks=150, pages=20)  # 1.5 s of CPU in 2 s: 75 %
    make(tmp_path, 3, "mid", ticks=20, pages=100)  # 0.2 s in 2 s: 10 %
    second = reading(tmp_path, 12.0)
    rows = P.top(second, first, 2, "CPU", os.getuid(), TCK)
    assert [(r.name, round(r.cpu)) for r in rows] == [("busy", 75), ("mid", 10)]
    rows = P.top(second, first, 2, "Memory", os.getuid(), TCK)
    assert [r.name for r in rows] == ["idle", "mid"]
    assert P.top(second, first, 20, "CPU", os.getuid(), TCK)[-1].name == "idle"  # N above count


def test_a_reused_pid_has_no_cpu_and_more_than_one_core_shows_over_100() -> None:
    a = P.Proc(5, 1, "x", start=10, ticks=100, rss=0, uid=1)
    assert P.cpu_percent(a, P.Proc(5, 1, "y", 11, 900, 0, 1), 1.0, TCK) == -1  # another start
    assert P.cpu_percent(None, a, 1.0, TCK) == -1 and P.cpu_percent(a, a, 0.0, TCK) == -1
    assert P.cpu_percent(a, P.Proc(5, 1, "x", 10, 300, 0, 1), 1.0, TCK) == 200  # two cores
    assert P.cpu_percent(a, P.Proc(5, 1, "x", 10, 50, 0, 1), 1.0, TCK) == 0  # never negative


def test_a_row_is_clean_and_names_cpu_and_memory_for_a_screen_reader() -> None:
    row = P.Row(7, "ev\x1bil" + "x" * 60, 12.4, 3_500_000, True)
    data = P.row_data(row, True)
    assert len(data["name"]) == P.MAX_NAME and "\x1b" not in data["name"]
    assert data["label"].endswith(", CPU 12 percent, memory 3.5 MB")
    assert data["end_label"] == "End " + data["name"] and data["can_end"] is True
    assert P.row_data(row, False)["can_end"] is False  # no pidfd: the list still works
    other = P.Row(8, "n", -1, 10, False)
    assert P.row_data(other, True)["can_end"] is False  # not yours
    assert "CPU unknown" in P.row_label(other)


def test_params_are_checked() -> None:
    P.check_params({"Count": 20, "Sort": "Memory", "Scope": "All", "Confirm_Timeout": 0})
    for bad in (
        {"Count": 0},
        {"Count": 21},
        {"Count": True},
        {"Sort": "Name"},
        {"Scope": "Some"},
        {"Confirm_Timeout": -1},
    ):
        with pytest.raises(ValueError):
            P.check_params(bad)


# -- ending one ------------------------------------------------------------------------------------


class Pidfd:
    """What ``end_process`` is given instead of the kernel's: it records, it signals nothing."""

    def __init__(self, fail: Exception | None = None, send_fail: Exception | None = None) -> None:
        self.opened: list[int] = []
        self.sent: list[tuple[int, int]] = []
        self.closed: list[int] = []
        self.fail, self.send_fail = fail, send_fail

    def open(self, pid: int) -> int:
        if self.fail:
            raise self.fail
        self.opened.append(pid)
        return 900 + pid

    def send(self, fd: int, sig: int) -> None:
        if self.send_fail:
            raise self.send_fail
        self.sent.append((fd, sig))

    def end(self, root: Path, pid: int, name: str, start: int = 100, **more: Any) -> str:
        args: dict[str, Any] = {"uid": os.getuid(), "own_pid": 5, "parent_pid": 6}
        args.update(more)
        return P.end_process(
            pid,
            name,
            start,
            root=root,
            page_size=PAGE,
            open_fd=self.open,
            send=self.send,
            close=self.closed.append,
            **args,
        )


def test_confirm_sends_one_sigterm_through_the_pidfd_of_that_pid(tmp_path: Path) -> None:
    make(tmp_path, 321, "victim", start=77)
    k = Pidfd()
    assert k.end(tmp_path, 321, "victim", 77) == P.ASKED
    assert k.opened == [321] and k.sent == [(900 + 321, signal.SIGTERM)]
    assert k.closed == [900 + 321]  # the pidfd is always closed


def test_a_pid_whose_name_changed_gets_no_signal(tmp_path: Path) -> None:
    make(tmp_path, 321, "other", start=77)
    k = Pidfd()
    assert k.end(tmp_path, 321, "victim", 77) == P.CHANGED
    assert k.sent == [] and k.closed == [900 + 321]


def test_a_pid_whose_start_time_changed_gets_no_signal(tmp_path: Path) -> None:
    make(tmp_path, 321, "victim", start=78)  # the PID was reused by a process of the same name
    k = Pidfd()
    assert k.end(tmp_path, 321, "victim", 77) == P.CHANGED
    assert k.sent == []


def test_another_users_process_gets_no_signal(tmp_path: Path) -> None:
    make(tmp_path, 321, "victim", start=77)
    k = Pidfd()
    assert k.end(tmp_path, 321, "victim", 77, uid=os.getuid() + 1) == P.NOT_OWN
    assert k.sent == []


def test_the_shells_own_pid_its_parent_and_pid_1_get_no_signal(tmp_path: Path) -> None:
    for pid in (1, 5, 6):
        make(tmp_path, pid, "keep", start=77)
        k = Pidfd()
        assert k.end(tmp_path, pid, "keep", 77) == P.PROTECTED
        assert k.sent == [] and k.opened == []


def test_the_users_service_manager_gets_no_signal(tmp_path: Path) -> None:
    make(tmp_path, 321, "systemd", start=77, ppid=1)
    k = Pidfd()
    assert k.end(tmp_path, 321, "systemd", 77) == P.PROTECTED
    assert k.sent == []
    make(tmp_path, 322, "systemd", start=77, ppid=500)  # a systemd that is not its child
    assert Pidfd().end(tmp_path, 322, "systemd", 77) == P.ASKED


def test_a_process_that_is_gone_or_a_kernel_that_refuses_signals_nothing(tmp_path: Path) -> None:
    make(tmp_path, 321, "victim", start=77)
    assert Pidfd(fail=ProcessLookupError()).end(tmp_path, 321, "victim", 77) == P.GONE
    assert Pidfd(fail=PermissionError()).end(tmp_path, 321, "victim", 77) == P.DENIED
    assert Pidfd().end(tmp_path, 999, "victim", 77) == P.GONE  # ended after the pidfd opened
    k = Pidfd(send_fail=PermissionError())
    assert k.end(tmp_path, 321, "victim", 77) == P.DENIED and k.closed == [900 + 321]
    assert Pidfd(send_fail=ProcessLookupError()).end(tmp_path, 321, "victim", 77) == P.GONE


def test_without_a_pidfd_the_end_is_refused_and_the_list_still_works(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    make(tmp_path, 321, "victim", start=77)
    monkeypatch.delattr(os, "pidfd_open")
    assert not P.can_pidfd()
    out = P.end_process(321, "victim", 77, uid=os.getuid(), own_pid=5, parent_pid=6, root=tmp_path)
    assert out == P.UNSUPPORTED


def test_the_module_never_signals_by_name_pattern_or_group_and_reads_no_command_line() -> None:
    for path in (SRC, SHIPPED):
        text = path.read_text()
        for word in ("os.kill", "killpg", "pkill", "pgrep", "killall", "subprocess", "cmdline"):
            assert word not in text, f"{path.name} uses {word}"
        assert "/environ" not in text and "/fd" not in text
        assert not re.search(r"(kill|signal)\w*\(\s*-", text)  # no negative pid (a group)


# -- the state of the popup ------------------------------------------------------------------------


class Sub:
    def __init__(self, fn: Callable[[], None]) -> None:
        self.fn, self.active = fn, True

    def cancel(self) -> None:
        self.active = False


class Log:
    def __init__(self) -> None:
        self.lines: list[str] = []

    def debug(self, text: str) -> None:
        self.lines.append(text)

    info = warning = error = debug


class Ctx:
    """The parts of a module's context the popup uses, run on the test's own loop."""

    def __init__(self) -> None:
        self.uses = {"use1": SimpleNamespace(key="use1", params={})}
        self.log = Log()
        self.subs: list[Sub] = []
        self.opened: list[dict[str, Any]] = []
        self.updates: list[dict[str, Any]] = []
        self.said: list[tuple[str, str]] = []
        self.open_now = False
        self.loop = Loop()

    def on_tick(self, unit: str, fn: Callable[[], None]) -> Sub:
        self.subs.append(Sub(fn))
        return self.subs[-1]

    def call_soon(self, fn: Callable[[], None]) -> None:
        self.loop.call_soon(fn)

    def popup(self, name: str, data: dict[str, Any] | None = None, use: Any = None) -> None:
        self.open_now = True
        self.opened.append(data or {})

    def close_popup(self, name: str | None = None) -> None:
        self.open_now = False

    def update_popup(self, name: str, data: dict[str, Any]) -> bool:
        self.updates.append(data)
        return self.open_now

    def is_popup_open(self, name: str) -> bool:
        return self.open_now

    def announce(self, text: str, politeness: str = "polite", **_: Any) -> None:
        self.said.append((text, politeness))

    def ticks(self) -> list[Sub]:
        return [s for s in self.subs if s.active]


class Mod(P.ProcessesMixin):
    def __init__(self, root: Path, **params: Any) -> None:
        super().__init__()
        self.ctx = Ctx()
        self.ctx.uses["use1"].params = params
        self.root = root
        self.now = 100.0
        self.clock = lambda: self.now

    def wait(self) -> None:
        """Until the read on its thread has been handed to the loop, then run what it left."""
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            if self.ctx.loop.drain():
                return
            time.sleep(0.005)
        raise AssertionError("the read never finished")

    def second(self, seconds: float = 1.0) -> None:
        """One tick of the refresh (the first active subscription), and its read if one started."""
        self.now += seconds
        for sub in self.ctx.ticks()[:1]:
            sub.fn()
        if self.busy:
            self.wait()


def opened(tmp_path: Path, **params: Any) -> Mod:
    for pid, name, pages in ((1, "idle", 500), (2, "busy", 20), (3, "mid", 100)):
        make(tmp_path, pid, name, pages=pages)
    m = Mod(tmp_path, **params)
    m.do_open(Event("click", "use1"))
    m.wait()
    return m


def test_nothing_runs_or_is_read_while_the_popup_is_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    reads: list[int] = []
    real = P.scan
    monkeypatch.setattr(P, "scan", lambda *a, **k: (reads.append(1), real(*a, **k))[1])
    make(tmp_path, 2, "busy")
    m = Mod(tmp_path)
    assert m.ctx.subs == [] and reads == []  # no timer and no read before the first press
    m.do_open(Event("click", "use1"))
    m.wait()
    assert reads == [1] and len(m.ctx.ticks()) == 1
    m.second()
    assert reads == [1, 1]
    m.ctx.open_now = False  # a click away: the next tick finds the popup closed
    m.second()
    assert reads == [1, 1] and m.ctx.ticks() == [] and m.state == {}  # no timer, no read
    m.second()
    assert reads == [1, 1]


def test_the_first_paint_has_no_cpu_and_the_second_read_has(tmp_path: Path) -> None:
    m = opened(tmp_path, Count=2)
    (first,) = m.ctx.opened
    assert first["state"] == "LIST" and [r["name"] for r in first["rows"]] == ["idle", "mid"]
    assert {r["cpu_text"] for r in first["rows"]} == {"\u2014"}
    make(tmp_path, 2, "busy", ticks=100, pages=20)  # 1 s of CPU in the next second: 100 %
    m.second(1.0)
    assert [r["name"] for r in m.ctx.updates[-1]["rows"]] == ["busy", "idle"]  # CPU first
    assert m.ctx.updates[-1]["rows"][0]["cpu_text"] == "100 %"


def test_end_asks_first_naming_the_process_and_cancel_leaves_it_alone(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    sent: list[Any] = []
    monkeypatch.setattr(P, "end_process", lambda *a, **k: sent.append(a) or P.ASKED)
    m = opened(tmp_path)
    m.do_end(Event("click", "use1"), 2)
    data = m.data()
    assert data["state"] == "CONFIRM" and data["pending"] == 2 and data["pending_name"] == "busy"
    assert m.ctx.said[-1] == ("End busy, PID 2?", "polite")
    assert len(m.ctx.ticks()) == 2  # the refresh and the question's timer
    m.do_cancel(None)
    assert m.data()["state"] == "LIST" and m.data()["pending"] == 0 and sent == []
    assert len(m.ctx.ticks()) == 1


def test_confirm_ends_exactly_the_listed_pid_once_with_the_listed_name_and_start(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[tuple[Any, ...]] = []

    def fake(*a: Any, **k: Any) -> str:
        calls.append(a)
        return P.ASKED

    monkeypatch.setattr(P, "end_process", fake)
    m = opened(tmp_path)
    ev = Event("click", "use1")
    m.do_confirm(ev)  # no question asked: nothing happens
    assert calls == []
    m.do_end(ev, 2)
    m.do_confirm(ev)
    m.do_confirm(ev)  # a second one finds no question
    assert calls == [(2, "busy", 100)]
    assert m.data()["message"] == P.ASKED and m.data()["state"] == "LIST"
    assert m.ctx.said[-1] == (P.ASKED, "polite")


def test_a_refusal_is_shown_said_assertively_and_logged_with_the_pid_only(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(P, "end_process", lambda *a, **k: P.CHANGED)
    for pid, name, pages in ((1, "idle", 500), (4, SECRET, 900)):
        make(tmp_path, pid, name, pages=pages)
    m = Mod(tmp_path)
    m.do_open(Event("click", "use1"))
    m.wait()
    m.do_end(Event("click", "use1"), 4)
    assert m.data()["pending_name"] == SECRET  # on screen only
    m.do_confirm(None)
    assert m.data()["message"] == P.CHANGED and m.ctx.said[-1] == (P.CHANGED, "assertive")
    logged = " ".join(m.ctx.log.lines)
    assert "PID 4" in logged and SECRET not in logged and SECRET not in m.data()["message"]


def test_only_your_own_rows_can_be_ended_and_an_unlisted_pid_cannot_be_asked_about(
    tmp_path: Path,
) -> None:
    for pid, name, pages in ((1, "idle", 500), (2, "busy", 20)):
        make(tmp_path, pid, name, pages=pages)
    m = Mod(tmp_path, Scope="All")
    m.uid = os.getuid() + 1  # as if every listed process belonged to another user
    m.do_open(Event("click", "use1"))
    m.wait()
    assert m.state["rows"] and not any(r["can_end"] or r["own"] for r in m.state["rows"])
    m.do_end(Event("click", "use1"), m.state["rows"][0]["pid"])
    assert m.data()["state"] == "LIST"
    m.do_end(Event("click", "use1"), 424242)  # not a listed row
    assert m.data()["state"] == "LIST"


def test_a_question_goes_back_to_the_list_when_its_time_is_up(tmp_path: Path) -> None:
    m = opened(tmp_path, Confirm_Timeout=3)
    m.do_end(Event("click", "use1"), 2)
    assert m.left == 3
    for _ in range(3):
        m.count_down()
    assert m.data()["state"] == "LIST" and m.countdown is None


def test_a_timeout_of_zero_never_goes_back(tmp_path: Path) -> None:
    m = opened(tmp_path, Confirm_Timeout=0)
    m.do_end(Event("click", "use1"), 2)
    assert m.data()["state"] == "CONFIRM" and m.countdown is None


def test_closing_the_popup_during_a_question_cancels_it_and_a_late_read_is_dropped(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    sent: list[Any] = []
    monkeypatch.setattr(P, "end_process", lambda *a, **k: sent.append(a) or P.ASKED)
    m = opened(tmp_path)
    m.do_end(Event("click", "use1"), 2)
    m.do_close(None)
    assert m.state == {} and m.ctx.ticks() == [] and m.countdown is None
    assert m.ctx.open_now is False
    m.do_confirm(None)  # nothing pending any more
    assert sent == []
    m.do_open(Event("click", "use1"))
    m.stop()  # stopped while the first read runs: its rows are dropped
    m.wait()
    assert len(m.ctx.opened) == 1 and m.state == {}


def test_a_bad_count_is_reported_at_load() -> None:
    m = Mod(Path("."), Count=99)
    with pytest.raises(ValueError, match="Count"):
        m.validate_use(m.ctx.uses["use1"])


# -- on a headless Bar -----------------------------------------------------------------------------

LOOP = Loop()


def test_the_popup_lists_the_rows_with_an_end_button_and_asks_before_ending(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for pid, name, pages in ((1, "idle", 500), (2, "busy", 20)):
        make(tmp_path, pid, name, pages=pages)
    sent: list[Any] = []
    monkeypatch.setattr(P, "end_process", lambda *a, **k: sent.append(a) or P.ASKED)
    shipped = SHIPPED.parent.parent
    names = ("Processes", "Processes_List")
    with running(
        "Processes { Count: 2 }",
        call_soon=LOOP.call_soon,
        extra={n: (shipped / n / f"{n}_Module.tdl").read_text() for n in names},
        extra_py={n: (shipped / n / f"{n}_Module.py").read_text() for n in names},
    ) as w:
        instance = w.host.loaded["Processes"].instance
        instance.root = tmp_path
        (use,) = list(w.host.loaded["Processes"].ctx.uses.values())
        event = Event("click", use.key)

        def settle(predicate: Callable[[], object]) -> bool:
            deadline = time.monotonic() + 5
            while time.monotonic() < deadline:
                LOOP.drain()
                w.flush()
                w.advance(16)
                if predicate():
                    return True
                time.sleep(0.005)
            return False

        def texts() -> list[str]:
            """What a reader of the popup meets: the labels (a row's, a button's) and the texts."""
            op = w.manager.popups.current
            out: list[str] = []
            for n in op.view.nodes.values() if op is not None else []:
                if n.get("kind") == "text" and n.get("text"):
                    out.append(str(n.get("text")))
                elif n.get("label"):
                    out.append(str(n.get("label")))
            return out

        instance.open(event)
        assert settle(lambda: w.manager.popups.current is not None), w.log()[-1500:]
        assert w.manager.popups.current.plan.popup.name == "Processes_Popup"
        assert "idle, CPU unknown, memory 2 MB" in texts() and "End busy" in texts()
        instance.end(event, 2)
        assert settle(lambda: "End busy (PID 2)?" in texts()), texts()
        assert "Cancel" in texts() and "End" in texts() and sent == []
        instance.confirm(event)
        assert settle(lambda: P.ASKED in texts()), texts()
        assert [a[0] for a in sent] == [2]
        w.host.stop_all()


def test_a_control_call_opens_the_popup_and_every_row_fits_inside_it(tmp_path: Path) -> None:
    """``tess_shell call Processes open`` has no calling block (``Event.use`` is empty). The body
    is as wide as the list, and a name of the longest kind is cut: the numbers stay inside."""
    make(tmp_path, 1, "W" * 60, pages=10**7)
    make(tmp_path, 2, "busy", pages=20)
    shipped = SHIPPED.parent.parent
    names = ("Processes", "Processes_List")
    with running(
        "Processes { Count: 2 }",
        call_soon=LOOP.call_soon,
        extra={n: (shipped / n / f"{n}_Module.tdl").read_text() for n in names},
        extra_py={n: (shipped / n / f"{n}_Module.py").read_text() for n in names},
    ) as w:
        w.host.loaded["Processes"].instance.root = tmp_path
        w.host.call_action("Processes", "open", [])
        deadline = time.monotonic() + 5
        while w.manager.popups.current is None and time.monotonic() < deadline:
            LOOP.drain()
            w.flush()
            w.advance(16)
            time.sleep(0.005)
        op = w.manager.popups.current
        assert op is not None, w.log()[-1500:]
        for _ in range(3):
            w.advance(16)
        assert op.size[0] >= 420
        right = op.body.get("layout_x") + op.body.get("layout_width")
        nodes = [e.tre for e in op.view._flat() if e.tre is not None]
        texts = [n for n in nodes if n.get("kind") == "text"]
        for node in nodes:
            if node.get("kind") == "text" or node.get("label"):
                assert node.get("layout_x") + node.get("layout_width") <= right + 0.5

        def edges(said: Callable[[str], bool]) -> set[float]:
            return {n.get("layout_x") + n.get("layout_width") for n in texts if said(n.get("text"))}

        # both rows' numbers end at the same place, the name cut before them
        assert len(edges(lambda t: t == P.DASH)) == 1
        assert len(edges(lambda t: t.endswith("B"))) == 1
        assert {"Process", "CPU", "Memory"} <= {n.get("text") for n in texts}
        # the header stands over its columns; "Memory" has the 14 px mark of the order after it
        assert edges(lambda t: t == "CPU") == edges(lambda t: t == P.DASH)
        assert edges(lambda t: t == "Memory") == {e - 14 for e in edges(lambda t: t.endswith("B"))}
        w.host.stop_all()


def test_the_cpu_share_has_one_decimal_below_ten() -> None:
    shown = [P.cpu_text(v) for v in (-1, 0, 0.7, 7.3, 9.96, 37.4, 412, 12800)]
    assert shown == [P.DASH, "0.0 %", "0.7 %", "7.3 %", "10 %", "37 %", "412 %", "12800 %"]


def test_the_order_is_highest_first_and_a_tie_goes_by_memory_then_the_lower_pid() -> None:
    def read(at: float, ticks: dict[int, tuple[int, int]]) -> P.Reading:
        return P.Reading(
            at, {pid: P.Proc(pid, 2, "p", 1, t, rss, 1000) for pid, (t, rss) in ticks.items()}
        )

    before = read(0, {5: (0, 10), 6: (0, 20), 7: (0, 20), 8: (0, 1)})
    now = read(1, {5: (10, 10), 6: (10, 20), 7: (10, 20), 8: (90, 1)})
    assert [r.pid for r in P.top(now, before, 4, "CPU", 1000, TCK)] == [8, 6, 7, 5]
    assert [r.pid for r in P.top(now, before, 4, "Memory", 1000, TCK)] == [6, 7, 5, 8]


def test_the_data_names_the_order_in_effect_and_the_columns(tmp_path: Path) -> None:
    m = opened(tmp_path)
    assert m.ctx.opened[0]["sort"] == "MEMORY"  # no share is known at the first read
    assert m.ctx.opened[0]["show_cpu"] is True and m.ctx.opened[0]["show_header"] is True
    m.second()
    assert m.ctx.updates[-1]["sort"] == "CPU"
    by_memory = opened(tmp_path, Sort="Memory", Show_Cpu=False, Show_Header=False)
    by_memory.second()
    last = by_memory.ctx.updates[-1]
    assert (last["sort"], last["show_cpu"], last["show_header"]) == ("MEMORY", False, False)
