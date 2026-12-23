"""The Process list (Processes Module): the busiest processes read from ``/proc``, and ending one of
the user's own by its PID.

The pure parts (parsing, the scan, the share of CPU, the top N, the checks before a signal) are
plain functions; :class:`ProcessesMixin` is the module's state and actions. The shipped module
extends ``Module`` directly and keeps its ``@action`` methods.

What is read: ``stat``, ``statm`` and the owner of each ``/proc/<pid>`` folder; never a command
line, an environment or an open file. A process name is user data: it is shown on screen and never
logged; a log line carries a PID only.

The one place this module affects another process is :func:`end_process`: one PID, ``SIGTERM``
only, sent through a pidfd after the name and the start time are found unchanged and the owner is
the user. No code path here ends a process by a name, a pattern or a group.
"""

from __future__ import annotations

import heapq
import os
import signal
import threading
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

from tess_shell.modules.calls import caller_use
from tess_shell.modules.sampling import human_bytes

if TYPE_CHECKING:
    from tess_shell.modules.context import UseRecord
    from tess_shell.modules.ticks import Cancellable

POPUP = "Processes_Popup"
PROC = Path("/proc")
DASH = "\u2014"  # the em dash of a CPU share not yet known
MAX_NAME = 32
SORTS = ("CPU", "Memory")
SCOPES = ("User", "All")
DEFAULT_COUNT = 8
MAX_COUNT = 20
DEFAULT_TIMEOUT = 10

# the words of the result of an end request (shown on screen; they never hold a name)
ASKED = "Asked to end; it may take a moment"
GONE = "It already ended"
CHANGED = "That is a different process now"
NOT_OWN = "That process is not yours"
PROTECTED = "The shell needs that process"
DENIED = "Not permitted to end that process"
UNSUPPORTED = "Ending a process needs Linux 5.3 or later"


@dataclass(frozen=True, slots=True)
class Proc:
    """One process as one read of ``/proc`` saw it."""

    pid: int
    ppid: int
    name: str
    start: int  # clock ticks after boot: with the PID it tells one process from a later one
    ticks: int  # utime + stime
    rss: int  # bytes
    uid: int


@dataclass(frozen=True, slots=True)
class Reading:
    """A whole scan: when it was taken (a monotonic clock) and the processes it kept."""

    at: float
    procs: dict[int, Proc]


@dataclass(frozen=True, slots=True)
class Row:
    pid: int
    name: str
    cpu: float  # percent of one core, -1 when not known yet
    memory: int
    own: bool


def check_params(params: Mapping[str, Any]) -> None:
    """Raise ``ValueError`` (a message for the author) for a param out of its range."""
    count = params.get("Count", DEFAULT_COUNT)
    if isinstance(count, bool) or not isinstance(count, int | float) or not 1 <= count <= MAX_COUNT:
        raise ValueError(f"Count is 1 to {MAX_COUNT} rows")
    if params.get("Sort", "CPU") not in SORTS:
        raise ValueError("Sort is CPU or Memory")
    if params.get("Scope", "User") not in SCOPES:
        raise ValueError("Scope is User or All")
    timeout = params.get("Confirm_Timeout", DEFAULT_TIMEOUT)
    if isinstance(timeout, bool) or not isinstance(timeout, int | float) or timeout < 0:
        raise ValueError("Confirm_Timeout is seconds, 0 or more (0 is no timeout)")


# -- reading /proc --------------------------------------------------------------------------------


def parse_stat(text: str) -> tuple[str, int, int, int]:
    """``(name, ppid, ticks, start)`` from ``/proc/<pid>/stat``: ``ticks`` is ``utime + stime``.

    The name is between the first ``(`` and the *last* ``)`` (it may hold spaces and brackets);
    the fields after it are counted from the state (field 3 of ``proc(5)``)."""
    left, right = text.find("("), text.rfind(")")
    if left < 0 or right < left:
        raise ValueError("not a stat line")
    rest = text[right + 1 :].split()
    if len(rest) < 20:
        raise ValueError("a short stat line")
    return text[left + 1 : right], int(rest[1]), int(rest[11]) + int(rest[12]), int(rest[19])


def read_proc(root: Path, pid: int, page_size: int) -> Proc | None:
    """The process ``pid`` under ``root``, or ``None`` when it is gone or unreadable."""
    folder = root / str(pid)
    try:
        uid = folder.stat().st_uid
        name, ppid, ticks, start = parse_stat((folder / "stat").read_text(errors="replace"))
        rss = int((folder / "statm").read_text().split()[1]) * page_size
    except OSError, ValueError, IndexError:  # it ended between the listing and the read
        return None
    return Proc(pid, ppid, name, start, ticks, rss, uid)


