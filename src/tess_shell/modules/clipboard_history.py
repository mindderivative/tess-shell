"""The Clipboard History module: the recent plain text the user copied (Clipboard History Module).

Privacy is the design, and it is in this file:

* text only: an entry is plain text, never an image, a file or rich text;
* the offer is classified by its MIME TYPES before anything is read: an offer with
  ``x-kde-passwordManagerHint`` is never read, stored, listed, counted or logged (not even its
  length), and an offer with no plain text (an image) is never read;
* nothing is polled: the module reacts to the engine's change event;
* memory only by default; ``Persist`` writes a file with mode 600 that never holds a flagged text,
  and turning it off removes the file;
* the content of an entry is never logged, and nothing leaves the machine.

The pure parts (:func:`classify`, :class:`History`, the file) are plain code; :class:`ClipMixin` is
the state and the actions. The shipped module extends ``Module`` directly and keeps its
``@action`` methods."""

from __future__ import annotations

import json
import os
import queue
import threading
import time
import unicodedata
from dataclasses import dataclass, field
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING, Any

from tess_shell.modules.calls import caller_use, toggle_off

if TYPE_CHECKING:
    from tess_shell.modules.context import UseRecord
    from tess_shell.services.api import ClipboardChange

POPUP = "Clipboard_History_Popup"
SECRET_MIME = "x-kde-passwordManagerHint"
TEXT_MIMES = ("text/plain;charset=utf-8", "text/plain")
DEFAULT_ENTRIES, MIN_ENTRIES, MAX_ENTRIES = 25, 1, 100
DEFAULT_SIZE = 10_000
SIZE_CAP = 100_000  # the largest Max_Size (characters)
TOTAL_BUDGET = 2_000_000  # characters in all entries together, pinned ones too
DEFAULT_ICON = "mdi:clipboard-text-clock"
FILE_VERSION = 1
FILE_NAME = "clipboard-history.json"
PREVIEW_LINES = 2
PREVIEW_CHARS = 200
TEXT, SECRET, OTHER = "text", "secret", "other"


def classify(mimes: Any) -> str:
    """What an offer is, from its MIME types alone: ``secret`` when a password manager flags it
    (it wins over everything), ``text`` when it carries plain text, else ``other``. Nothing has
    been read when this is asked."""
    names = {str(m).strip().lower() for m in mimes} if mimes else set()
    if SECRET_MIME.lower() in names:
        return SECRET
    if any(m in names for m in TEXT_MIMES):
        return TEXT
    return OTHER


def clamp_entries(value: Any) -> tuple[int, str]:
    """``Max_Entries`` held to 1 to 100: ``(number, warning)``; the warning is empty when fine."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return DEFAULT_ENTRIES, f"Max_Entries is not a number: {DEFAULT_ENTRIES} is used"
    number = int(value)
    if number < MIN_ENTRIES or number > MAX_ENTRIES:
        held = min(max(number, MIN_ENTRIES), MAX_ENTRIES)
        return held, f"Max_Entries {value!r} is out of range 1 to 100: {held} is used"
    return number, ""


def clamp_size(value: Any) -> tuple[int, str]:
    """``Max_Size`` (characters) held to 1 to ``SIZE_CAP``."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return DEFAULT_SIZE, f"Max_Size is not a number: {DEFAULT_SIZE} is used"
    if value < 1:
        return 1, f"Max_Size {value!r} is below 1: 1 is used"
    if value > SIZE_CAP:
        return SIZE_CAP, f"Max_Size {value!r} is above {SIZE_CAP}: {SIZE_CAP} is used"
    return int(value), ""


def fold(text: str) -> str:
    """``text`` without case or accents, as the search field compares it."""
    plain = unicodedata.normalize("NFKD", text)
    return "".join(c for c in plain if not unicodedata.combining(c)).casefold()


