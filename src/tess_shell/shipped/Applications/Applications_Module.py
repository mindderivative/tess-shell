"""The Applications module: the launcher (Applications Module). A text field over a list of the
installed applications; the list comes from ``ctx.apps`` (the shell's index of desktop entries,
built on a worker thread), the keys of the list reach this module from the field (``On_Key_Down``),
and a start goes through ``ctx.apps.launch``, which asks the Panel's window for an activation token
first.

Keys sent, for each use: ``ready``, ``query``, ``results`` (a record per row: ``id``, ``name``,
``comment``, ``icon``), ``selected`` (the selected row's index, 0 when the list changes),
``selected_id``, ``has_results``, ``row_count`` and ``message`` (the layout's comment says what
each is). Recents (Launcher Extras > Recents): the applications the user started and, opt-in, the
emoji the user chose are kept in ``recents.json`` of the state folder (``modules.recents``): an
empty query lists the pinned ones, then up to ``recents_count`` recent ones, then the rest by start
count; a recent row has ``recent`` true and says "Recent" in its detail line. What was started is
never logged. Each use has its own query and selection: two Panels on two outputs do not share them.
The icons come from ``ctx.icons.app_icon`` on one worker (never the loop thread) and are made again
when the desktop's icon theme changes; until one is read a row shows the shipped
``application-outline``. No timer.

Files, Categories and the grid (Launcher Extras > Files, Categories and Grid) are optional and
absent while off: with the default params none of ``modules.launcher_files``,
``launcher_categories`` or ``launcher_grid`` is imported and no thread, timer or watcher exists.
``Files`` (trigger ``/``) starts one bounded walk of ``files_dirs`` on its own thread at the first
``/`` query after the Panel opened and drops the list when the Panel closes; a path is never logged.
``Categories`` (trigger ``#``) groups the index by the entry's ``Categories``. ``layout: GRID``
draws the application rows as fixed-column rows (``grid_columns``) with the index math done here.
"""

from __future__ import annotations

import os
import shlex
import shutil
import subprocess
import threading
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import TYPE_CHECKING, Any, TypeIs

from tess_shell import Module, action
from tess_shell.modules import calculator, emoji, recents, web_search

if TYPE_CHECKING:
    from tess_shell.module import Event
    from tess_shell.modules.context import UseRecord
    from tess_shell.modules.ticks import Cancellable as TickSubscription
    from tess_shell.services.api import ActionInfo, AppInfo, LaunchResult, Subscription

FALLBACK_ICON = "mdi:application-outline"
CALC_ID = "calc:result"  # the id of the calculator's one row


def is_action(item: AppInfo | ActionInfo) -> TypeIs[ActionInfo]:
    """A desktop action (it has an ``action`` id); an application does not. (Module code does not
    import the service's classes at run time.)"""
    return hasattr(item, "action")


class LineItem:
    """One row of a dmenu list: a line the caller gave, shown as text only."""

    __slots__ = ("id", "name")

    def __init__(self, index: int, text: str) -> None:
        self.id, self.name = f"line:{index}", text


class Dmenu:
    """One dmenu session (IPC and CLI > Dmenu): the caller's lines, held in memory for this one use
    and never logged, written or kept; ``done(line)`` is called once, with the chosen line or with
    ``None`` when the user canceled."""

    __slots__ = ("done", "folded", "lines", "prompt")

    def __init__(self, lines: list[str], prompt: str, done: Callable[[str | None], None]) -> None:
        self.lines, self.prompt, self.done = lines, prompt, done
        self.folded = [line.casefold() for line in lines]

    def search(self, query: str, limit: int) -> list[LineItem]:
        """The lines every word of ``query`` is in, the start of the line first, then the start of a
        word, then anywhere; equal ranks keep the caller's order."""
        words = query.casefold().split()
        ranked: list[tuple[int, int]] = []
        for index, text in enumerate(self.folded):
            worst = 0
            for word in words:
                at = text.find(word)
                if at < 0:
                    worst = -1
                    break
                rank = 1 if at == 0 else 2 if not text[at - 1].isalnum() else 3
                worst = max(worst, rank)
            if worst >= 0:
                ranked.append((worst, index))
        ranked.sort()
        return [LineItem(i, self.lines[i]) for _, i in ranked[: max(limit, 0)]]


class EmojiItem:
    """One row of the Emoji provider (an emoji and its name), in the list with the applications'
    kind of rows."""

    __slots__ = ("char", "id", "name", "recent")

    def __init__(self, found: emoji.Emoji, recent: bool = False) -> None:
        self.char, self.name, self.recent = found.char, found.name, recent
        self.id = "emoji:" + found.char


class FileItem:
    """One row of the Files provider: a file or folder name and the folder it is in. The id is the
    name's place in this opening's list, never its path."""

    __slots__ = ("folder", "id", "is_dir", "name", "path")

    def __init__(self, index: int, name: str, folder: str, path: str, is_dir: bool) -> None:
        self.id, self.name, self.folder, self.path, self.is_dir = (
            f"file:{index}",
            name,
            folder,
            path,
            is_dir,
        )


class NoteItem:
    """A row that only says something (Files with no folder listed); Enter does nothing."""

    __slots__ = ("id", "name")

    def __init__(self, id: str, name: str) -> None:  # noqa: A002 - the row's own key
        self.id, self.name = id, name


class CategoryItem:
    """One row of the Categories provider: a category and how many applications it has."""

    __slots__ = ("count", "id", "name", "slug")

    def __init__(self, name: str, slug: str, count: int) -> None:
        self.id, self.name, self.slug, self.count = f"cat:{slug}", name, slug, count


WEB_ID = "web:search"
CMD_ID = "command:run"  # the id of the web search row
OPENER = "xdg-open"


def open_url(url: str) -> None:
    """Hand ``url`` to the desktop's opener: no shell, detached, nothing read back. Raises
    ``OSError`` when it cannot start."""
    subprocess.Popen(  # noqa: S603 - argv of two words; the URL is built by web_search
        [OPENER, "--", url],  # "--": an address is never read as an option
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )


# the providers built so far (Launcher Extras); the others are named in the spec and not built yet
PROVIDERS = (
    "Applications",
    "Pinned",
    "Actions",
    "Calculator",
    "Command",
    "Web",
    "Emoji",
    "Files",
    "Categories",
)
FILES_DEPTH, FILES_SCAN = 3, 20_000  # the defaults of ``files_depth`` and ``files_scan_max``
FILES_DEPTH_RANGE, FILES_SCAN_RANGE = (1, 6), (1_000, 200_000)
GRID_COLUMNS, GRID_COLUMNS_RANGE = 4, (2, 8)
LAYOUTS = ("LIST", "GRID")
PANEL_WIDTH = 456  # the field's and the list's width in the layout
GRID_GAP = 4  # between two cells of a row
FILES_NONE = "No folders to search: set files_dirs"
FILES_CUT = "List cut: more files not scanned"
FILES_WAIT = "Searching"
FOUND_SECONDS = 5.0  # how long a path lookup of a command's program is remembered
RERUN_SECONDS = 0.5  # after a command was started, Enter does nothing (a queued key repeat)
COMMAND_MAX = 500  # characters of a typed command line
PINNED_MAX = 30
RECENTS_DEFAULT = 5  # recent rows shown (``recents_count``)
RECENT_WORD = "Recent"  # the word a recent row says in its detail line