def scan(root: Path, page_size: int, uid: int | None, clock: Callable[[], float]) -> Reading:
    """Every numeric folder of ``root``; with ``uid`` only that user's. One that disappears is
    left out."""
    at = clock()
    found: dict[int, Proc] = {}
    try:
        entries = os.listdir(root)
    except OSError:
        return Reading(at, found)
    for entry in entries:
        if not entry.isdigit():
            continue
        proc = read_proc(root, int(entry), page_size)
        if proc is not None and (uid is None or proc.uid == uid):
            found[proc.pid] = proc
    return Reading(at, found)


def cpu_percent(before: Proc | None, now: Proc, seconds: float, clk_tck: int) -> float:
    """The share of one core between two reads (over 100 on several cores); -1 when there is no
    earlier read of the *same* process (a reused PID has another start time) or no time passed."""
    if before is None or before.start != now.start or seconds <= 0 or clk_tck <= 0:
        return -1.0
    return max(now.ticks - before.ticks, 0) / clk_tck / seconds * 100.0


def top(
    now: Reading, before: Reading | None, count: int, sort: str, own_uid: int, clk_tck: int
) -> list[Row]:
    """The ``count`` busiest by ``sort``. With no earlier read there is no CPU yet, so the list is
    by memory whatever ``sort`` says. Only the top N are ordered (a partial selection)."""
    seconds = now.at - before.at if before is not None else 0.0
    rows = [
        Row(
            p.pid,
            p.name,
            cpu_percent(
                before.procs.get(p.pid) if before is not None else None, p, seconds, clk_tck
            ),
            p.rss,
            p.uid == own_uid,
        )
        for p in now.procs.values()
    ]
    if sort == "CPU" and before is not None:

        def key(r: Row) -> tuple[float, int, int]:
            return (max(r.cpu, 0.0), r.memory, -r.pid)

    else:

        def key(r: Row) -> tuple[float, int, int]:
            return (float(r.memory), 0, -r.pid)

    return heapq.nlargest(count, rows, key=key)


# -- what is shown --------------------------------------------------------------------------------


def clean_name(name: str) -> str:
    """The name as shown: control characters removed, at most ``MAX_NAME`` characters."""
    return "".join(c for c in name if c.isprintable())[:MAX_NAME]


def cpu_text(cpu: float) -> str:
    """``0.7 %``, ``7.3 %``, ``37 %``, ``412 %``: one decimal below 10; a dash when not known."""
    if cpu < 0:
        return DASH
    return f"{cpu:.1f} %" if round(cpu, 1) < 10 else f"{round(cpu)} %"


def row_label(row: Row) -> str:
    cpu = "unknown" if row.cpu < 0 else f"{round(row.cpu)} percent"
    return f"{clean_name(row.name)}, CPU {cpu}, memory {human_bytes(row.memory)}"


def row_data(row: Row, can_end: bool) -> dict[str, Any]:
    name = clean_name(row.name)
    return {
        "pid": row.pid,
        "name": name,
        "cpu": round(row.cpu, 1) if row.cpu >= 0 else -1,
        "memory": row.memory,
        "own": row.own,
        "can_end": row.own and can_end,
        "cpu_text": cpu_text(row.cpu),
        "memory_text": human_bytes(row.memory),
        "label": row_label(row),
        "end_label": f"End {name}",
    }


# -- ending one ------------------------------------------------------------------------------------


def can_pidfd() -> bool:
    return hasattr(os, "pidfd_open") and hasattr(signal, "pidfd_send_signal")


def protected(proc: Proc, own_pid: int, parent_pid: int) -> bool:
    """The shell itself, its parent, PID 1 and the user's service manager (the ``systemd`` that
    PID 1 started for the user). A test of a process already chosen, never a way to find one."""
    if proc.pid in (1, own_pid, parent_pid):
        return True
    return proc.ppid == 1 and proc.name == "systemd"


