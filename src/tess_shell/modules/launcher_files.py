"""The Launcher's Files provider (Launcher Extras > Files, Categories and Grid): file and folder
**names** under the folders the user lists in ``files_dirs``, found by one bounded walk on a worker
thread that starts at the first ``/`` query after the Panel opened; the list is dropped when the
Panel closes. No index, no database, no watcher, no cache file; nothing here reads a file's
content, follows a symbolic link (a link is neither listed nor entered) or logs a path. Standard
library only; the module imports this file only when ``Files`` is one of its providers."""

from __future__ import annotations

import os
import threading
import time
from collections import deque
from collections.abc import Callable
from heapq import nsmallest

WALK_SECONDS = 1.5  # fixed wall-clock cap of one walk
NOTIFY_SECONDS = 0.1  # at most this often the loop hears that rows were added
CHECK_EVERY = 256  # entries between two looks at the clock inside one folder
REFUSED = ("/", "/proc", "/sys", "/dev")


def parse_dirs(text: object, home: str | None = None) -> list[str]:
    """The ``files_dirs`` param as absolute folder paths, in order, without repeats. An entry is an
    absolute path or starts with ``~/``; no glob and no ``$VAR`` is expanded. ``ValueError`` (naming
    the entry) for anything else, and for ``/``, ``/proc``, ``/sys`` and ``/dev``."""
    if not isinstance(text, str):
        raise ValueError("files_dirs is folders, comma separated")
    base = home if home is not None else os.path.expanduser("~")
    out: list[str] = []
    for part in text.split(","):
        entry = part.strip()
        if not entry:
            continue
        if entry.startswith("~/"):
            full = os.path.join(base, entry[2:])
        elif entry.startswith("/"):
            full = entry
        else:
            raise ValueError(f"files_dirs: {entry!r} is not an absolute path or a path from ~/")
        full = os.path.normpath(full)
        if full in REFUSED or any(c in full for c in "\0*?[") or "$" in full:
            raise ValueError(f"files_dirs: {entry!r} cannot be searched")
        if full not in out:
            out.append(full)
    return out


class Listing:
    """The names one walk found. The worker adds batches; the loop thread matches against what is
    there. Parallel lists, so 20,000 names stay a few megabytes."""

    __slots__ = (
        "cancel",
        "cut",
        "dirs",
        "done",
        "failed",
        "folded",
        "kinds",
        "lock",
        "names",
        "parents",
        "skipped",
    )

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.cancel = threading.Event()
        self.names: list[str] = []
        self.folded: list[str] = []
        self.parents: list[int] = []  # index into ``dirs``
        self.kinds: list[bool] = []  # True: a folder
        self.dirs: list[str] = []
        self.done = False
        self.cut = False  # a limit ended the walk early
        self.failed = False  # the walk stopped on an error
        self.skipped = 0  # folders that could not be read

    def size(self) -> int:
        with self.lock:
            return len(self.names)

    def add(self, dirs: list[str], rows: list[tuple[str, int, bool]]) -> None:
        with self.lock:
            self.dirs.extend(dirs)
            for name, parent, folder in rows:
                self.names.append(name)
                self.folded.append(name.casefold())
                self.parents.append(parent)
                self.kinds.append(folder)

    def finish(self, cut: bool, failed: bool, skipped: int) -> None:
        with self.lock:
            self.cut, self.failed, self.skipped, self.done = cut, failed, skipped, True

    def drop(self) -> None:
        """The Panel closed: stop the walk and give the names back."""
        self.cancel.set()
        with self.lock:
            self.names, self.folded, self.parents, self.kinds, self.dirs = [], [], [], [], []