@dataclass(slots=True)
class Entry:
    id: int
    text: str
    at: float
    pinned: bool = False
    full_length: int = 0  # the length before a cut; 0 when the text was not cut

    @property
    def cut(self) -> bool:
        return self.full_length > len(self.text)


def preview(text: str) -> str:
    """The first two lines, each held to ``PREVIEW_CHARS``, with an ellipsis when more follows."""
    lines = text.splitlines() or [""]
    shown = [
        line[:PREVIEW_CHARS] + ("\u2026" if len(line) > PREVIEW_CHARS else "") for line in lines
    ]
    out = "\n".join(shown[:PREVIEW_LINES])
    return out + ("\u2026" if len(lines) > PREVIEW_LINES else "")


@dataclass(slots=True)
class History:
    """The entries, newest first, pinned ones kept by the limits: at most ``max_entries`` in all,
    of which at most ``max_entries - 1`` are pinned, so there is always room for a new one."""

    max_entries: int = DEFAULT_ENTRIES
    max_size: int = DEFAULT_SIZE
    entries: list[Entry] = field(default_factory=list)
    next_id: int = 1

    def add(self, text: str, at: float) -> Entry | None:
        """Record a copied text: none when empty; cut to ``max_size``; a text that is already in
        the list moves to the top (and stays pinned if it was)."""
        if not text or "\x00" in text:  # empty, or binary data and not text
            return None
        full = len(text)
        if full > self.max_size:
            text = text[: self.max_size]
        else:
            full = 0
        for entry in self.entries:
            if entry.text == text:
                self.entries.remove(entry)
                entry.at = at
                self.entries.insert(0, entry)
                return entry
        entry = Entry(self.next_id, text, at, False, full)
        self.next_id += 1
        self.entries.insert(0, entry)
        self.enforce()
        return entry

    def enforce(self) -> None:
        """Drop the oldest unpinned entries while there are more than ``max_entries`` or more than
        ``TOTAL_BUDGET`` characters in all."""
        while len(self.entries) > self.max_entries or (
            len(self.entries) > 1 and sum(len(e.text) for e in self.entries) > TOTAL_BUDGET
        ):
            for entry in reversed(self.entries):
                if not entry.pinned:
                    self.entries.remove(entry)
                    break
            else:
                self.entries.pop()  # only pinned ones (the limit was lowered): the oldest goes

    def find(self, id: Any) -> Entry | None:
        return next((e for e in self.entries if e.id == id), None)

    def pin(self, id: Any) -> bool:
        """Pin or unpin; at most ``max_entries - 1`` are pinned. False when refused."""
        entry = self.find(id)
        if entry is None:
            return False
        if entry.pinned:
            entry.pinned = False
            return True
        if sum(1 for e in self.entries if e.pinned) >= self.max_entries - 1:
            return False
        entry.pinned = True
        return True

    def delete(self, id: Any) -> bool:
        entry = self.find(id)
        if entry is None:
            return False
        self.entries.remove(entry)
        return True

    def clear(self) -> int:
        """Remove every unpinned entry; the number removed."""
        before = len(self.entries)
        self.entries = [e for e in self.entries if e.pinned]
        return before - len(self.entries)

    def apply_limits(self, max_entries: int, max_size: int) -> None:
        self.max_entries, self.max_size = max_entries, max_size
        for entry in self.entries:
            if len(entry.text) > max_size:
                entry.full_length = max(entry.full_length, len(entry.text))
                entry.text = entry.text[:max_size]
        self.enforce()

    def ordered(self) -> list[Entry]:
        """Pinned entries first (the section of their own), each part newest first."""
        return [e for e in self.entries if e.pinned] + [e for e in self.entries if not e.pinned]


# -- the file (only with Persist) -----------------------------------------------------------------


def data_file() -> Path:
    base = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return Path(base) / "tesserae-shell" / FILE_NAME


