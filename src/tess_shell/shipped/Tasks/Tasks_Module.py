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

import time
from collections.abc import Mapping
from concurrent.futures import ThreadPoolExecutor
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
        self.names: dict[str, str] = {}  # application -> its desktop entry's Name
        self.naming: set[str] = set()  # names the worker is reading
        self.all_ids: set[str] = set()  # every window of the last list, whatever its row
        self.warned: set[str] = set()
        self.groups: dict[str, dict[str, list[str]]] = {}  # use key -> entry id -> window ids
        self.apps_sub: Subscription | None = None  # the application index, once something is pinned
        self.starting: dict[str, float] = {}  # pinned id -> when its start may be asked again

    # -- start and stop -------------------------------------------------------------------------

    def start(self) -> None:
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
        ids, refused = parse_pinned(use.params.get("Pinned", ""))
        for entry in refused:
            self.warn_once(f"Tasks: the pinned id {entry!r} is not a desktop entry id: skipped")
        return ids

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
        """A key on a focused task: Delete closes its window (the middle click's keyboard twin)."""
        if event.key == "delete" and not (event.shift or event.ctrl or event.alt or event.meta):
            self.close(event, id)

    @action
    def close(self, event: Event, id: str) -> None:
        """A middle click: ask the window to close."""
        if len(self.groups.get(event.use, {}).get(id, [id])) > 1:
            return  # closing every window of an application needs a question first: not built
        if self.window(id) is not None:
            self.ctx.windows.close_window(id)

    @action
    def cycle(self, event: Event, delta: float = 0) -> None:
        """The wheel over a row: activate the next (``delta`` > 0, a step down) or the previous
        window of that row, wrapping round."""
        row = self.shown.get(event.use, [])
        if not row or not delta:
            return
        active = next(
            (i for i, window_id in enumerate(row) if (w := self.window(window_id)) and w.active),
            None,
        )
        step = 1 if delta > 0 else -1
        target = (0 if step > 0 else len(row) - 1) if active is None else (active + step) % len(row)
        self.ctx.windows.activate(row[target])