def walk(
    listing: Listing,
    roots: list[str],
    depth: int,
    hidden: bool,
    scan_max: int,
    notify: Callable[[], None],
    clock: Callable[[], float] = time.monotonic,
    seconds: float = WALK_SECONDS,
) -> None:
    """Breadth first with ``os.scandir`` (worker thread): symbolic links skipped, names that start
    with ``.`` skipped unless ``hidden``, no ``stat``, ``depth`` levels (1 is a folder's own
    entries), at most ``scan_max`` entries and ``seconds`` of wall clock. The listing says why it
    ended. Never raises."""
    deadline = clock() + seconds
    seen = skipped = 0
    cut = failed = False
    last = clock()
    pending: list[tuple[str, int, bool]] = []
    new_dirs: list[str] = []
    queue: deque[tuple[str, int, int]] = deque()
    try:
        for root in roots:
            new_dirs.append(root)
            queue.append((root, len(new_dirs) - 1, 1))
        listing.add(new_dirs, [])
        known = len(new_dirs)
        new_dirs = []
        while queue and not cut:
            if listing.cancel.is_set():
                return
            path, index, level = queue.popleft()
            try:
                with os.scandir(path) as it:
                    for n, entry in enumerate(it):
                        if n % CHECK_EVERY == 0 and (
                            listing.cancel.is_set() or clock() >= deadline
                        ):
                            cut = not listing.cancel.is_set()
                            break
                        name = entry.name
                        if (not hidden and name.startswith(".")) or entry.is_symlink():
                            continue
                        folder = entry.is_dir(follow_symlinks=False)
                        if seen >= scan_max:
                            cut = True
                            break
                        seen += 1
                        pending.append((name, index, folder))
                        if folder and level < depth:
                            new_dirs.append(os.path.join(path, name))
                            queue.append((new_dirs[-1], known + len(new_dirs) - 1, level + 1))
            except OSError:
                skipped += 1
            listing.add(new_dirs, pending)
            known += len(new_dirs)
            new_dirs, pending = [], []
            if clock() >= deadline:
                cut = cut or bool(queue)
            if clock() - last >= NOTIFY_SECONDS:
                last = clock()
                notify()
        if queue:
            cut = True
    except Exception:  # a worker error: the rows found so far stay
        failed = True
    finally:
        if not listing.cancel.is_set():
            listing.finish(cut, failed, skipped)
            notify()


def rank_of(folded_name: str, words: list[str]) -> int:
    """1 when every word is found and the worst of them starts the name, 2 at the start of a word,
    3 anywhere, and 0 when a word is missing (the Applications search's ranks)."""
    worst = 1
    for word in words:
        at = folded_name.find(word)
        if at < 0:
            return 0
        rank = 1 if at == 0 else 2 if not folded_name[at - 1].isalnum() else 3
        if rank > worst:
            worst = rank
    return worst


class Hit:
    """One row the user can open: the name, the folder it is in and its full path."""

    __slots__ = ("folder", "index", "is_dir", "name", "path")

    def __init__(self, name: str, folder: str, is_dir: bool, index: int) -> None:
        self.name, self.folder, self.index = name, folder, index
        self.path = os.path.join(folder, name)
        self.is_dir = is_dir


def search(listing: Listing, query: str, limit: int) -> list[Hit]:
    """The names every word of ``query`` is in, best rank first; ties go to the shorter path, then
    the name. At most ``limit``. Runs on the loop thread over the names held now."""
    words = query.casefold().split()
    if not words or limit <= 0:
        return []
    with listing.lock:
        folded, names, parents, kinds, dirs = (
            listing.folded,
            listing.names,
            listing.parents,
            listing.kinds,
            listing.dirs,
        )
        count = len(folded)
        found: list[tuple[int, int, str, int]] = []
        for i in range(count):
            rank = rank_of(folded[i], words)
            if rank:
                found.append((rank, len(dirs[parents[i]]) + len(names[i]), names[i], i))
        best = nsmallest(limit, found)
        return [Hit(names[i], dirs[parents[i]], kinds[i], i) for _, _, _, i in best]


def shown_folder(folder: str, home: str | None = None) -> str:
    """``folder`` with the home folder written ``~``."""
    base = home if home is not None else os.path.expanduser("~")
    if folder == base:
        return "~"
    return "~" + folder[len(base) :] if folder.startswith(base + "/") else folder
