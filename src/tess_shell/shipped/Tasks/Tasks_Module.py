"""The Tasks: the open windows as a row of buttons (Tasks Module). KWin has no call that lists
windows, so the list comes from the shell's own KWin script through ``ctx.windows``; this module
turns it into a row for each use and acts on a click with a one-shot script (``ctx.windows.
activate``, ``minimize`` and ``close_window``).

It subscribes to ``ctx.windows`` while it has a use (that is what turns the script's list on: with
no Tasks module the script sends no title, class or id) and to the current virtual desktop of
``/VirtualDesktopManager`` for ``desktop: CURRENT``. No timer, no thread of its own beyond one
worker that reads icon files (never the loop thread).

Keys sent, for each use and filtered for it (its ``monitor`` and ``desktop``): ``ready`` (the first
list has arrived and the script is answering), ``windows`` (a record per shown window, in the order
the windows were opened: ``id``, ``title``, ``app``, ``name`` (the application's ``Name`` from its
desktop entry, the desktop file name until it is read), ``icon``, ``active``, ``minimized``,
``attention``, ``label``) and ``has_windows``. A use with ``announce`` has the module say, politely,
with ``ctx.announce``, a window opened, closed or wanting attention. ``available`` is the
layer's: KWin is on the session bus. The icons and names come from ``ctx.icons`` on the worker and
are made again when the desktop's icon theme changes; until an icon is read a button shows the
shipped ``application-outline``.
"""

from __future__ import annotations

import json
import os
import stat
import time
from collections.abc import Mapping
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING, Any

from tess_shell import Module, action

if TYPE_CHECKING:
    from tess_shell.module import Event
    from tess_shell.modules.context import UseRecord
    from tess_shell.services.api import Subscription, WindowInfo

KWIN = "org.kde.KWin"
PATH = "/VirtualDesktopManager"
INTERFACE = "org.kde.KWin.VirtualDesktopManager"
FALLBACK_ICON = "mdi:application-outline"
MONITORS = ("THIS", "ALL")
DESKTOPS = ("CURRENT", "ALL")
GROUPS = ("NONE", "APP")


PINNED_MAX = 30  # the longest pinned list
SCROLLS = ("CYCLE", "NONE")
SCROLL_FOLD = 0.15  # seconds: a wheel burst inside it is one step
CLOSE_SETTLE = 3.0  # seconds KWin and the applications get before the result of a close is said
CLOSE_CHUNK = 64  # the most windows one close script names
POPUP = "Tasks_Menu_Popup"
MENU_WINDOWS = 12  # the windows a menu lists


def parse_pinned(text: object) -> tuple[list[str], list[str]]:
    """``(ids, refused)`` from the ``Pinned`` param, a comma separated list of desktop entry ids
    (``org.kde.dolphin, firefox``). An id is letters, digits and ``. _ - +``; anything else is
    refused (it is never started), a repeat is dropped, and the list stops at ``PINNED_MAX``."""
    ids: list[str] = []
    refused: list[str] = []
    for part in str(text or "").split(","):
        entry = part.strip()
        if not entry:
            continue
        bare = entry.removesuffix(".desktop")
        if not bare or not all(c.isascii() and (c.isalnum() or c in "._-+") for c in bare):
            refused.append(entry)
        elif bare not in ids and len(ids) < PINNED_MAX:
            ids.append(bare)
    return ids, refused


STATE_VERSION = 1
STATE_MAX = 64 * 1024  # bytes read from tasks.json


def state_path() -> Path:
    """``tasks.json`` in the shell's data folder: the pinned ids the user changed from an action."""
    base = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return Path(base) / "tesserae-shell" / "tasks.json"


def read_state(path: Path) -> tuple[list[str] | None, str]:
    """``(pins, problem)``: the pinned ids the file holds, or ``None`` when there is no file or it
    is not usable (``problem`` then says why, empty for no file). Every id is checked: the file is
    not trusted, and it holds ids only, never a window title."""
    try:
        # not through a link, and only a regular file (a FIFO would block the start), and not more
        # than STATE_MAX bytes: a file this module wrote holds up to 30 short ids
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except FileNotFoundError:
        return None, ""
    except OSError as exc:
        return None, f"cannot be read ({exc.strerror or exc})"
    with os.fdopen(fd, "rb") as handle:
        if not stat.S_ISREG(os.fstat(handle.fileno()).st_mode):
            return None, "it is not a regular file"
        raw_bytes = handle.read(STATE_MAX + 1)
    if len(raw_bytes) > STATE_MAX:
        return None, "it is too large"
    try:
        data = json.loads(raw_bytes.decode("utf-8"))
        raw = data["pins"]
        if data["version"] != STATE_VERSION or not isinstance(raw, list):
            return None, "it is not a file of this version"
        if not all(isinstance(x, str) for x in raw):
            return None, "a pin is not a text"
    except ValueError, KeyError, TypeError, RecursionError:
        return None, "it cannot be read"
    ids, refused = parse_pinned(",".join(raw))
    if refused:
        return None, "a pin is not a desktop entry id"
    return ids, ""