def pinned_of(text: object) -> list[str]:
    """The ``pinned`` param as desktop entry ids (with or without ``.desktop``), in order, without
    repeats, at most ``PINNED_MAX``. An id of anything but letters, digits and ``. _ - +`` is left
    out: it could name nothing, and it is never looked up."""
    out: list[str] = []
    for part in str(text or "").split(","):
        entry = part.strip()
        bare = entry.removesuffix(".desktop")
        if bare and all(c.isascii() and (c.isalnum() or c in "._-+") for c in bare):
            if entry not in out and len(out) < PINNED_MAX:
                out.append(entry)
    return out


def providers_of(text: object) -> list[str]:
    """The ``providers`` param as a list of provider names (``ValueError`` for an unknown one)."""
    names = [n.strip() for n in str(text or "Applications").split(",") if n.strip()]
    for name in names:
        if name not in PROVIDERS:
            raise ValueError(f"unknown provider {name!r} (one of {', '.join(PROVIDERS)})")
    return names or ["Applications"]


FIELD = "query"  # the ``Name`` of the text field in the layout
GRID_KEYS = ("arrow_left", "arrow_right", "arrow_up", "arrow_down", "home", "end")
MODIFIERS = ("ctrl", "alt", "meta")


class State:
    """What one use shows."""

    __slots__ = (
        "heard",
        "heard_message",
        "message",
        "calc",
        "pending",
        "query",
        "results",
        "selected",
        "sent",
        "web",
        "cmd",
        "dmenu",
        "emoji",
        "ran_at",
        "opening",
        "recent",
        "files",
        "listing",
        "cat",
        "grid",
        "open_failure",
        "walk_noted",
    )

    def __init__(self) -> None:
        self.query = ""
        # an application, a desktop action of one, an emoji, or a line of a dmenu
        self.results: list[
            AppInfo | ActionInfo | EmojiItem | LineItem | FileItem | NoteItem | CategoryItem
        ] = []
        self.calc: tuple[str, str] | None = None  # (shown result, expression) while ``=`` is typed
        self.web: tuple[str, str, str, str] | None = None  # (row name, host, keyword, text)
        self.cmd: tuple[str, list[str] | None] | None = None  # (row name, words or None: not found)
        self.dmenu: Dmenu | None = None  # a caller's list is shown (``tesserae-shell dmenu``)
        self.emoji = False  # the query is ``:words`` with Emoji on
        self.ran_at = 0.0  # when a command was last started (monotonic)
        self.opening = False  # an address is on its way to the opener: Enter again waits
        self.recent: set[str] = set()  # the ids of the application rows that are recent ones
        self.files = False  # the query is ``/words`` with Files on
        self.listing: Any = None  # the Files walk's names for this opening (``launcher_files``)
        self.cat = ""  # "rows" or "apps" while the query is a ``#`` one with Categories on
        self.grid = False  # the rows shown are drawn as a grid
        self.open_failure = "Could not open the web browser"
        self.walk_noted = False  # the end of the walk was logged
        self.selected = 0  # the index of the selected row
        self.message = ""  # "Could not start <name>"
        self.sent: dict[str, Any] = {}  # the last value sent, by key
        self.heard: str | None = None  # the id of the row last said (None: no row chosen yet)
        self.heard_message = ""  # the message last said (or there when the Panel was shown)
        self.pending = False  # a narrowed list's row waits for the next second to be said