def write_file(path: Path, history: History) -> None:
    """The entries as a file with mode 600, all or nothing (the mode is set before any text is
    written, so the text is never in a file others can read)."""
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    data = {
        "version": FILE_VERSION,
        "entries": [
            {"id": e.id, "text": e.text, "at": e.at, "pinned": e.pinned, "full": e.full_length}
            for e in history.entries
        ],
    }
    temporary = path.with_name(path.name + ".tmp")
    temporary.unlink(missing_ok=True)  # a stale file (any mode, or a link) is never written into
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(data, handle)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def read_file(path: Path, history: History) -> str:
    """Load entries into ``history``; ``""`` when fine (or there is no file), else why the file was
    ignored. A file that is not ours alone (a mode other than 600, another owner) is not read, and
    every field is checked: the file is not trusted."""
    try:
        info = path.stat()
    except FileNotFoundError:
        return ""
    except OSError as exc:
        return f"cannot be read ({exc.strerror or exc})"
    if info.st_uid != os.getuid() or info.st_mode & 0o077:
        return "its mode is not 600 or it is not yours"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        rows = data["entries"]
        if data["version"] != FILE_VERSION or not isinstance(rows, list):
            return "it is not a file of this version"
        loaded: list[Entry] = []
        for row in rows:
            text, id_, at = row["text"], row["id"], row["at"]
            if not isinstance(text, str) or not isinstance(id_, int) or isinstance(id_, bool):
                return "an entry is not valid"
            if not isinstance(at, (int, float)) or isinstance(at, bool):
                return "an entry is not valid"
            full = row.get("full", 0)
            loaded.append(
                Entry(id_, text[: history.max_size], float(at), bool(row.get("pinned")),
                      full if isinstance(full, int) and not isinstance(full, bool) else 0)
            )  # fmt: skip
    except OSError, ValueError, KeyError, TypeError:
        return "it cannot be read"
    history.entries = loaded[: history.max_entries]
    history.next_id = max((e.id for e in history.entries), default=0) + 1
    return ""


