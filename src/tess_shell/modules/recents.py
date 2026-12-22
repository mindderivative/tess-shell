"""The launcher's recents (Launcher Extras > Recents): the desktop entry ids of the applications the
user started from the Launcher and, opt-in, the emoji the user chose, newest first.

Only those two kinds are ever kept, and nothing else: no query, calculator text, command, web text,
dmenu line or file. The file is ``recents.json`` in the shell's state folder, mode ``0600``, written
with a temporary file and a rename: ``{"apps": [ids], "emoji": [characters]}``, at most
:data:`MAX_ITEMS` of each, the order being the time (no timestamps). A file that cannot be read or
is not what this module wrote reads as empty and is replaced at the next write. Nothing here logs
what an item is: a problem names the file's kind, never its content.

The file is read and written on a worker (the module's), never on the loop thread; every function
here is plain and can run on any thread, the :class:`Recents` list is the loop thread's."""

from __future__ import annotations

import json
import os
import stat
from collections.abc import Callable, Iterable, Mapping
from pathlib import Path

from tess_shell.modules import emoji

NAME = "recents.json"
MAX_ITEMS = 20  # of each kind, whatever the count the user asked to see
FILE_MAX = 64 * 1024  # bytes read: a file this module wrote holds at most 20 + 20 short items
ID_MAX = 255  # characters of a desktop entry id
EMOJI_MAX = 32  # characters of one emoji (a sequence of joined ones is long)


def state_path(environ: Mapping[str, str] | None = None) -> Path:
    """``recents.json`` in the state folder (``$XDG_STATE_HOME/tesserae-shell``, else
    ``~/.local/state/tesserae-shell``), beside the start counts; never in the config folder, which
    is the user's own files. The same folder as ``tess_shell.config.paths.state_dir`` (a module may
    not import ``config``; a test keeps the two equal)."""
    env = os.environ if environ is None else environ
    xdg = env.get("XDG_STATE_HOME", "")
    base = Path(xdg) if xdg and os.path.isabs(xdg) else Path.home() / ".local" / "state"
    return base / "tesserae-shell" / NAME


def is_entry_id(text: object) -> bool:
    """A desktop entry id as the index knows one: letters, digits and ``. _ - +`` only (the file is
    not trusted, and an id is never looked up as a path)."""
    return (
        isinstance(text, str)
        and 0 < len(text) <= ID_MAX
        and all(c.isascii() and (c.isalnum() or c in "._-+") for c in text)
    )


def is_emoji(text: object) -> bool:
    """A character of the shipped emoji table: only those are kept, so the file can name nothing
    else."""
    return isinstance(text, str) and 0 < len(text) <= EMOJI_MAX and text in known_emoji()


_KNOWN: frozenset[str] | None = None


def known_emoji() -> frozenset[str]:
    """The characters of the shipped table (read once, on first use)."""
    global _KNOWN  # noqa: PLW0603 - a cache of shipped data
    if _KNOWN is None:
        _KNOWN = frozenset(e.char for e in emoji.table())
    return _KNOWN


def read(path: Path) -> tuple[list[str], list[str], str]:
    """``(apps, emoji, problem)``: what the file holds, each list at most :data:`MAX_ITEMS` long
    without repeats or items that are not what they should be. No file is not a problem; a file that
    cannot be read or is not the right shape gives two empty lists and ``problem`` says which in
    words that do not quote it."""
    try:
        # not through a link, and only a regular file (a FIFO would block), and bounded
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except FileNotFoundError:
        return [], [], ""
    except OSError:
        return [], [], "it cannot be read"
    with os.fdopen(fd, "rb") as handle:
        if not stat.S_ISREG(os.fstat(handle.fileno()).st_mode):
            return [], [], "it is not a regular file"
        raw = handle.read(FILE_MAX + 1)
    if len(raw) > FILE_MAX:
        return [], [], "it is too large"
    try:
        data = json.loads(raw.decode("utf-8"))
        apps, symbols = data["apps"], data["emoji"]
        if not isinstance(apps, list) or not isinstance(symbols, list):
            return [], [], "it is not the right shape"
    except ValueError, KeyError, TypeError, RecursionError:
        return [], [], "it is not readable"
    return _kept(apps, is_entry_id), _kept(symbols, is_emoji), ""


def _kept(items: Iterable[object], valid: Callable[[object], bool]) -> list[str]:
    out: list[str] = []
    for item in items:
        if isinstance(item, str) and valid(item) and item not in out:
            out.append(item)
            if len(out) == MAX_ITEMS:
                break
    return out


def write(path: Path, apps: list[str], symbols: list[str]) -> None:
    """The lists as the file, mode ``0600``, all or nothing (a new temporary file, never through a
    link, then a rename). Raises ``OSError``."""
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.unlink(missing_ok=True)
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump({"apps": apps[:MAX_ITEMS], "emoji": symbols[:MAX_ITEMS]}, handle)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def erase(path: Path) -> None:
    """Delete the file (and a temporary one left by a crash): nothing of it stays. Raises
    ``OSError`` when it cannot."""
    path.with_name(path.name + ".tmp").unlink(missing_ok=True)
    path.unlink(missing_ok=True)


class Recents:
    """The two lists in memory, newest first (loop thread). ``missing`` holds the ids of
    applications that were seen to have no desktop entry any more: they are dropped at the next
    write, not before."""

    def __init__(self) -> None:
        self.apps: list[str] = []
        self.emoji: list[str] = []
        self.missing: set[str] = set()
        self.generation = 0  # counts clears: a file read that began before one is dropped

    @staticmethod
    def _front(items: list[str], item: str) -> None:
        if item in items:
            items.remove(item)
        items.insert(0, item)
        del items[MAX_ITEMS:]

    def push_app(self, entry_id: str) -> None:
        self._front(self.apps, entry_id)
        self.missing.discard(entry_id)

    def push_emoji(self, char: str) -> None:
        self._front(self.emoji, char)

    def merge(self, apps: list[str], symbols: list[str]) -> None:
        """What the file held, after what was chosen since it was asked for."""
        self.apps = [*self.apps, *(a for a in apps if a not in self.apps)][:MAX_ITEMS]
        self.emoji = [*self.emoji, *(e for e in symbols if e not in self.emoji)][:MAX_ITEMS]

    def clear(self) -> None:
        self.apps, self.emoji, self.missing = [], [], set()
        self.generation += 1

    def snapshot(self) -> tuple[list[str], list[str]]:
        """What a write stores: the lists without the applications seen to be gone."""
        if self.missing:
            self.apps = [a for a in self.apps if a not in self.missing]
            self.missing = set()
        return list(self.apps), list(self.emoji)