class Applications(Module):
    def __init__(self) -> None:
        self.states: dict[str, State] = {}
        self.subs: list[Subscription] = []
        self.pool: ThreadPoolExecutor | None = None
        self.icons: dict[tuple[str, int], str] = {}  # (application, size) -> a reference
        self.pending: set[tuple[str, int]] = set()  # icons the worker is making
        self.generation = 0  # counts icon-theme changes: a result of an older one is dropped
        self.tick_sub: TickSubscription | None = None  # the second that says a narrowed list's row
        self.opener = open_url  # what opens an address (a test names its own)
        self.opener_there = shutil.which(OPENER) is not None
        self.warned_opener = False
        self.found: dict[str, tuple[float, bool]] = {}  # program -> (when looked up, found)
        self.engines: dict[str, tuple[str, dict[str, web_search.Engine]]] = {}  # use -> parsed
        self.recents = recents.Recents()  # the applications and emoji chosen, newest first
        self.recents_file: Path | None = None  # recents.json of the state folder
        self.recents_warned = False  # a write that failed is said once
        self.groups: dict[str, list[AppInfo]] | None = None  # the index by category, when asked
        self.dirs: dict[str, tuple[str, list[str]]] = {}  # use -> (files_dirs text, folders)
        self.hidden_sub: Subscription | None = None  # the Panel-hidden watch, once Files is used

    # -- start and stop -------------------------------------------------------------------------

    def start(self) -> None:
        self.pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="applications-icons")
        self.recents_file = recents.state_path()
        self.load_recents()
        self.subs = [
            self.ctx.apps.on_changed(self.index_changed),
            self.ctx.surface.on_shown(self.shown),
            self.ctx.icons.on_theme_changed(self.theme_changed),
        ]
        for use in self.ctx.uses.values():
            self.use_added(use)

    def stop(self) -> None:
        for sub in self.subs:
            sub.cancel()
        self.subs = []
        if self.hidden_sub is not None:
            self.hidden_sub.cancel()
            self.hidden_sub = None
        for state in self.states.values():
            self.drop_listing(state)
        if self.pool is not None:
            self.pool.shutdown(wait=False, cancel_futures=True)
            self.pool = None
        if self.tick_sub is not None:
            self.tick_sub.cancel()
            self.tick_sub = None

    def validate_use(self, use: UseRecord) -> None:
        rows = use.params.get("max_results")
        if isinstance(rows, bool) or not isinstance(rows, int | float) or rows < 1:
            raise ValueError(f"max_results is a number of rows, 1 or more, not {rows!r}")
        size = use.params.get("icon_size")
        if isinstance(size, bool) or not isinstance(size, int | float) or size <= 0:
            raise ValueError(f"icon_size is a size in pixels, above 0, not {size!r}")
        providers_of(use.params.get("providers", "Applications"))
        web_search.parse_engines(use.params.get("web_engines", ""))
        if not isinstance(use.params.get("pinned", ""), str):
            raise ValueError("pinned is desktop entry ids, comma separated")
        count = use.params.get("recents_count", RECENTS_DEFAULT)
        if (
            isinstance(count, bool)
            or not isinstance(count, int | float)
            or count != int(count)
            or not 0 <= count <= recents.MAX_ITEMS
        ):
            raise ValueError(
                f"recents_count is a whole number of rows, 0 to {recents.MAX_ITEMS}, not {count!r}"
            )
        if not isinstance(use.params.get("recents_emoji", False), bool):
            raise ValueError("recents_emoji is true or false")
        self.validate_extras(use)
        digits = use.params.get("calc_digits", 12)
        if isinstance(digits, bool) or not isinstance(digits, int | float) or not 6 <= digits <= 15:
            raise ValueError(f"calc_digits is 6 to 15 significant digits, not {digits!r}")

    def validate_extras(self, use: UseRecord) -> None:
        """The params of Files and the grid (Launcher Extras > Files, Categories and Grid): a wrong
        value is an error at load that names the param. Nothing is imported while they are left
        at their defaults."""
        params = use.params
        for name, (low, high), default in (
            ("files_depth", FILES_DEPTH_RANGE, FILES_DEPTH),
            ("files_scan_max", FILES_SCAN_RANGE, FILES_SCAN),
            ("grid_columns", GRID_COLUMNS_RANGE, GRID_COLUMNS),
        ):
            value = params.get(name, default)
            if (
                isinstance(value, bool)
                or not isinstance(value, int | float)
                or value != int(value)
                or not low <= value <= high
            ):
                raise ValueError(f"{name} is a whole number, {low} to {high}, not {value!r}")
        if not isinstance(params.get("files_hidden", False), bool):
            raise ValueError("files_hidden is true or false")
        layout = params.get("layout", "LIST")
        if not isinstance(layout, str) or layout.upper() not in LAYOUTS:
            raise ValueError(f"layout is LIST or GRID, not {layout!r}")
        dirs = params.get("files_dirs", "")
        if not isinstance(dirs, str):
            raise ValueError("files_dirs is folders, comma separated")
        if dirs.strip():
            from tess_shell.modules import launcher_files

            launcher_files.parse_dirs(dirs)

    def use_added(self, use: UseRecord) -> None:
        self.states.setdefault(use.key, State())
        self.refresh(use)

    def use_removed(self, use: UseRecord) -> None:
        state = self.states.pop(use.key, None)
        if state is not None:
            self.drop_listing(state)
        self.dirs.pop(use.key, None)

    # -- what changed ---------------------------------------------------------------------------

    def index_changed(self) -> None:
        """The index was built or built again, or a start changed the order: the grouping by
        category (made only when a ``#`` query asks for it) is made again at the next one."""
        self.groups = None
        self.list_changed()

    def list_changed(self) -> None:
        """What is shown is made again (the index, the icons or the recents changed)."""
        for use in list(self.ctx.uses.values()):
            self.refresh(use)

    def shown(self, use: UseRecord) -> None:
        """The Panel was shown: the list is made again if the folders are not watched, and the
        field takes the focus with its text selected, so typing starts a new search. Nothing said
        before is said again: the row and the message that are there now count as heard."""
        self.ctx.apps.refresh()
        state = self.states.get(use.key)
        if state is not None and state.message:
            state.message = ""
            self.send(use, "message", "")
        if state is not None:
            state.heard = state.results[state.selected].id if state.results else None
            state.heard_message = self.empty_text(state)
            state.pending = False
        self.ctx.surface.focus(FIELD, select_all=True, use=use)

    def theme_changed(self) -> None:
        """The desktop's icon theme changed (any thread): earlier icons are the old theme's."""
        self.ctx.call_soon(self.theme_changed_on_loop)

    def theme_changed_on_loop(self) -> None:
        self.generation += 1
        self.icons.clear()
        self.list_changed()

    # -- icons (a worker thread) ----------------------------------------------------------------

    def icon(self, app: str, size: int) -> str:
        """The icon of an application, or the fallback while the worker is reading it."""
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
        self.list_changed()

    # -- what is shown (loop thread) ------------------------------------------------------------

    def rows(self, use: UseRecord) -> int:
        return max(int(use.params.get("max_results") or 8), 1)

    def compute(self, use: UseRecord, state: State, keep: str | None = None) -> None:
        """Make the results of the use's query; ``keep`` is the id that stays selected if it is
        still there (the list changed under the user), else the first row is."""
        state.files, state.cat = False, ""
        if state.dmenu is not None:  # the caller's lines replace every provider
            state.calc = state.web = state.cmd = None
            state.emoji = False
            state.results = list(state.dmenu.search(state.query, self.rows(use)))
            state.selected = next((i for i, a in enumerate(state.results) if a.id == keep), 0)
            return
        state.recent = set()
        state.calc = self.calculation(use, state.query)
        state.cmd = None if state.calc is not None else self.command_of(use, state.query)
        state.web = (
            None if state.calc is not None or state.cmd else self.web_search(use, state.query)
        )
        if state.calc is not None or state.web is not None or state.cmd is not None:
            # a trigger shows only its own row
            state.results, state.selected = [], 0
            return
        if self.files_rows(use, state) or self.category_rows(use, state):
            state.emoji = False
            return
        symbols = self.emoji_rows(use, state.query)
        state.emoji = symbols is not None
        if symbols is not None:  # ``:smile``: only emoji, or none
            state.results = list(symbols)
            state.selected = next((i for i, a in enumerate(symbols) if a.id == keep), 0)
            return
        state.results = [
            *self.with_actions(use, state.query, self.apps_for(use, state.query, state))
        ]
        index = 0
        if keep is not None:
            index = next((i for i, a in enumerate(state.results) if a.id == keep), 0)
        state.selected = index

    # -- Files and Categories (Launcher Extras > Files, Categories and Grid) ---------------------

    def provider_on(self, use: UseRecord, name: str) -> bool:
        return name in providers_of(use.params.get("providers", "Applications"))

    def files_rows(self, use: UseRecord, state: State) -> bool:
        """``/words`` with ``Files`` on: the names under ``files_dirs`` that match, from this
        opening's list (the walk starts at the first such query). True when the query is a Files
        one (its rows, possibly none, are the only rows). Nothing is imported or started for any
        other query."""
        if not state.query.startswith("/") or not self.provider_on(use, "Files"):
            return False
        if not self.opener_there:
            if not self.warned_opener:
                self.warned_opener = True
                self.ctx.log.warning(f"the Files provider is off: {OPENER} is not installed")
            return False
        from tess_shell.modules import launcher_files

        state.files = True
        keep = state.results[state.selected].id if state.results else None
        text = state.query[1:].strip()
        folders = self.files_dirs(use)
        if not folders:
            state.results, state.selected = [NoteItem("files:none", FILES_NONE)], 0
            return True
        listing = state.listing
        if listing is None:
            listing = self.start_walk(use, state, folders)
        hits = launcher_files.search(listing, text, self.rows(use)) if text else []
        home = os.path.expanduser("~")
        state.results = [
            FileItem(h.index, h.name, launcher_files.shown_folder(h.folder, home), h.path, h.is_dir)
            for h in hits
        ]
        state.selected = next((i for i, a in enumerate(state.results) if a.id == keep), 0)
        return True

    def files_dirs(self, use: UseRecord) -> list[str]:
        """The use's ``files_dirs`` as absolute folders, parsed once (again when it changed)."""
        raw = str(use.params.get("files_dirs", "") or "")
        cached = self.dirs.get(use.key)
        if cached is None or cached[0] != raw:
            from tess_shell.modules import launcher_files

            cached = (raw, launcher_files.parse_dirs(raw) if raw.strip() else [])
            self.dirs[use.key] = cached
        return cached[1]

    def start_walk(self, use: UseRecord, state: State, folders: list[str]) -> Any:
        """Start the one walk of this opening of the Panel, on a thread of its own that ends with
        the walk (at most 1.5 seconds); the list lives in ``state`` until the Panel hides."""
        from tess_shell.modules import launcher_files

        listing = launcher_files.Listing()
        state.listing, state.walk_noted = listing, False
        if self.hidden_sub is None:
            self.hidden_sub = self.ctx.surface.on_hidden(self.panel_hidden)
        key = use.key
        depth = int(use.params.get("files_depth") or FILES_DEPTH)
        scan_max = int(use.params.get("files_scan_max") or FILES_SCAN)
        hidden = use.params.get("files_hidden") is True

        def notify() -> None:
            self.ctx.call_soon(lambda: self.walked(key, listing))

        thread = threading.Thread(
            target=launcher_files.walk,
            args=(listing, folders, depth, hidden, scan_max, notify),
            name="launcher-files",
            daemon=True,
        )
        thread.start()
        return listing

    def walked(self, key: str, listing: Any) -> None:
        """Loop thread: the walk added rows or ended."""
        use, state = self.ctx.uses.get(key), self.states.get(key)
        if use is None or state is None or state.listing is not listing:
            return
        if listing.done and not state.walk_noted:
            state.walk_noted = True
            if listing.failed:
                self.ctx.log.warning("files walk stopped")
            if listing.skipped:
                self.ctx.log.debug("folder not readable")
        self.refresh(use)

    def drop_listing(self, state: State) -> None:
        """Stop the walk and give the names back."""
        listing, state.listing = state.listing, None
        if listing is not None:
            listing.drop()

    def panel_hidden(self, use: UseRecord) -> None:
        """The Panel was hidden: the Files list is dropped, and a ``/`` query with it."""
        state = self.states.get(use.key)
        if state is None or state.listing is None:
            return
        self.drop_listing(state)
        if state.files:
            state.query, state.message = "", ""
            self.compute(use, state)
            self.refresh(use)

    def category_groups(self) -> dict[str, list[AppInfo]]:
        """The applications by category, in the index's order (most started first, then by name),
        made when the first ``#`` query asks and kept until the index changes."""
        from tess_shell.modules import launcher_categories

        if self.groups is None:
            every = self.ctx.apps.search("", 100_000)
            self.groups = launcher_categories.group(every, lambda a: a.categories)
        return self.groups

    def category_rows(self, use: UseRecord, state: State) -> bool:
        """``#`` with ``Categories`` on: ``#`` and ``#gam`` list the categories that have
        applications; ``#games`` followed by a space lists that category's applications, narrowed
        by what follows. Everything comes from the text of the field. True when the query is one."""
        if not state.query.startswith("#") or not self.provider_on(use, "Categories"):
            return False
        if not self.ctx.apps.ready:
            state.results, state.selected, state.cat = [], 0, "rows"
            return True
        from tess_shell.modules import launcher_categories

        keep = state.results[state.selected].id if state.results else None
        groups = self.category_groups()
        kind, name, text = launcher_categories.parse(state.query) or ("rows", None, "")
        state.cat = kind
        if kind == "rows":
            counts = {n: len(a) for n, a in groups.items()}
            state.results = [
                CategoryItem(n, launcher_categories.slug(n), counts[n])
                for n in launcher_categories.narrowed(counts, text)
            ]
        else:
            members = groups.get(name or "", [])
            if text:
                ranked = self.ctx.apps.search(text, 100_000)
                wanted = {a.id for a in members}
                members = [a for a in ranked if a.id in wanted]
            state.results = list(members[: self.rows(use)])
        state.selected = next((i for i, a in enumerate(state.results) if a.id == keep), 0)
        return True

    def emoji_rows(self, use: UseRecord, query: str) -> list[EmojiItem] | None:
        """The emoji rows for ``:words`` when ``Emoji`` is on (up to eight, from the shipped table);
        ``None`` when the query is not one. A lone ``:`` lists the recent emoji (up to
        ``recents_count``) when ``recents_emoji`` is on, else nothing; with words a recent emoji
        comes first among equal matches. A recent emoji row is marked."""
        if not query.startswith(":") or "Emoji" not in providers_of(
            use.params.get("providers", "Applications")
        ):
            return None
        chosen = self.recents.emoji if self.emoji_recents(use) else []
        words = emoji.query_of(query)
        if words is None:
            if query.strip() != ":" or not self.emoji_recents(use):
                return None
            known = emoji.by_char()
            shown = [known[c] for c in chosen if c in known]
            return [EmojiItem(found, True) for found in shown[: self.recents_count(use)]]
        return [EmojiItem(f, f.char in chosen) for f in emoji.search(words, prefer=chosen)]

    def recents_count(self, use: UseRecord) -> int:
        """The ``recents_count`` param: recent rows shown (0 is off: none shown, none kept)."""
        value = use.params.get("recents_count")
        return min(max(int(RECENTS_DEFAULT if value is None else value), 0), recents.MAX_ITEMS)

    def emoji_recents(self, use: UseRecord) -> bool:
        """Are recent emoji kept and shown by this use (the opt-in ``recents_emoji``, a count above
        0)? The Emoji provider has to be on as well, which the caller has checked."""
        return self.recents_count(use) > 0 and use.params.get("recents_emoji") is True

    def with_actions(
        self, use: UseRecord, query: str, apps: list[AppInfo]
    ) -> list[AppInfo | ActionInfo]:
        """``apps`` with the desktop actions that match ``query`` (``Actions`` on, a query typed):
        each action goes just under its own application's row, and one whose application is not
        in the list comes after the applications. At most ``max_results`` rows."""
        out: list[AppInfo | ActionInfo] = list(apps)
        if not query.strip() or "Actions" not in providers_of(use.params.get("providers", "")):
            return out
        limit = self.rows(use)
        found = self.ctx.apps.search_actions(query, limit)
        merged: list[AppInfo | ActionInfo] = []
        for app in apps:
            merged.append(app)
            merged.extend(a for a in found if a.app == app.id)
        shown = {a.id for a in merged}
        merged.extend(a for a in found if a.id not in shown)
        return merged[:limit]

    def apps_for(self, use: UseRecord, query: str, state: State | None = None) -> list[AppInfo]:
        """The applications for ``query``. On an empty query the pinned ones come first in the
        user's order (``Pinned`` on; an id that matches no entry is skipped with one debug line),
        then up to ``recents_count`` recent ones, newest first (one that is pinned shows once, as
        pinned; one with no entry any more is skipped), then the rest as the index ranks them.
        ``state.recent`` gets the ids of the recent rows."""
        limit = self.rows(use)
        found = self.ctx.apps.search(query, limit)
        if query.strip():
            return found
        pinned = self.pinned_apps(use)
        recent = self.recent_apps(use, {p.id for p in pinned})
        if not pinned and not recent:
            return found
        lead = [*pinned, *recent]
        taken = {a.id for a in lead}
        rest = [a for a in self.ctx.apps.search(query, limit + len(lead)) if a.id not in taken]
        shown = (lead + rest)[:limit]
        if state is not None:
            state.recent = {a.id for a in recent} & {a.id for a in shown}
        return shown

    def pinned_apps(self, use: UseRecord) -> list[AppInfo]:
        """The pinned applications that exist, in the user's order (``Pinned`` on)."""
        pinned: list[AppInfo] = []
        if "Pinned" not in providers_of(use.params.get("providers", "")):
            return pinned
        for entry in pinned_of(use.params.get("pinned", "")):
            app = self.ctx.apps.get(entry)
            if app is None:
                self.ctx.log.debug(f"pinned: {entry} matches no application")
            elif app.id not in {p.id for p in pinned}:
                pinned.append(app)
        return pinned

    def recent_apps(self, use: UseRecord, pinned: set[str]) -> list[AppInfo]:
        """Up to ``recents_count`` recently started applications, newest first, without the pinned
        ones. An id with no entry is skipped without a word and dropped at the next write. Nothing
        is judged before the index is built (every id would look gone)."""
        count = self.recents_count(use)
        found: list[AppInfo] = []
        if count <= 0 or not self.ctx.apps.ready:
            return found
        for entry in self.recents.apps:
            if len(found) >= count:
                break
            if entry in pinned:
                continue
            app = self.ctx.apps.get(entry)
            if app is None:
                self.recents.missing.add(entry)
            else:
                found.append(app)
        return found

    def command_of(self, use: UseRecord, query: str) -> tuple[str, list[str] | None] | None:
        """The command row for ``> command line`` (``Command`` on): ``(row name, words)``, with
        ``words`` ``None`` when the program is not found (the row says so and Enter does nothing).
        The line is split like a shell splits words (``shlex``: quotes and backslash escapes): no
        ``~``, ``$VAR``, pipe or pattern is expanded, and nothing is started here.
        ``None`` when there is no row (another query, an empty or
        unclosed line, control characters, too long)."""
        if not query.startswith(">") or "Command" not in providers_of(
            use.params.get("providers", "Applications")
        ):
            return None
        line = query[1:].strip()
        if not line or len(line) > COMMAND_MAX or not line.isprintable():
            return None
        try:
            words = shlex.split(line)
        except ValueError:
            return None
        if not words:
            return None
        program = words[0]
        if not self.program_found(program):
            return f"Not found: {program[:80]}", None
        return f"Run: {line}", words

    def program_found(self, program: str) -> bool:
        """Is ``program`` on the path, or an absolute path to an executable file? Remembered for
        a few seconds, so typing does not look at the path folders on every key (the service
        checks again when the command starts)."""
        now = time.monotonic()
        seen = self.found.get(program)
        if seen is not None and now - seen[0] < FOUND_SECONDS:
            return seen[1]
        if "/" in program:
            found = (
                program.startswith("/") and os.path.isfile(program) and os.access(program, os.X_OK)
            )
        else:
            found = shutil.which(program) is not None
        if len(self.found) >= 64:
            self.found.clear()
        self.found[program] = (now, found)
        return found

    def engines_of(self, use: UseRecord) -> dict[str, web_search.Engine]:
        """The use's engines, parsed once (again only when the param changed)."""
        raw = str(use.params.get("web_engines", "") or "")
        cached = self.engines.get(use.key)
        if cached is None or cached[0] != raw:
            cached = (raw, web_search.parse_engines(raw))
            self.engines[use.key] = cached
        return cached[1]

    def web_search(self, use: UseRecord, query: str) -> tuple[str, str, str, str] | None:
        """The web row for ``keyword text`` when ``Web`` is on, the keyword is one of the user's
        ``web_engines`` and the opener exists: ``(row name, engine, the URL)``. Nothing is
        requested here: the address only goes to the opener on Enter."""
        if "Web" not in providers_of(use.params.get("providers", "Applications")):
            return None
        if not self.opener_there:
            if not self.warned_opener:
                self.warned_opener = True
                self.ctx.log.warning(f"the Web provider is off: {OPENER} is not installed")
            return None
        found = web_search.match(query, self.engines_of(use))
        if found is None:
            return None
        engine, text = found
        return f"Search {engine.host} for {text}", engine.host, engine.keyword, text

    def calculation(self, use: UseRecord, query: str) -> tuple[str, str] | None:
        """The calculator's row for a query that starts with ``=`` (when the provider is on):
        ``(what is shown, the expression)``; ``None`` when there is no row (another query, or text
        that is not an expression). The text never reaches ``eval`` (``modules.calculator``)."""
        if not query.startswith("=") or "Calculator" not in providers_of(
            use.params.get("providers", "Applications")
        ):
            return None
        expression = query[1:].strip()
        try:
            result = calculator.evaluate(expression)
        except calculator.CalcError:
            return None
        if result.value is None:
            return calculator.NOT_A_NUMBER, expression
        digits = int(use.params.get("calc_digits") or 12)
        return calculator.show(result.value, digits), expression

    def send(self, use: UseRecord, key: str, value: Any) -> None:
        state = self.states[use.key]
        if key not in state.sent or state.sent[key] != value:
            state.sent[key] = value
            self.ctx.send(key, value, use=use)

    def empty_text(self, state: State) -> str:
        if not self.ctx.apps.ready:
            return ""
        if state.message:
            return state.message
        if state.files:
            return self.files_text(state)
        if state.results or state.calc is not None or state.web is not None or state.cmd:
            return ""
        return "No results" if state.query.strip() else "No applications found"

    def files_text(self, state: State) -> str:
        """What the Files list says under or instead of its rows: "Searching" while the walk runs
        and nothing matches yet, "List cut" when a limit ended the walk, "No results" at the end."""
        listing = state.listing
        cut = listing is not None and listing.done and listing.cut
        if state.results:
            return FILES_CUT if cut else ""
        if listing is not None and not listing.done:
            return FILES_WAIT
        if cut:
            return FILES_CUT
        return "No results" if state.query[1:].strip() and listing is not None else ""

    def refresh(self, use: UseRecord, settle: bool = False) -> None:
        """Send the use every value that differs from what it has (the first call sends all)."""
        state = self.states.get(use.key)
        if state is None:
            return
        keep = state.results[state.selected].id if state.results else None
        self.compute(use, state, keep)
        size = int(use.params.get("icon_size") or 24)
        show_comment = bool(use.params.get("show_comment", True))
        rows = [self.row_of(a, size, a.id in state.recent, show_comment) for a in state.results]
        if state.calc is not None:
            shown, expression = state.calc
            rows = [
                {
                    "id": CALC_ID, "name": shown, "comment": expression,
                    "icon": "mdi:calculator", "kind": "CALC", "recent": False,
                }
            ]  # fmt: skip
        if state.cmd is not None:
            rows = [
                {
                    "id": CMD_ID, "name": state.cmd[0], "comment": "Command",
                    "icon": "mdi:console-line", "kind": "COMMAND", "recent": False,
                }
            ]  # fmt: skip
        if state.web is not None:
            name, engine = state.web[0], state.web[1]
            rows = [
                {
                    "id": WEB_ID, "name": name, "comment": engine,
                    "icon": "mdi:web", "kind": "WEB", "recent": False,
                }
            ]  # fmt: skip
        chosen = rows[state.selected]["id"] if rows else ""
        message = self.empty_text(state)
        grid = self.grid_of(use, state, rows)
        state.grid = bool(grid)
        layout = str(use.params.get("layout") or "LIST").upper()
        values: dict[str, Any] = {
            "ready": self.ctx.apps.ready,
            "query": state.query,
            "results": rows,
            "selected": state.selected,
            "selected_id": chosen,
            "has_results": bool(rows),
            "row_count": len(rows),  # the layout multiplies it by ``density.row_height``
            "message": message,
            "layout": layout,
            "columns": self.columns(use),
            "as_grid": bool(grid),
            "grid": grid,
            **self.grid_sizes(use, len(grid)),
            "prompt": state.dmenu.prompt
            if state.dmenu is not None
            else str(use.params.get("placeholder") or ""),
            "mode": "FILES"
            if state.files
            else "CATEGORY"
            if state.cat
            else "CALC"
            if state.calc is not None
            else "COMMAND"
            if state.cmd is not None
            else "WEB"
            if state.web
            else "DMENU"
            if state.dmenu is not None
            else "EMOJI"
            if state.emoji
            else "SEARCH",
        }
        said = self.announcement(state, rows, chosen, message, settle)
        for key, value in values.items():
            self.send(use, key, value)
        if said:
            self.ctx.announce(said, use=use)

    # -- the grid (Launcher Extras > Files, Categories and Grid) ---------------------------------

    def columns(self, use: UseRecord) -> int:
        value = use.params.get("grid_columns")
        low, high = GRID_COLUMNS_RANGE
        return min(max(int(GRID_COLUMNS if value is None else value), low), high)

    def grid_sizes(self, use: UseRecord, row_count: int) -> dict[str, Any]:
        """The cell's width and height and the grid's height, from ``icon_size`` and the columns;
        0 for a list."""
        if not row_count:
            return {"cell_width": 0, "cell_height": 0, "grid_height": 0}
        columns = self.columns(use)
        size = int(use.params.get("icon_size") or 24)
        height = 2 * size + 40  # a large icon, one line of name and the cell's padding
        return {
            "cell_width": (PANEL_WIDTH - (columns - 1) * GRID_GAP) // columns,
            "cell_height": height,
            "grid_height": row_count * (height + GRID_GAP),
        }

    def grid_of(self, use: UseRecord, state: State, rows: list[dict[str, Any]]) -> list[Any]:
        """The rows as fixed-column rows (``layout: GRID``): each is ``{id, cells}``, the cells
        being the rows, with ``selected`` said for the one chosen. Empty (a list is drawn) for
        ``LIST``, and for any rows that are not applications: the triggered providers' and the
        category rows stay a list."""
        if str(use.params.get("layout") or "LIST").upper() != "GRID" or not rows:
            return []
        if state.files or state.cat == "rows" or state.dmenu is not None:
            return []
        if state.calc is not None or state.cmd is not None or state.web is not None or state.emoji:
            return []
        from tess_shell.modules import launcher_grid

        cells = [{**row, "selected": i == state.selected} for i, row in enumerate(rows)]
        return [
            {"id": f"row:{n}", "cells": line}
            for n, line in enumerate(launcher_grid.chunk(cells, self.columns(use)))
        ]

    def row_of(
        self,
        item: AppInfo | ActionInfo | EmojiItem | LineItem | FileItem | NoteItem | CategoryItem,
        size: int,
        recent: bool = False,
        show_comment: bool = True,
    ) -> dict[str, Any]:
        if isinstance(item, LineItem):
            return {
                "id": item.id,
                "name": item.name,
                "comment": "",
                "icon": "mdi:circle-small",
                "kind": "LINE",
                "recent": False,
            }
        if isinstance(item, FileItem):
            return {
                "id": item.id,
                "name": item.name,
                "comment": item.folder,
                "icon": "mdi:folder-outline" if item.is_dir else "mdi:file-outline",
                "kind": "FILE",
                "recent": False,
            }
        if isinstance(item, NoteItem):
            return {
                "id": item.id,
                "name": item.name,
                "comment": "",
                "icon": "mdi:folder-alert-outline",
                "kind": "FILE",
                "recent": False,
            }
        if isinstance(item, CategoryItem):
            plural = "application" if item.count == 1 else "applications"
            return {
                "id": item.id,
                "name": item.name,
                "comment": f"{item.count} {plural}",
                "icon": "mdi:shape-outline",
                "kind": "CATEGORY",
                "recent": False,
            }
        if isinstance(item, EmojiItem):
            return {
                "id": item.id,
                "name": f"{item.char}  {item.name}",
                "comment": RECENT_WORD if item.recent else "",
                "icon": "mdi:emoticon-outline",
                "kind": "EMOJI",
                "recent": item.recent,
            }
        if is_action(item):
            return {
                "id": item.id,
                "name": f"{item.app_name}: {item.name}",
                "comment": item.app_name,
                "icon": self.icon(item.app, size),
                "kind": "ACTION",
                "recent": False,
            }
        detail = item.generic_name or item.comment
        if recent:  # said in words, not by a color: "Recent", then the usual detail if it shows
            detail = f"{RECENT_WORD}, {detail}" if detail and show_comment else RECENT_WORD
        return {
            "id": item.id,
            "name": item.name,
            "comment": detail,
            "icon": self.icon(item.id, size),
            "kind": "APP",
            "recent": recent,
        }

    def announcement(
        self, state: State, rows: list[dict[str, Any]], chosen: str, message: str, settle: bool
    ) -> str:
        """The words this refresh says aloud (Accessibility, rule 6, ``POLITE``), or ``""``: a new
        message ("No results", "Could not start <name>") at once; a selected row that is not the
        one last said, as ``Name, 2 of 8``: at once when the user moved the selection, and when the
        list narrowed under typing (``settle``) at the next second, so typing is not one
        announcement a key. The first row of a list nobody has heard is not said (``heard`` is
        ``None`` until one is chosen)."""
        if message != state.heard_message:
            state.heard_message = message
            if message:
                return message
        if not chosen:
            return ""
        if state.heard is None:
            state.heard = chosen
            return ""
        if chosen == state.heard:
            return ""
        if settle:
            state.pending = True
            if self.tick_sub is None:
                self.tick_sub = self.ctx.on_tick("second", self.settled)
            return ""
        state.heard, state.pending = chosen, False
        name = rows[state.selected]["name"]
        return f"{name}, {state.selected + 1} of {len(rows)}"

    def settled(self) -> None:
        """Loop thread, the second after the list narrowed under typing: say the row now chosen
        if it is not the one last said, and stop the tick."""
        if self.tick_sub is not None:
            self.tick_sub.cancel()
            self.tick_sub = None
        for key, state in list(self.states.items()):
            use = self.ctx.uses.get(key)
            if state.pending and use is not None:
                state.pending = False
                self.refresh(use)

    def use_of(self, event: Event) -> tuple[UseRecord, State] | None:
        use = self.ctx.uses.get(event.use)
        state = self.states.get(event.use)
        return (use, state) if use is not None and state is not None else None

    # -- the field and the list (loop thread) ---------------------------------------------------

    @action
    def search(self, event: Event, text: str = "") -> None:
        """Typing in the field: the list narrows and the first row is selected."""
        found = self.use_of(event)
        if found is None:
            return
        use, state = found
        state.query, state.message = text, ""
        self.compute(use, state)
        self.refresh(use, settle=True)
        # what a trigger row holds (a command, a web search, a sum) is never logged
        trigger = "a command" if state.cmd else "a web search" if state.web else "a calculation"
        shown = repr(text) if not (state.cmd or state.web or state.calc) else trigger
        if state.files:
            shown = "a file search"  # a name typed here is never logged
        if state.dmenu is not None:
            shown = "a dmenu query"  # the caller's lines and what is typed are never logged
        self.ctx.log.debug(f"search {shown}: {len(state.results)} results")

    def move(self, use: UseRecord, state: State, step: int, wrap: bool) -> None:
        """Move the selection by ``step`` rows; a single step wraps round the ends, a page stops
        at them."""
        count = len(state.results)
        if not count:
            return
        target = state.selected + step
        state.selected = target % count if wrap else min(max(target, 0), count - 1)
        self.refresh(use)
        if state.dmenu is None and not state.files:  # a dmenu line or a file name is never logged
            self.ctx.log.debug(f"selected {state.results[state.selected].name}")

    @action
    def key(self, event: Event) -> None:
        """``On_Key_Down`` of the field (it comes before the field acts, which it does whatever
        this does): the list's keys are moved from it, and Escape is the module's (clear, then
        hide). A key this module uses goes no further, so the Panel's own Escape does not also
        hide a Panel that was only cleared."""
        found = self.use_of(event)
        if found is None or event.key is None:
            return
        use, state = found
        if (
            len(event.key) > 1
        ):  # a named key tells a log the keys arrive; a character is never logged
            self.ctx.log.debug(f"key {event.key}")
        if any(getattr(event, name) for name in MODIFIERS):
            return  # Ctrl, Alt or Meta with a key is the user's shortcut, not the list's
        page = self.rows(use)
        if state.grid and event.key in GRID_KEYS and state.results:
            from tess_shell.modules import launcher_grid

            state.selected = launcher_grid.step(
                state.selected, len(state.results), event.key, self.columns(use)
            )
            self.refresh(use)
        elif event.key == "arrow_down":
            self.move(use, state, 1, True)
        elif event.key == "arrow_up":
            self.move(use, state, -1, True)
        elif event.key == "page_down":
            self.move(use, state, page, False)
        elif event.key == "page_up":
            self.move(use, state, -page, False)
        elif event.key == "escape" and state.dmenu is not None:
            self.dmenu_cancel(use, state)  # Escape leaves a dmenu at once
        elif event.key == "escape":
            if state.query:
                state.query, state.message = "", ""
                self.compute(use, state)
                self.refresh(use, settle=True)
                self.ctx.log.debug("escape: the field is cleared")
            else:
                self.ctx.log.debug("escape: the panel hides")
                self.ctx.surface.hide(use)
        else:
            return
        event.stop()

    @action
    def launch_selected(self, event: Event) -> None:
        """Enter in the field: start the selected row."""
        found = self.use_of(event)
        if found is None:
            return
        use, state = found
        if state.calc is not None:
            self.copy_result(use, state)
        elif state.cmd is not None:
            self.run_command(use, state)
        elif time.monotonic() - state.ran_at < RERUN_SECONDS:
            return  # a key repeat queued behind the Enter that started a command
        elif state.web is not None:
            self.open_web(use, state)
        elif state.results:
            self.start_item(use, state, state.results[state.selected])

    @action
    def launch(self, event: Event, id: str) -> None:
        """A click on a row: start that application."""
        found = self.use_of(event)
        if found is None:
            return
        use, state = found
        if id == CALC_ID and state.calc is not None:
            self.copy_result(use, state)
            return
        if id == CMD_ID and state.cmd is not None:
            self.run_command(use, state)
            return
        if id == WEB_ID and state.web is not None:
            self.open_web(use, state)
            return
        item = next((a for a in state.results if a.id == id), None)
        if item is not None:
            self.start_item(use, state, item)

    def start_item(
        self,
        use: UseRecord,
        state: State,
        item: AppInfo | ActionInfo | EmojiItem | LineItem | FileItem | NoteItem | CategoryItem,
    ) -> None:
        """Enter or a click on a row: a dmenu line is the answer, a category opens its
        applications, a file goes to the opener, anything else is started."""
        if isinstance(item, NoteItem):
            return
        if isinstance(item, CategoryItem):
            state.query, state.message = f"#{item.slug} ", ""
            self.compute(use, state)
            self.refresh(use)
        elif isinstance(item, FileItem):
            self.open_file(use, state, item)
        elif isinstance(item, LineItem):
            self.dmenu_choose(use, state, item)
        elif isinstance(item, EmojiItem):
            self.copy_text(use, item.char, "Could not copy the emoji", remember=item.char)
        else:
            self.start_app(use, item)

    # -- dmenu (the shell's ``Dmenu`` command; IPC and CLI > Dmenu) -----------------------------

    def dmenu_open(
        self, use_key: str, lines: list[str], prompt: str, done: Callable[[str | None], None]
    ) -> bool:
        """Show ``lines`` in the use's Panel in place of the applications (a plain method of the
        shell's own command, not an ``@action``: ``call`` cannot reach it). False when a dmenu is
        open already or the use is not there. The lines are never logged."""
        use = self.ctx.uses.get(use_key)
        state = self.states.get(use_key)
        if use is None or state is None or state.dmenu is not None:
            return False
        state.dmenu = Dmenu(lines, prompt, done)
        state.query, state.message = "", ""
        state.heard = None
        self.compute(use, state)
        self.refresh(use)
        return True

    def dmenu_end(self, use_key: str) -> None:
        """The session is over (the shell hid the Panel or gave up): back to the applications with
        the field cleared. ``done`` is not called: whoever ends it has answered already."""
        use = self.ctx.uses.get(use_key)
        state = self.states.get(use_key)
        if use is None or state is None or state.dmenu is None:
            return
        state.dmenu = None
        state.query, state.message = "", ""
        self.compute(use, state)
        self.refresh(use)

    def dmenu_choose(self, use: UseRecord, state: State, item: LineItem) -> None:
        session = state.dmenu
        if session is None:
            return
        self.dmenu_end(use.key)
        session.done(item.name)
        self.ctx.surface.hide(use)

    def dmenu_cancel(self, use: UseRecord, state: State) -> None:
        session = state.dmenu
        if session is None:
            return
        self.dmenu_end(use.key)
        session.done(None)
        self.ctx.surface.hide(use)

    def copy_result(self, use: UseRecord, state: State) -> None:
        """Enter on the calculator's row: the result goes to the clipboard as text (the engine's
        text path; the write can wait up to two seconds, so it runs on the worker), the field is
        cleared and the Panel hides. Nothing is kept. "Not a number" is not copied."""
        assert state.calc is not None
        if state.calc[0] != calculator.NOT_A_NUMBER:
            self.copy_text(use, state.calc[0], "Could not copy the result")

    def copy_text(self, use: UseRecord, text: str, failure: str, remember: str = "") -> None:
        """``text`` goes to the clipboard as text (the engine's text path; the write can wait up to
        two seconds, so it runs on the worker); on success the field is cleared and the Panel
        hides, else ``failure`` is the message. ``remember`` is a chosen emoji, kept as a recent
        one after a successful copy (never the calculator's result)."""
        if self.pool is None:
            return
        try:
            port = self.ctx.clipboard
            ok_port = port.available
        except Exception:
            port, ok_port = None, False

        def work() -> None:
            ok = bool(ok_port and port is not None and port.write_text(text))
            self.ctx.call_soon(lambda: self.copied(use, ok, failure, remember))

        try:
            self.pool.submit(work)
        except RuntimeError:  # the module stopped
            return

    def run_command(self, use: UseRecord, state: State) -> None:
        """Enter on the command row: the words go to the shell's starter as they are (no shell, from
        the home folder, detached), then the field is cleared and the Panel hides. A row that says
        "Not found" does nothing. The line is neither logged nor kept."""
        assert state.cmd is not None
        words = state.cmd[1]
        if words is None:
            return
        self.ctx.apps.run(words)
        state.ran_at = time.monotonic()
        state.query, state.message = "", ""
        self.compute(use, state)
        self.refresh(use)
        self.ctx.surface.hide(use)

    def open_web(self, use: UseRecord, state: State) -> None:
        """Enter on the web row: the address goes to the desktop's opener, once, and only now (the
        text leaves the machine for the engine the user wrote, never while typing). The field is
        cleared and the Panel hides; nothing is kept."""
        assert state.web is not None
        if self.pool is None or state.opening:
            return  # a second Enter waits for the first
        engine = self.engines_of(use).get(state.web[2])
        if engine is None:
            return
        url = web_search.url_of(engine, state.web[3])  # built now, on Enter, and not before
        state.opening = True
        state.open_failure = "Could not open the web browser"

        def work() -> None:
            try:
                self.opener(url)
                ok = True
            except OSError:
                ok = False
            self.ctx.call_soon(lambda: self.opened(use, ok))

        try:
            self.pool.submit(work)
        except RuntimeError:  # the module stopped
            state.opening = False
            return

    def open_file(self, use: UseRecord, state: State, item: FileItem) -> None:
        """Enter on a file row: the path goes to the desktop's opener as one argument (a file opens
        in its default application, a folder in the file manager). Not recorded, not counted, not
        logged. The field is cleared and the Panel hides when the opener started."""
        if self.pool is None or state.opening:
            return
        path = item.path
        state.opening = True
        state.open_failure = "Could not open the file"

        def work() -> None:
            try:
                self.opener(path)
                ok = True
            except OSError:
                ok = False
            self.ctx.call_soon(lambda: self.opened(use, ok))

        try:
            self.pool.submit(work)
        except RuntimeError:  # the module stopped
            state.opening = False

    def opened(self, use: UseRecord, ok: bool) -> None:
        state = self.states.get(use.key)
        if state is None:
            return
        state.opening = False
        if ok:
            state.query, state.message = "", ""
            self.compute(use, state)
            self.refresh(use)
            self.ctx.surface.hide(use)
        else:
            state.message = state.open_failure
            state.heard_message = ""
            self.refresh(use)

    def copied(
        self,
        use: UseRecord,
        ok: bool,
        failure: str = "Could not copy the result",
        remember: str = "",
    ) -> None:
        state = self.states.get(use.key)
        if state is None:
            return
        if ok:
            if remember:
                self.remember_emoji(use, remember)
            state.query, state.message = "", ""
            self.compute(use, state)
            self.refresh(use)
            self.ctx.surface.hide(use)
        else:
            state.message = failure
            state.heard_message = ""
            self.refresh(use)

    def start_app(self, use: UseRecord, app: AppInfo | ActionInfo) -> None:
        """Start ``app``. The token is asked for now (inside the key or click that starts it); when
        the start is made the field is cleared and the Panel hides, and when it failed the Panel
        stays open and says so."""
        done = lambda result: self.started(use, app, result)  # noqa: E731
        if is_action(app):
            self.ctx.apps.launch(app.app, use=use.key, action=app.action, on_done=done)
        else:
            self.ctx.apps.launch(app.id, use=use.key, on_done=done)

    def started(self, use: UseRecord, app: AppInfo | ActionInfo, result: LaunchResult) -> None:
        state = self.states.get(use.key)
        if state is None:
            return
        if result.ok:
            self.remember_app(use, app.app if is_action(app) else app.id)
            state.query, state.message = "", ""
            self.compute(use, state)
            self.refresh(use)
            self.ctx.surface.hide(use)
        else:
            shown = f"{app.app_name}: {app.name}" if is_action(app) else app.name
            self.ctx.log.warning(f"could not start {shown}: {result.error}")
            state.message = f"Could not start {shown}"
            state.heard_message = ""  # a second failure of the same one is said again
            self.refresh(use)

    # -- recents (Launcher Extras > Recents) ----------------------------------------------------

    def load_recents(self) -> None:
        """Read ``recents.json`` on the worker; what it holds joins the list on the loop thread. A
        file that cannot be read is one warning (naming the file, never what it held) and reads as
        empty; the next write replaces it."""
        path, pool = self.recents_file, self.pool
        if path is None or pool is None:
            return
        generation = self.recents.generation

        def work() -> None:
            apps, symbols, problem = recents.read(path)
            self.ctx.call_soon(lambda: self.loaded(generation, apps, symbols, problem))

        try:
            pool.submit(work)
        except RuntimeError:  # the module stopped
            return

    def loaded(self, generation: int, apps: list[str], symbols: list[str], problem: str) -> None:
        if problem:
            self.ctx.log.warning(f"the recents file is ignored: {problem}")
        if generation != self.recents.generation:
            return  # cleared since it was asked for: what it held is not brought back
        self.recents.merge(apps, symbols)
        self.list_changed()

    def remember_app(self, use: UseRecord, entry_id: str) -> None:
        """An application the user started from the Launcher (after a successful start only)."""
        if self.recents_count(use) > 0:
            self.recents.push_app(entry_id)
            self.save_recents()

    def remember_emoji(self, use: UseRecord, char: str) -> None:
        """An emoji the user chose (after a successful copy), when ``recents_emoji`` is on."""
        if self.emoji_recents(use):
            self.recents.push_emoji(char)
            self.save_recents()

    def save_recents(self) -> None:
        """Write the lists on the worker (a temporary file and a rename, mode 0600). A write that
        fails is one warning that names the file's kind, and the lists stay in memory. The worker
        runs one job at a time, so writes and a clear keep their order."""
        path, pool = self.recents_file, self.pool
        if path is None or pool is None:
            return
        apps, symbols = self.recents.snapshot()

        def work() -> None:
            try:
                recents.write(path, apps, symbols)
            except OSError:
                self.warn_recents("recents file not written")

        try:
            pool.submit(work)
        except RuntimeError:  # the module stopped
            return

    def warn_recents(self, text: str) -> None:
        if not self.recents_warned:
            self.recents_warned = True
            self.ctx.log.warning(text)

    def forget(self, event: Event, history: bool) -> None:
        """Empty the recents at once (memory and file); with ``history`` the start counts too."""
        self.recents.clear()
        path, pool = self.recents_file, self.pool
        if path is not None and pool is not None:

            def work() -> None:
                try:
                    recents.erase(path)
                except OSError:
                    self.warn_recents("recents file not removed")

            try:
                pool.submit(work)
            except RuntimeError:  # the module stopped
                pass
        if history:
            self.ctx.apps.clear_counts()
        self.list_changed()
        use = self.ctx.uses.get(event.use) if event.use else None
        self.ctx.announce("Recents and history cleared" if history else "Recents cleared", use=use)

    @action
    def clear_recents(self, event: Event) -> None:
        """Forget the recent applications and emoji now: the lists and the file's content."""
        self.forget(event, history=False)

    @action
    def clear_history(self, event: Event) -> None:
        """``clear_recents`` and also the start counts the ranking uses, so the order of an empty
        query goes back to the names."""
        self.forget(event, history=True)