def write_state(path: Path, pins: list[str]) -> None:
    """The pins as a file with mode 600, all or nothing (a new temporary file, never through a
    link). Raises ``OSError``."""
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    info = path.parent.lstat()
    if stat.S_ISDIR(info.st_mode) and info.st_uid == os.getuid() and info.st_mode & 0o077:
        path.parent.chmod(0o700)  # a folder of ours that others could list: closed
    temporary = path.with_name(path.name + ".tmp")
    temporary.unlink(missing_ok=True)
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump({"version": STATE_VERSION, "pins": pins}, handle)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def app_key(app: str) -> str:
    """An application as windows and pins name it, compared without case or ``.desktop``."""
    return app.removesuffix(".desktop").casefold()


def label_of(window: WindowInfo, name: str = "") -> str:
    """The button's accessible name: the title and the application's name (``name``, from its
    desktop entry; the desktop file name when it is not known), the state in words."""
    app = name or window.app
    first = window.title or app
    text = f"{first}, {app}" if window.title and app else first
    for flag, words in (
        (window.active, "active"),
        (window.minimized, "minimized"),
        (window.attention, "wants attention"),
    ):
        if flag:
            text += f", {words}"
    return text


class Tasks(Module):
    def __init__(self) -> None:
        self.subs: list[Subscription] = []
        self.windows_sub: Subscription | None = None
        self.pool: ThreadPoolExecutor | None = None
        self.current = ""  # the current virtual desktop (an id), "" until it was read
        self.icons: dict[tuple[str, int], str] = {}  # (application, size) -> a reference
        self.pending: set[tuple[str, int]] = set()  # icons a worker is making
        self.generation = 0  # counts icon-theme changes: a result of an older one is dropped
        self.sent: dict[tuple[str, str], Any] = {}  # (use key, key) -> the last value sent
        self.shown: dict[str, list[str]] = {}  # use key -> the ids of its row, in order
        self.launchers: dict[str, list[str]] = {}  # use key -> the pinned launchers shown, in order
        self.names: dict[str, str] = {}  # application -> its desktop entry's Name
        self.naming: set[str] = set()  # names the worker is reading
        self.all_ids: set[str] = set()  # every window of the last list, whatever its row
        self.warned: set[str] = set()
        self.state_pins: list[str] | None = None  # the user's pins (tasks.json); None: the param
        self.state_file = state_path()
        self.groups: dict[str, dict[str, list[str]]] = {}  # use key -> entry id -> window ids
        self.apps_sub: Subscription | None = None  # the application index, once something is pinned
        self.menu_state: dict[str, Any] | None = None  # the open menu (use, entry, items, view)
        self.starting: dict[str, float] = {}  # pinned id -> when its start may be asked again
        self.recent: dict[str, int] = {}  # window id -> when it was last active (a counter)
        self.recent_clock = 0
        self.last_active = ""  # the window that was active in the last list
        self.wheel_sum = 0.0  # the wheel's deltas that did not make a step yet
        self.last_step = float("-inf")  # when the wheel last made a step (``Event.time``)
        self.closing: dict[str, Any] | None = None  # a group close whose result is not said yet
        self.closing_sub: Any = None

    # -- start and stop -------------------------------------------------------------------------

    def start(self) -> None:
        self.load_state()
        self.pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="tasks-icons")
        desktops = self.ctx.dbus.session().proxy(KWIN, PATH, INTERFACE)
        self.subs = [
            desktops.on_property_changed(self.desktop_changed),
            self.ctx.icons.on_theme_changed(self.theme_changed),
        ]
        if self.ctx.uses:
            self.subscribe()
        self.refresh()  # every use has a value before the first list

    def stop(self) -> None:
        for sub in self.subs:
            sub.cancel()
        self.subs = []
        self.unsubscribe()
        self.closing = None
        if self.closing_sub is not None:
            self.closing_sub.cancel()
            self.closing_sub = None
        if self.pool is not None:
            self.pool.shutdown(wait=False, cancel_futures=True)
            self.pool = None

    def validate_use(self, use: UseRecord) -> None:
        if use.params.get("monitor") not in MONITORS:
            raise ValueError(f"monitor must be one of {', '.join(MONITORS)}")
        if use.params.get("desktop") not in DESKTOPS:
            raise ValueError(f"desktop must be one of {', '.join(DESKTOPS)}")
        if use.params.get("Group", "NONE") not in GROUPS:
            raise ValueError(f"Group must be one of {', '.join(GROUPS)}")
        if use.params.get("scroll", "CYCLE") not in SCROLLS:
            raise ValueError(f"scroll must be one of {', '.join(SCROLLS)}")

    def use_added(self, use: UseRecord) -> None:
        self.subscribe()
        self.refresh()

    def use_removed(self, use: UseRecord) -> None:
        for pair in [p for p in self.sent if p[0] == use.key]:
            del self.sent[pair]
        self.shown.pop(use.key, None)
        if not self.ctx.uses:
            self.unsubscribe()  # the last use is gone: the script's list is turned off

    def subscribe(self) -> None:
        """Ask for the window list (the first subscriber turns the script's list on)."""
        if self.windows_sub is None:
            self.windows_sub = self.ctx.windows.on_changed(self.refresh)

    def unsubscribe(self) -> None:
        if self.windows_sub is not None:
            self.windows_sub.cancel()
            self.windows_sub = None

    # -- what changed ---------------------------------------------------------------------------

    def desktop_changed(self, values: Mapping[str, Any]) -> None:
        """The virtual desktop manager's properties (dbus thread)."""
        current = values.get("current")
        if isinstance(current, str) and current != self.current:
            self.current = current
            self.ctx.call_soon(self.refresh)

    def theme_changed(self) -> None:
        """The desktop's icon theme changed: every icon made before it came from the old one."""
        self.ctx.call_soon(self.theme_changed_on_loop)

    def theme_changed_on_loop(self) -> None:
        self.generation += 1
        self.icons.clear()
        self.names.clear()
        self.refresh()

    # -- icons (a worker thread) ----------------------------------------------------------------

    def icon(self, app: str, size: int) -> str:
        """The icon of an application, or the fallback while a worker is reading it."""
        key = (app, size)
        found = self.icons.get(key)
        if found is not None:
            return found
        if key not in self.pending and self.pool is not None:
            self.pending.add(key)
            try:
                self.pool.submit(self.resolve, key, self.generation)
            except RuntimeError:  # the pool was shut down: the module stopped
                self.pending.discard(key)
        return FALLBACK_ICON

    def resolve(self, key: tuple[str, int], generation: int) -> None:
        try:
            ref = self.ctx.icons.app_icon(key[0], key[1])
        except Exception:
            self.ctx.log.opt(exception=True).error(f"the icon of {key[0]} failed")
            ref = FALLBACK_ICON
        self.ctx.call_soon(lambda: self.resolved(key, generation, ref))

    def resolved(self, key: tuple[str, int], generation: int, ref: str) -> None:
        self.pending.discard(key)
        if generation == self.generation:
            self.icons[key] = ref
        self.refresh()

    def name(self, app: str) -> str:
        """What a person calls an application: the ``Name`` of its desktop entry, read on the
        worker with the icons; the desktop file name until it is read (or when it has no entry)."""
        found = self.names.get(app)
        if found is not None:
            return found
        if app and app not in self.naming and self.pool is not None:
            self.naming.add(app)
            try:
                self.pool.submit(self.resolve_name, app, self.generation)
            except RuntimeError:  # the pool was shut down: the module stopped
                self.naming.discard(app)
        return app

    def resolve_name(self, app: str, generation: int) -> None:
        try:
            name = self.ctx.icons.app_name(app)
        except Exception:
            self.ctx.log.opt(exception=True).error(f"the name of {app} failed")
            name = app
        self.ctx.call_soon(lambda: self.named(app, generation, name))

    def named(self, app: str, generation: int, name: str) -> None:
        self.naming.discard(app)
        if generation == self.generation:
            self.names[app] = name
        if name != app:
            self.refresh()

    # -- what is shown (loop thread) ------------------------------------------------------------

    def rows(self, use: UseRecord, windows: tuple[WindowInfo, ...]) -> list[dict[str, Any]]:
        params = use.params
        on_this_monitor = params.get("monitor") == "THIS"
        on_this_desktop = params.get("desktop") == "CURRENT"
        size = int(params.get("icon_size") or 18)
        out: list[dict[str, Any]] = []
        for window in windows:
            if on_this_monitor and window.output and window.output != use.monitor:
                continue
            if (
                on_this_desktop
                and self.current
                and window.desktops  # empty: on all desktops
                and self.current not in window.desktops
            ):
                continue
            name = self.name(window.app)
            out.append(
                {
                    "count": 1,
                    "id": window.id,
                    "title": window.title,
                    "app": window.app,
                    "name": name,
                    "icon": self.icon(window.app, size),
                    "active": window.active,
                    "minimized": window.minimized,
                    "attention": window.attention,
                    "label": label_of(window, name),
                }
            )
        if params.get("Group", "NONE") == "APP":
            out = self.grouped(use, out)
        else:
            self.groups[use.key] = {}
        return out

    def grouped(self, use: UseRecord, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """One entry for all the windows of one application (the first window's place): the
        entry's id is its first window's, ``count`` the windows, active when any is active, wanting
        attention when any does, minimized only when all are. A window with no application is its
        own entry. ``self.groups`` keeps each entry's window ids for the press."""
        entries: dict[str, dict[str, Any]] = {}
        members: dict[str, list[dict[str, Any]]] = {}
        out: list[dict[str, Any]] = []
        for row in rows:
            key = app_key(row["app"]) or f"window:{row['id']}"
            if key not in entries:
                entries[key] = dict(row)
                members[key] = [row]
                out.append(entries[key])
            else:
                members[key].append(row)
        groups: dict[str, list[str]] = {}
        for key, entry in entries.items():
            rows_of = members[key]
            groups[entry["id"]] = [r["id"] for r in rows_of]
            if len(rows_of) < 2:
                continue
            entry["count"] = len(rows_of)
            entry["title"] = entry["name"]  # the entry is the application, not one window
            entry["active"] = any(r["active"] for r in rows_of)
            entry["attention"] = any(r["attention"] for r in rows_of)
            entry["minimized"] = all(r["minimized"] for r in rows_of)
            states = [
                words
                for flag, words in (
                    (entry["active"], "active"),
                    (entry["minimized"], "minimized"),
                    (entry["attention"], "wants attention"),
                )
                if flag
            ]
            entry["label"] = ", ".join([entry["name"], f"{len(rows_of)} windows", *states])
        self.groups[use.key] = groups
        return out

    def warn_once(self, text: str) -> None:
        if text not in self.warned:
            self.warned.add(text)
            self.ctx.log.warning(text)

    def pinned_ids(self, use: UseRecord) -> list[str]:
        """The pinned ids: the user's own list (``tasks.json``, once an action changed it) or else
        the ``Pinned`` param of the use."""
        if self.state_pins is not None:
            return list(self.state_pins)
        ids, refused = parse_pinned(use.params.get("Pinned", ""))
        for entry in refused:
            self.warn_once(f"Tasks: the pinned id {entry!r} is not a desktop entry id: skipped")
        return ids

    def load_state(self) -> None:
        """Read the user's pins at start. A file that cannot be used is moved aside once (so the
        next change starts fresh) and the param is used."""
        pins, problem = read_state(self.state_file)
        if pins is not None:
            self.state_pins = pins
        elif problem:
            self.warn_once(f"Tasks: tasks.json is ignored: {problem}")
            try:
                os.replace(self.state_file, self.state_file.with_name("tasks.json.bad"))
            except OSError:
                pass

    def first_use(self) -> UseRecord | None:
        return next(iter(self.ctx.uses.values()), None)

    def current_pins(self) -> list[str]:
        use = self.first_use()
        return self.pinned_ids(use) if use is not None else []

    def set_pins(self, pins: list[str]) -> None:
        """Make ``pins`` the user's list, save it (a failure is told once; the next change
        retries) and show it."""
        self.state_pins = pins[:PINNED_MAX]
        try:
            write_state(self.state_file, self.state_pins)
        except OSError as exc:
            self.warn_once(f"Tasks: tasks.json could not be saved ({exc.strerror or exc})")
        self.refresh()

    def app_of(self, ident: Any) -> str:
        """The desktop entry id an action names: an id as written, or a window's application."""
        if not isinstance(ident, str):
            return ""
        window = self.window(ident)
        text = (window.app if window is not None else ident).removesuffix(".desktop")
        ids, refused = parse_pinned(text)
        return ids[0] if ids and not refused else ""

    def pinned_rows(
        self, use: UseRecord, rows: list[dict[str, Any]], size: int
    ) -> list[dict[str, Any]]:
        """The pinned launchers whose application has no window in this row: a button that starts
        the application. An id with no desktop entry is kept, disabled, with the id as its name."""
        ids = self.pinned_ids(use)
        if not ids:
            return []  # nothing pinned: the application index is not even asked for
        if self.apps_sub is None:  # the index may still be loading: show again when it is built
            self.apps_sub = self.ctx.apps.on_changed(self.refresh)
        open_apps = {app_key(row["app"]) for row in rows}
        known = self.ctx.apps.ready
        out: list[dict[str, Any]] = []
        for app in ids:
            if app_key(app) in open_apps:
                continue
            missing = known and self.ctx.apps.get(app) is None
            if missing:
                self.warn_once(f"Tasks: the pinned application {app} has no desktop entry")
            name = app if missing else self.name(app)
            out.append(
                {
                    "id": app,
                    "name": name,
                    "icon": self.icon(app, size),
                    "disabled": missing,
                    "label": f"{name}, not installed" if missing else f"Start {name}",
                }
            )
        return out

    def refresh(self) -> None:
        """Send each use what changed for it; a list that changes nothing sends nothing."""
        service = self.ctx.windows if self.windows_sub is not None else None
        windows = service.list() if service is not None else ()
        ready = service is not None and service.ready and service.available
        for use in list(self.ctx.uses.values()):
            rows = self.rows(use, windows)
            self.shown[use.key] = [row["id"] for row in rows]
            pinned = self.pinned_rows(use, rows, int(use.params.get("icon_size") or 18))
            self.launchers[use.key] = [row["id"] for row in pinned]
            values: dict[str, Any] = {
                "ready": ready,
                "windows": rows,
                "has_windows": bool(rows),
                "pinned": pinned,
                "has_pinned": bool(pinned),
            }
            asked = bool(use.params.get("announce"))
            said = self.announcement(use, ready, rows, windows) if asked else ""
            for key, value in values.items():
                if self.sent.get((use.key, key)) != value or (use.key, key) not in self.sent:
                    self.sent[(use.key, key)] = value
                    self.ctx.send(key, value, use=use)
            if said:
                self.ctx.announce(said, use=use)
        self.all_ids = {window.id for window in windows}
        self.note_active(windows)

    def note_active(self, windows: tuple[WindowInfo, ...]) -> None:
        """Remember which window was active last (a counter, no title): the wheel's first step into
        an entry goes to its most recently active window."""
        for window in windows:
            if window.active and window.id != self.last_active:
                self.last_active = window.id
                self.recent_clock += 1
                self.recent[window.id] = self.recent_clock
        if len(self.recent) > len(windows):
            self.recent = {k: v for k, v in self.recent.items() if k in self.all_ids}

    def announcement(
        self,
        use: UseRecord,
        ready: bool,
        rows: list[dict[str, Any]],
        windows: tuple[WindowInfo, ...],
    ) -> str:
        """What a use says aloud (Accessibility, rule 6, ``POLITE``): a window of its row that
        opened, closed or came to want attention, in one message (the first three events, then a
        count). Nothing for the first list, for a change of the active window (the desktop says
        that itself) or for a window that only left the row (another desktop or monitor):
        ``all_ids`` is the list of the whole shell before this one. It is said through the surface's
        window, not through a block, so the last window's closing is heard although the row is
        then hidden."""
        if not self.sent.get((use.key, "ready")) or not ready:
            return ""
        before = {row["id"]: row for row in self.sent.get((use.key, "windows"), [])}
        now = {row["id"]: row for row in rows}
        here = {window.id for window in windows}
        events: list[str] = []
        for window_id, row in now.items():
            if window_id not in before and window_id not in self.all_ids:
                events.append(f"{row['title'] or row['name']} opened")
            elif window_id in before and row["attention"] and not before[window_id]["attention"]:
                events.append(f"{row['title'] or row['name']} wants attention")
        for window_id, row in before.items():
            if window_id not in now and window_id not in here:
                events.append(f"{row['title'] or row['name']} closed")
        if len(events) > 3:
            events = [*events[:3], f"and {len(events) - 3} more"]
        return ", ".join(events)

    # -- the clicks (loop thread) ---------------------------------------------------------------

    def window(self, window_id: object) -> WindowInfo | None:
        for window in self.ctx.windows.list():
            if window.id == window_id:
                return window
        return None

    @action
    def activate(self, event: Event, id: str) -> None:
        """A click on a button: the active window is minimized, any other is activated
        (un-minimizing it). The row changes when KWin has acted and the script reports."""
        members = self.groups.get(event.use, {}).get(id, [id])
        if len(members) > 1:
            self.press_group(members)
            return
        window = self.window(id)
        if window is None:
            return
        if window.active and not window.minimized:
            self.ctx.windows.minimize(id)
        else:
            self.ctx.windows.activate(id)

    def press_group(self, members: list[str]) -> None:
        """A press on an entry of several windows: the first one, and each further press the next
        (round the group), so every window can be reached from the one button."""
        windows = [w for m in members if (w := self.window(m)) is not None]
        if not windows:
            return
        current = next((i for i, w in enumerate(windows) if w.active and not w.minimized), None)
        target = windows[0] if current is None else windows[(current + 1) % len(windows)]
        self.ctx.windows.activate(target.id)

    @action
    def pin(self, event: Event, id: str) -> None:
        """Pin an application (its desktop entry id, or the id of one of its windows): it stays in
        the row as a launcher while it has no window. Saved in `tasks.json`, which then wins over
        the `Pinned` param until `reset`."""
        app = self.app_of(id)
        pins = self.current_pins()
        if not app or app in pins or len(pins) >= PINNED_MAX:
            return
        self.set_pins([*pins, app])
        self.ctx.announce(f"{self.name(app)} pinned", politeness="polite")

    @action
    def unpin(self, event: Event, id: str) -> None:
        """Unpin an application."""
        app = self.app_of(id)
        pins = self.current_pins()
        if app and app in pins:
            self.set_pins([p for p in pins if p != app])
            self.ctx.announce(f"{self.name(app)} unpinned", politeness="polite")

    @action
    def move(self, event: Event, id: str, index: int) -> None:
        """Move a pinned launcher to a place (0 is the first) among the pinned ones."""
        app = self.app_of(id)
        pins = self.current_pins()
        if not app or app not in pins or isinstance(index, bool) or not isinstance(index, int):
            return
        target = min(max(index, 0), len(pins) - 1)
        if pins.index(app) == target:
            return
        pins.remove(app)
        pins.insert(target, app)
        self.set_pins(pins)
        self.ctx.announce(
            f"{self.name(app)}, position {target + 1} of {len(pins)}", politeness="polite"
        )

    def drag_allowed(self, use: UseRecord | None) -> bool:
        """Whether the use lets the user reorder its pinned launchers (``allow_reorder``)."""
        return use is not None and bool(use.params.get("allow_reorder", True))

    @action
    def reorder(self, event: Event, from_index: int, to_index: int) -> None:
        """The user dragged a pinned launcher to another place (or moved it with Alt and an arrow
        on an engine that does it itself, ``On_Reorder``): ``from_index`` and ``to_index`` count the
        launchers the row shows (0 is the first). The engine moves nothing: the pins are put in the
        new order here and the row follows. The launchers keep the places they had among the pins
        (a pinned application that has a window is not in the row, and stays where it was), the
        order is saved in ``tasks.json``, and the move is said, politely: the application's name
        and its place among the launchers. A stale index or an id that is not a pin changes
        nothing."""
        use = self.ctx.uses.get(event.use)
        if not self.drag_allowed(use):
            return
        row = list(self.launchers.get(event.use, []))
        for number in (from_index, to_index):
            if isinstance(number, bool) or not isinstance(number, int):
                return
        if not (0 <= from_index < len(row) and 0 <= to_index < len(row)) or from_index == to_index:
            self.ctx.log.debug("Tasks: a reorder that does not fit the row is ignored")
            return
        pins = self.current_pins()
        places = [i for i, pin in enumerate(pins) if pin in row]
        if len(places) != len(row) or [pins[i] for i in places] != row:
            self.ctx.log.debug("Tasks: a reorder of a row that is not the pinned list is ignored")
            return
        moved = row.pop(from_index)
        row.insert(to_index, moved)
        for place, pin in zip(places, row, strict=True):
            pins[place] = pin
        self.set_pins(pins)
        self.ctx.announce(
            f"{self.name(moved)}, position {to_index + 1} of {len(row)}", politeness="polite"
        )

    @action
    def reset(self, event: Event) -> None:
        """Forget the user's changes: the `Pinned` param's list is used again."""
        self.state_pins = None
        try:
            self.state_file.unlink(missing_ok=True)
            self.state_file.with_name("tasks.json.bad").unlink(missing_ok=True)
        except OSError as exc:
            self.warn_once(f"Tasks: tasks.json could not be removed ({exc.strerror or exc})")
        self.refresh()

    @action
    def pinned_key(self, event: Event, id: str) -> None:
        """A key on a pinned launcher: Alt+Left and Alt+Right move it one place."""
        if not event.alt or event.ctrl or event.meta or event.shift:
            return
        if event.key not in ("arrow_left", "arrow_right"):
            return
        use = self.ctx.uses.get(event.use)
        if not self.drag_allowed(use):
            return
        pins = self.current_pins()
        app = self.app_of(id)
        if app in pins:
            step = -1 if event.key == "arrow_left" else 1
            self.move(event, app, pins.index(app) + step)

    @action
    def launch(self, event: Event, id: str) -> None:
        """A press on a pinned launcher: start the application through the shell's application
        index, by its desktop entry id (never a string run as a command). Only an id of this
        module's own ``Pinned`` list is started."""
        use = self.ctx.uses.get(event.use)
        if use is None or id not in self.pinned_ids(use):
            return
        if not self.ctx.apps.ready:
            self.ctx.announce("Applications are still loading", politeness="polite")
            return
        if self.ctx.apps.get(id) is None:
            self.ctx.announce("That application is not installed", politeness="assertive")
            return
        now = time.monotonic()
        if self.starting.get(id, 0.0) > now:
            return  # a press on its way is enough: a double click starts it once
        self.starting[id] = now + 2.0

        def done(result: Any) -> None:
            self.starting.pop(id, None)
            if not getattr(result, "ok", True):
                self.ctx.announce(f"Could not start {self.name(id)}", politeness="assertive")

        self.ctx.apps.launch(id, use=event.use, on_done=done)

    @action
    def key(self, event: Event, id: str) -> None:
        """A key on a focused task: Delete closes its window (the middle click's keyboard twin);
        Menu, or Shift+F10, opens its menu; Up and Down move through the windows of a grouped button
        (the wheel's twin)."""
        if event.key == "context_menu" or (event.key == "f10" and event.shift):
            self.menu(event, id)
        elif event.key == "delete" and not (event.shift or event.ctrl or event.alt or event.meta):
            self.close(event, id)
        elif event.key in ("arrow_up", "arrow_down") and not (
            event.shift or event.ctrl or event.alt or event.meta
        ):
            self.cycle(event, id, 1 if event.key == "arrow_down" else -1)

    # -- the menu of a button (Tasks Parity > Context menu) -------------------------------------

    def menu_items(self, use: UseRecord, entry: str, pinned: bool) -> list[dict[str, Any]]:
        """The rows of the menu of an entry: for a button of several windows each window
        (Activate), then Pin or Unpin, and Close (or Start, for a pinned launcher with no window).
        An id says what it does; a window's id is checked again when it is chosen."""
        size = int(use.params.get("icon_size") or 18)
        members = [] if pinned else self.groups.get(use.key, {}).get(entry, [entry])
        windows = [w for m in members if (w := self.window(m)) is not None]
        app = self.app_of(entry)
        items: list[dict[str, Any]] = []
        if len(windows) > 1:
            for w in windows[:MENU_WINDOWS]:
                shown = w.title or self.name(w.app)
                items.append(
                    {"id": f"window:{w.id}", "name": shown, "icon": self.icon(w.app, size)}
                )
            items.append({"id": "rule", "name": "", "icon": "", "separator": True})
        if pinned and app and not (self.ctx.apps.ready and self.ctx.apps.get(app) is None):
            items.append({"id": "start", "name": f"Start {self.name(app)}", "icon": "mdi:play"})
        if app:
            pins = self.pinned_ids(use)
            if pinned and app in pins and self.drag_allowed(use):
                # the pointer path to a new place on every engine (a menu is operable by pointer,
                # keyboard and screen reader alike)
                if pins.index(app) > 0:
                    items.append({"id": "move_left", "name": "Move left", "icon": "mdi:arrow-left"})
                if pins.index(app) < len(pins) - 1:
                    items.append(
                        {"id": "move_right", "name": "Move right", "icon": "mdi:arrow-right"}
                    )
            if app in pins:
                items.append({"id": "unpin", "name": "Unpin", "icon": "mdi:pin-off"})
            elif len(pins) < PINNED_MAX:
                items.append({"id": "pin", "name": "Pin", "icon": "mdi:pin"})
        if windows:
            many = len(windows) > 1
            items.append(
                {
                    "id": "close_all" if many else "close",
                    "name": f"Close all {len(windows)} windows" if many else "Close",
                    "icon": "mdi:close",
                }
            )
        if items and items[-1]["id"] == "rule":
            items.pop()
        for item in items:
            item.setdefault("separator", False)  # the menu reads the key of every row
        return items

    def menu_data(self) -> dict[str, Any]:
        state = self.menu_state or {}
        return {
            "state": state.get("view", "LIST"),
            "title": state.get("title", ""),
            "items": state.get("items", []),
            "question": state.get("question", ""),
            "confirm_text": state.get("confirm_text", ""),
        }

    @action
    def menu(self, event: Event, id: str, pinned: bool = False) -> None:
        """A secondary click, the Menu key or Shift+F10 on a button: open its menu (a second one
        closes it). ``id`` is the button's: a window's, or a pinned application's."""
        use = self.ctx.uses.get(event.use)
        if use is None or not isinstance(id, str):
            return
        if self.ctx.is_popup_open(POPUP):
            self.ctx.close_popup(POPUP)
            self.menu_state = None
            return
        if pinned and id not in self.pinned_ids(use):
            return
        if not pinned and self.window(id) is None:
            return
        items = self.menu_items(use, id, bool(pinned))
        if not items:
            return
        app = self.app_of(id)
        title = self.name(app) if app else "Window"
        self.menu_state = {
            "use": use.key,
            "entry": id,
            "pinned": bool(pinned),
            "title": title,
            "items": items,
            "view": "LIST",
        }
        self.ctx.popup(POPUP, data=self.menu_data(), use=use, anchor=event.rect)

    def menu_show(self) -> None:
        if self.menu_state is not None and self.ctx.is_popup_open(POPUP):
            self.ctx.update_popup(POPUP, self.menu_data())

    def menu_close(self) -> None:
        self.menu_state = None
        self.ctx.close_popup(POPUP)

    @action
    def menu_choose(self, event: Event, id: str) -> None:
        """A row of the open menu. Only an id of the menu as it was built is acted on; a window
        that is gone since is skipped."""
        state = self.menu_state
        if state is None or not isinstance(id, str):
            return
        if id not in {i["id"] for i in state["items"]}:
            return
        use = self.ctx.uses.get(state["use"])
        if use is None:
            return self.menu_close()
        entry, pinned = state["entry"], state["pinned"]
        members = [] if pinned else self.groups.get(use.key, {}).get(entry, [entry])
        live = [m for m in members if self.window(m) is not None]
        if id.startswith("window:"):
            if id[len("window:") :] in live:
                self.ctx.windows.activate(id[len("window:") :])
            return self.menu_close()
        if id == "start":
            self.menu_close()
            return self.launch(replace(event, use=use.key), entry)
        if id in ("move_left", "move_right"):
            self.menu_close()
            pins = self.current_pins()
            app = self.app_of(entry)
            if app in pins and self.drag_allowed(use):
                self.move(event, app, pins.index(app) + (-1 if id == "move_left" else 1))
            return
        if id in ("pin", "unpin"):
            self.menu_close()
            return (self.pin if id == "pin" else self.unpin)(event, entry)
        if id in ("close", "close_all"):
            if len(live) > 1:
                # the question names the application and counts what this use shows, never a title;
                # only these ids are closed on a yes (a window that opened since is not)
                state["view"] = "CONFIRM"
                state["counted"] = list(live)
                state["question"] = f"Close {len(live)} windows of {state['title']}?"
                state["confirm_text"] = f"Close {len(live)} windows"
                self.menu_show()
                self.ctx.announce(state["question"], politeness="polite")
                return
            self.menu_close()
            for m in live:
                self.ctx.windows.close_window(m)

    @action
    def menu_confirm(self, event: Event) -> None:
        """Yes: ask the windows that were counted in the question, and are still open, to close,
        in one KWin script (never forced; a window that asks to save stays)."""
        state = self.menu_state
        if state is None or state.get("view") != "CONFIRM":
            return
        counted: list[str] = state.get("counted", [])
        open_now = {w.id for w in self.ctx.windows.list()}
        ids = [m for m in counted if m in open_now]
        use_key = state["use"]
        self.menu_close()
        if ids:
            self.close_group(use_key, ids)

    def close_group(self, use_key: str, ids: list[str]) -> None:
        """One script asks ``ids`` to close (a group over ``CLOSE_CHUNK`` is sent in more than one),
        and a second after ``CLOSE_SETTLE`` seconds says how many are still open. No retry."""
        for start in range(0, len(ids), CLOSE_CHUNK):
            self.ctx.windows.close_windows(ids[start : start + CLOSE_CHUNK])
        self.closing = {"use": use_key, "ids": list(ids), "at": time.monotonic()}
        if self.closing_sub is None:
            self.closing_sub = self.ctx.on_tick("second", self.closing_tick)

    def closing_tick(self) -> None:
        state = self.closing
        if state is None:
            return self.closing_end()
        open_now = {w.id for w in self.ctx.windows.list()}
        left = sum(1 for m in state["ids"] if m in open_now)
        if left and time.monotonic() - state["at"] < CLOSE_SETTLE:
            return
        self.closing_end()
        count = len(state["ids"])
        if left:
            verb = "is" if left == 1 else "are"
            text = f"{count} windows asked to close; {left} {verb} still open"
        else:
            text = f"{count} windows closed"
        self.ctx.announce(text, politeness="polite", use=state["use"])

    def closing_end(self) -> None:
        self.closing = None
        if self.closing_sub is not None:
            self.closing_sub.cancel()
            self.closing_sub = None

    @action
    def menu_cancel(self, event: Event) -> None:
        """No: the menu closes and nothing is sent to KWin (focus returns to the button)."""
        state = self.menu_state
        if state is not None and state.get("view") == "CONFIRM":
            self.menu_close()

    @action
    def close(self, event: Event, id: str) -> None:
        """A middle click: ask the window to close."""
        if len(self.groups.get(event.use, {}).get(id, [id])) > 1:
            return  # closing every window of an application needs a question first: not built
        if self.window(id) is not None:
            self.ctx.windows.close_window(id)

    def entry_windows(self, use_key: str, id: str) -> list[WindowInfo]:
        """The windows an entry stands for, in the order the list shows them."""
        members = self.groups.get(use_key, {}).get(id, [id])
        return [w for m in members if (w := self.window(m)) is not None]

    @action
    def scroll(self, event: Event, id: str, delta: float = 0) -> None:
        """The wheel over an entry (``scroll: CYCLE``): with two or more windows, one step to the
        next window (a step down) or the previous. Steps come at most once per ``SCROLL_FOLD``
        seconds: the events of a faster burst are folded into the first; a wheel that sends
        fractions adds them up to one notch. Over an entry of one window it does nothing."""
        use = self.ctx.uses.get(event.use)
        if use is None or use.params.get("scroll", "CYCLE") != "CYCLE":
            return
        if not isinstance(id, str) or isinstance(delta, bool) or not isinstance(delta, int | float):
            return
        if use.params.get("Group", "NONE") == "NONE":
            return self.row_scroll(
                event, delta
            )  # one button a window: the wheel goes round the row
        if not delta or delta != delta or len(self.entry_windows(event.use, id)) < 2:
            return
        if event.time - self.last_step < SCROLL_FOLD:
            return
        if self.wheel_sum * delta < 0:
            self.wheel_sum = 0.0  # the wheel turned back
        self.wheel_sum += delta
        if abs(self.wheel_sum) < 1:
            return
        step = 1 if self.wheel_sum > 0 else -1
        self.wheel_sum = 0.0
        self.last_step = event.time
        self.cycle(event, id, -step if use.params.get("scroll_reverse") else step)

    @action
    def row_scroll(self, event: Event, delta: float = 0) -> None:
        """The wheel over the row, or over a button with ``Group: NONE`` (the module's wheel before
        entries existed): activate the next (``delta`` > 0, a step down) or the previous window of
        the row, wrapping round, with no fold. ``scroll: NONE`` turns it off. With ``Group: APP``
        it does nothing between the buttons."""
        use = self.ctx.uses.get(event.use)
        if use is None or use.params.get("Group", "NONE") != "NONE":
            return
        if use.params.get("scroll", "CYCLE") != "CYCLE":
            return
        if (
            isinstance(delta, bool)
            or not isinstance(delta, int | float)
            or not delta
            or delta != delta
        ):
            return
        row = self.shown.get(event.use, [])
        if not row:
            return
        active = next(
            (i for i, window_id in enumerate(row) if (w := self.window(window_id)) and w.active),
            None,
        )
        step = 1 if delta > 0 else -1
        target = (0 if step > 0 else len(row) - 1) if active is None else (active + step) % len(row)
        self.ctx.windows.activate(row[target])

    @action
    def cycle(self, event: Event, id: str, step: int = 1) -> None:
        """Activate another window of an entry, in the order the list shows them: ``step`` places on
        from the active one (1 the next, -1 the previous), round the entry when ``scroll_wrap``
        (the default) and else stopping at its ends. An entry none of whose windows is active goes
        to its most recently active window first, whatever the step. A minimized window is
        restored (as a press does). One window or none: nothing."""
        use = self.ctx.uses.get(event.use)
        if use is None or not isinstance(id, str):
            return
        if isinstance(step, bool) or not isinstance(step, int | float) or not step or step != step:
            return
        windows = self.entry_windows(event.use, id)
        count = len(windows)
        if count < 2:
            return
        active = next((i for i, w in enumerate(windows) if w.active), None)
        if active is None:
            target = max(range(count), key=lambda i: self.recent.get(windows[i].id, 0))
        else:
            target = active + int(step)
            if use.params.get("scroll_wrap", True):
                target %= count
            elif not 0 <= target < count:
                return
        self.ctx.windows.activate(windows[target].id)
        if use.params.get("announce"):  # the application's name, never a window's title
            name = self.name(windows[target].app)
            self.ctx.announce(
                f"{name}, window {target + 1} of {count}", politeness="polite", use=use
            )