class ClipMixin:
    """The state of the list and its actions. ``ctx`` is the module's context."""

    ctx: Any

    def __init__(self) -> None:
        self.history = History()
        self.available = False
        self.recording = True
        self.persist = False
        self.confirming = False
        self.query = ""  # the popup's search field; dropped when the popup opens
        self.sub: Any = None
        self.clock = time.time
        self.path = data_file()
        self.warned: set[str] = set()
        self.said_read_failure = 0.0
        self.jobs: queue.Queue[ClipboardChange | None] = queue.Queue(maxsize=64)
        self.worker: threading.Thread | None = None
        self.stopped = False
        self.lock = threading.Lock()

    # -- the lifecycle --

    def validate_use(self, use: UseRecord) -> None:
        pass  # a bad number is clamped with one warning, not refused

    def warn_once(self, text: str) -> None:
        if text not in self.warned:
            self.warned.add(text)
            self.ctx.log.warning(text)

    def start(self) -> None:
        self.stopped = False
        use = next(iter(self.ctx.uses.values()), None)
        self.configure(use)
        self.available = self.attach()
        if not self.available:
            self.history.entries.clear()
        self.publish()

    def configure(self, use: UseRecord | None) -> None:
        params = use.params if use is not None else {}
        entries, warning = clamp_entries(params.get("Max_Entries", DEFAULT_ENTRIES))
        if warning:
            self.warn_once(warning)
        size, warning = clamp_size(params.get("Max_Size", DEFAULT_SIZE))
        if warning:
            self.warn_once(warning)
        if str(params.get("Ignore_Apps") or "").strip():
            self.warn_once("Ignore_Apps is reserved and changes nothing: the clipboard gives no "
                           "source application")  # fmt: skip
        self.history.apply_limits(entries, size)
        persist = bool(params.get("Persist", False))
        if persist and not self.persist:
            problem = read_file(self.path, self.history)
            if problem:
                self.warn_once(f"the clipboard history file is ignored: {problem}")
        if not persist:
            self.path.unlink(missing_ok=True)  # off (now or since the last run): no file stays
        self.persist = persist

    def attach(self) -> bool:
        """Subscribe to the engine's change event; False (with one warning that names the reason)
        when the clipboard cannot be watched: the module then hides."""
        try:
            port = self.ctx.clipboard
        except Exception as exc:
            self.warn_once(f"the clipboard history is not available: {exc}")
            return False
        if not port.available:
            self.warn_once(f"the clipboard history is not available: {port.reason}")
            return False
        self.sub = port.on_change(self.changed)
        return True

    def reload(self) -> None:
        self.configure(next(iter(self.ctx.uses.values()), None))
        self.publish()

    def use_added(self, use: UseRecord) -> None:
        self.publish()

    def stop(self) -> None:
        if self.sub is not None:
            self.sub.cancel()
            self.sub = None
        self.stopped = True  # a job still queued, or being read, is dropped
        if self.worker is not None:
            while True:
                try:
                    self.jobs.get_nowait()
                except queue.Empty:
                    break
            try:
                self.jobs.put_nowait(None)
            except queue.Full:
                pass  # cannot be: the queue was just drained
            self.worker = None
        if self.available:  # without a clipboard nothing was kept: the file is left as it is
            self.save()

    def save(self) -> None:
        if not self.persist:
            return
        try:
            write_file(self.path, self.history)
        except OSError as exc:
            self.warn_once(f"the clipboard history could not be saved ({exc.strerror or exc})")

    # -- what arrives (loop thread) --

    def changed(self, change: ClipboardChange) -> None:
        """The clipboard changed (loop thread). Only the MIME types are looked at first: the
        primary selection, our own copy back, a flagged offer and an offer with no plain text are
        dropped with nothing read, nothing counted and nothing logged. The read itself blocks up
        to half a second, so it runs on one worker thread, in order."""
        if self.stopped or not self.recording or not self.available:
            return
        if change.primary or change.own:
            return
        if classify(change.mimes) != TEXT:
            return
        with self.lock:
            if self.worker is None:
                self.worker = threading.Thread(target=self.work, name="clipboard-read", daemon=True)
                self.worker.start()
        try:
            self.jobs.put_nowait(change)
        except queue.Full:
            pass  # a burst of changes: the ones queued are kept, the newest is skipped

    def work(self) -> None:
        while True:
            change = self.jobs.get()
            if change is None or self.stopped:
                return
            try:
                text = self.ctx.clipboard.read_text(change)
            except Exception:  # the owner went away, or the selection changed: skip this one
                self.ctx.call_soon(self.read_failed)
                continue
            if isinstance(text, str) and text:
                self.ctx.call_soon(partial(self.received, text, self.clock()))

    def read_failed(self) -> None:
        now = self.clock()
        if now - self.said_read_failure > 60:  # said once a minute, never with the content
            self.said_read_failure = now
            self.ctx.log.warning("a clipboard change could not be read: skipped")

    def received(self, text: str, at: float) -> None:
        if self.stopped or not self.recording or not self.available:
            return
        if self.history.add(text, at) is not None:
            self.save()
            self.publish()

    # -- what is shown --

    def entry_rows(self) -> list[dict[str, Any]]:
        rows = []
        words = fold(self.query).split()
        for e in self.history.ordered():
            text = fold(e.text) if words else ""
            if not all(word in text for word in words):
                continue
            stamp = time.strftime("%H:%M", time.localtime(e.at))
            meta = f"{stamp}, {e.full_length if e.cut else len(e.text)} characters"
            shown = preview(e.text)
            rows.append(
                {
                    "id": e.id, "preview": shown, "meta": meta, "pinned": e.pinned,
                    "cut": e.cut, "pin_label": "Unpin" if e.pinned else "Pin",
                    "pin_icon": "mdi:pin-off" if e.pinned else "mdi:pin",
                    "name": f"{shown.splitlines()[0] if shown else ''}, {meta}"
                    + (", pinned" if e.pinned else ""),
                }
            )  # fmt: skip
        return rows

    def tooltip(self) -> str:
        n = len(self.history.entries)
        if not self.recording:
            return "Clipboard history, paused"
        return f"Clipboard history, {n} {'entry' if n == 1 else 'entries'}"

    def popup_data(self) -> dict[str, Any]:
        rows = self.entry_rows()
        return {
            "recording": self.recording, "entries": rows, "has_entries": bool(self.history.entries),
            "query": self.query, "has_rows": bool(rows),
            "empty_label": "No entry matches" if self.history.entries else "Nothing copied yet",
            "confirming": self.confirming, "count": len(rows), "tooltip": self.tooltip(),
            "record_label": "Recording" if self.recording else "Paused",
        }  # fmt: skip

    def publish(self) -> None:
        self.ctx.send("available", self.available)
        self.ctx.send("recording", self.recording)
        for use in self.ctx.uses.values():
            self.ctx.send("glyph", str(use.params.get("Icon") or DEFAULT_ICON), use)
        self.ctx.send("tooltip", self.tooltip())
        self.ctx.send("count", len(self.history.entries))
        if self.available and self.ctx.is_popup_open(POPUP):
            self.ctx.update_popup(POPUP, self.popup_data())

    # -- the actions' work --

    def do_open(self, event: Any) -> None:
        use = caller_use(self.ctx, event)
        if use is None or not self.available:
            return
        if self.ctx.is_popup_open(POPUP):
            toggle_off(self.ctx, event, use, POPUP)
            return
        self.confirming = False
        self.query = ""
        self.ctx.popup(POPUP, data=self.popup_data(), use=use)

    def do_close(self, event: Any) -> None:
        self.ctx.close_popup(POPUP)

    def do_copy(self, event: Any, id: Any) -> None:
        """Write an entry back to the clipboard. No key event is sent: the user pastes with their
        own keys. The write is not recorded again (the change event of our own write is the same
        text, which moves to the top at most)."""
        entry = self.history.find(id)
        if entry is None:
            return
        try:
            ok = bool(self.ctx.clipboard.write_text(entry.text))
        except Exception:
            ok = False
        if ok:
            self.ctx.announce("Copied", politeness="polite")
        else:
            self.ctx.announce("Could not copy", politeness="assertive")

    def do_search(self, event: Any, text: Any) -> None:
        self.query = str(text)
        self.publish()

    def do_copy_first(self, event: Any) -> None:
        """Enter in the search field: copy the first entry it shows."""
        rows = self.entry_rows()
        if rows:
            self.do_copy(event, rows[0]["id"])

    def do_row_key(self, event: Any, id: Any) -> None:
        """A key on a button of an entry: Delete removes the entry."""
        if event.key == "delete" and not (event.ctrl or event.alt or event.meta or event.shift):
            self.do_delete(event, id)

    def do_pin(self, event: Any, id: Any) -> None:
        if self.history.pin(id):
            self.save()
            self.publish()
        else:
            self.ctx.announce("No more entries can be pinned", politeness="assertive")

    def do_delete(self, event: Any, id: Any) -> None:
        if self.history.delete(id):
            self.save()
            self.publish()

    def do_clear(self, event: Any) -> None:
        """Ask first, in the popup (focus on Cancel); only unpinned entries go."""
        if not any(not e.pinned for e in self.history.entries):
            return
        self.confirming = True
        self.publish()

    def do_confirm_clear(self, event: Any) -> None:
        if not self.confirming:
            return
        self.confirming = False
        self.history.clear()
        self.save()
        self.publish()
        self.ctx.announce("History cleared", politeness="polite")

    def do_cancel_clear(self, event: Any) -> None:
        self.confirming = False
        self.publish()

    def do_set_recording(self, event: Any, on: Any) -> None:
        self.recording = bool(on)
        self.publish()