def end_process(
    pid: int,
    name: str,
    start: int,
    *,
    uid: int,
    own_pid: int,
    parent_pid: int,
    root: Path = PROC,
    page_size: int = 4096,
    open_fd: Callable[[int], int] | None = None,
    send: Callable[[int, int], None] | None = None,
    close: Callable[[int], None] = os.close,
) -> str:
    """Ask the process ``pid`` to end, if it is still the one that was listed. Returns one of the
    result texts (``ASKED``, ``GONE``, ``CHANGED``, ``NOT_OWN``, ``PROTECTED``, ``DENIED``,
    ``UNSUPPORTED``).

    The pidfd is opened first and the process is read after it, so the PID cannot be given to
    another process between the check and the signal. Exactly one ``SIGTERM`` goes out, to that
    pidfd, and only when the name and the start time equal the listed ones and the owner is
    ``uid``. A process that ignores it stays: nothing follows."""
    opener = open_fd or getattr(os, "pidfd_open", None)
    sender = send or getattr(signal, "pidfd_send_signal", None)
    if opener is None or sender is None:
        return UNSUPPORTED
    if pid <= 1 or pid in (own_pid, parent_pid):
        return PROTECTED
    try:
        fd = opener(pid)
    except ProcessLookupError:
        return GONE
    except OSError:
        return DENIED
    try:
        proc = read_proc(root, pid, page_size)
        if proc is None:
            return GONE
        if proc.name != name or proc.start != start:
            return CHANGED
        if proc.uid != uid:
            return NOT_OWN
        if protected(proc, own_pid, parent_pid):
            return PROTECTED
        try:
            sender(fd, signal.SIGTERM)
        except ProcessLookupError:
            return GONE
        except OSError:  # not permitted, or any other refusal of the kernel
            return DENIED
        return ASKED
    finally:
        close(fd)


# -- the module's state ---------------------------------------------------------------------------


class ProcessesMixin:
    """The popup's state and its actions. ``ctx`` is the module's context.

    While the popup is open a tick of each second starts one read on a thread of its own; the
    loop thread only receives the finished rows. A tick that finds the popup closed cancels
    itself, so a closed popup has no timer and reads nothing."""

    ctx: Any

    def __init__(self) -> None:
        self.root = PROC  # a test points it at a fake /proc
        self.state: dict[str, Any] = {}
        self.listed: dict[int, tuple[str, int]] = {}  # pid -> the name and start time listed
        self.before: Reading | None = None  # the previous read: the CPU share is the difference
        self.tick: Cancellable | None = None
        self.countdown: Cancellable | None = None
        self.left = 0
        self.busy = False  # a read is running
        self.generation = 0  # a read that finishes after a close is dropped
        self.page_size = os.sysconf("SC_PAGE_SIZE")
        self.clk_tck = os.sysconf("SC_CLK_TCK")
        self.uid = os.getuid()
        self.own_pid = os.getpid()
        self.parent_pid = os.getppid()
        self.clock: Callable[[], float] = time.monotonic

    def validate_use(self, use: UseRecord) -> None:
        check_params(use.params)

    def stop(self) -> None:
        self.generation += 1
        self.close_work()

    # -- open and close ------------------------------------------------------------------------

    def do_open(self, event: Any) -> None:
        use = caller_use(self.ctx, event)
        if use is None:
            return
        if self.state and self.ctx.is_popup_open(POPUP):
            self.ctx.close_popup(POPUP)  # the same press closes it
            self.close_work()
            return
        self.begin(use)  # also after a click away that the next tick has not seen yet

    def do_close(self, event: Any) -> None:
        if self.state:
            self.ctx.close_popup(POPUP)
            self.close_work()

    def begin(self, use: UseRecord) -> None:
        """Start a session: no earlier read (so no CPU yet), the first read at once."""
        self.close_work()
        self.generation += 1
        p = use.params
        self.state = {
            "use": use.key,
            "count": int(p.get("Count", DEFAULT_COUNT)),
            "sort": str(p.get("Sort", "CPU")),
            "scope": str(p.get("Scope", "User")),
            "show_cpu": bool(p.get("Show_Cpu", True)),
            "show_header": bool(p.get("Show_Header", True)),
            "by_cpu": False,  # the order in effect: no CPU share is known at the first read
            "timeout": int(p.get("Confirm_Timeout", DEFAULT_TIMEOUT)),
            "view": "LIST",
            "pending": 0,
            "message": "",
            "rows": [],
            "opened": False,
        }
        self.tick = self.ctx.on_tick("second", self.on_second)
        self.start_read()

    def close_work(self) -> None:
        """Stop the refresh and the confirmation timer; nothing is read until the next open."""
        if self.tick is not None:
            self.tick.cancel()
            self.tick = None
        self.stop_countdown()
        self.state = {}
        self.listed = {}
        self.before = None

    # -- the refresh ---------------------------------------------------------------------------

    def on_second(self) -> None:
        if not self.state or (self.state["opened"] and not self.ctx.is_popup_open(POPUP)):
            self.close_work()  # closed by a click away, Escape or a second press: stop at once
            return
        self.start_read()

    def start_read(self) -> None:
        if self.busy or not self.state:
            return
        self.busy = True
        generation, before = self.generation, self.before
        count, sort = self.state["count"], self.state["sort"]
        uid = self.uid if self.state["scope"] == "User" else None

        def work() -> None:
            try:
                now = scan(self.root, self.page_size, uid, self.clock)
                rows = top(now, before, count, sort, self.uid, self.clk_tck)
                shown = {r.pid: now.procs[r.pid] for r in rows}
            except Exception as exc:  # a failed read leaves the list as it was
                self.ctx.log.debug(f"could not read the processes ({type(exc).__name__})")
                self.ctx.call_soon(self.read_failed)
                return
            self.ctx.call_soon(lambda: self.deliver(generation, now, rows, shown))

        threading.Thread(target=work, name="processes-read", daemon=True).start()

    def read_failed(self) -> None:
        self.busy = False

    def deliver(
        self, generation: int, now: Reading, rows: list[Row], shown: dict[int, Proc]
    ) -> None:
        """On the loop thread: keep the read and show its rows (a stale one is dropped)."""
        self.busy = False
        if generation != self.generation or not self.state:
            return
        self.state["by_cpu"] = self.state["sort"] == "CPU" and self.before is not None
        self.before = now
        self.listed = {pid: (p.name, p.start) for pid, p in shown.items()}
        can_end = can_pidfd()
        self.state["rows"] = [row_data(r, can_end) for r in rows]
        if self.state["opened"]:
            self.refresh()
            return
        use = self.ctx.uses.get(self.state["use"])
        if use is not None:
            self.state["opened"] = True
            self.ctx.popup(POPUP, data=self.data(), use=use)

    def data(self) -> dict[str, Any]:
        s = self.state
        pending = int(s.get("pending", 0))
        return {
            "state": "CONFIRM" if s.get("view") == "CONFIRM" else "LIST",
            "rows": s.get("rows", []),
            "sort": "CPU" if s.get("by_cpu") else "MEMORY",
            "show_cpu": s.get("show_cpu", True),
            "show_header": s.get("show_header", True),
            "pending": pending,
            "pending_name": clean_name(self.listed.get(pending, ("", 0))[0]) if pending else "",
            "message": s.get("message", ""),
        }

    def refresh(self) -> None:
        if self.state and self.ctx.is_popup_open(POPUP):
            self.ctx.update_popup(POPUP, self.data())

    # -- ending one ----------------------------------------------------------------------------

    def do_end(self, event: Any, pid: int) -> None:
        """Ask first: the question names the process and the focus is on Cancel."""
        if not self.state or self.state.get("view") == "CONFIRM":
            return
        row = next((r for r in self.state["rows"] if r["pid"] == pid), None)
        if row is None or not row["can_end"] or pid not in self.listed:
            return
        self.state.update(view="CONFIRM", pending=pid, message="")
        self.refresh()
        self.ctx.announce(f"End {row['name']}, PID {pid}?", politeness="polite")
        self.start_countdown()

    def do_confirm(self, event: Any) -> None:
        if not self.state or self.state.get("view") != "CONFIRM":
            return
        pid = int(self.state.get("pending", 0))
        self.stop_countdown()
        listed = self.listed.get(pid)
        if listed is None:  # the row left the list since it was asked about
            self.finish(pid, GONE)
            return
        result = end_process(
            pid,
            listed[0],
            listed[1],
            uid=self.uid,
            own_pid=self.own_pid,
            parent_pid=self.parent_pid,
            root=self.root,
            page_size=self.page_size,
        )
        self.finish(pid, result)

    def finish(self, pid: int, result: str) -> None:
        self.state.update(view="LIST", pending=0, message=result)
        if result != ASKED:
            self.ctx.log.warning(f"ending PID {pid} was refused: {result}")
        self.refresh()
        self.ctx.announce(result, politeness="polite" if result == ASKED else "assertive")

    def do_cancel(self, event: Any) -> None:
        if not self.state:
            return
        self.stop_countdown()
        self.state.update(view="LIST", pending=0, message="")
        self.refresh()

    # -- the confirmation's timeout ------------------------------------------------------------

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
