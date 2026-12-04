"""The Notes module: one plain-text note, saved by itself (UX spec Notes Popup).

The text is the file ``notes.txt`` in ``$XDG_DATA_HOME/tesserae-shell`` (``~/.local/share/...``),
read at start and written atomically (a temporary file, then a rename) ``Autosave_Ms`` after the
last change and when the module stops. The editor is in the Popup ``Notes_Popup`` (the module
``Notes_Editor``); it sends each change here with the action ``edit``.
"""

from __future__ import annotations

import os
import threading
from pathlib import Path
from typing import TYPE_CHECKING

from tess_shell import Module, action

if TYPE_CHECKING:
    from tess_shell.module import Event

POPUP = "Notes_Popup"
DEFAULT_AUTOSAVE_MS = 1000.0


def notes_path() -> Path:
    """``notes.txt`` in the shell's data folder."""
    base = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return Path(base) / "tesserae-shell" / "notes.txt"


def read_notes(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except FileNotFoundError:
        return ""


def write_notes(path: Path, text: str) -> None:
    """Write ``text`` as the file, all or nothing."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(text, encoding="utf-8")
    os.replace(temporary, path)


class Notes(Module):
    def __init__(self) -> None:
        self.path = notes_path()
        self.text = ""
        self.status = "Saved"
        self.saved = ""  # what the file holds (or was last written)
        self.timer: threading.Timer | None = None
        self.lock = threading.Lock()

    def start(self) -> None:
        self.text = self.saved = read_notes(self.path)

    def stop(self) -> None:
        with self.lock:
            if self.timer is not None:
                self.timer.cancel()
                self.timer = None
        self.save()  # what was typed in the last moment is not lost

    # -- the Popup -------------------------------------------------------------------------------

    def data(self) -> dict[str, object]:
        use = next(iter(self.ctx.uses.values()), None)
        params = use.params if use is not None else {}
        return {
            "title": str(params.get("Title") or "Notes"),
            "placeholder": str(params.get("Placeholder") or "Write a note"),
            "max_length": int(params.get("Max_Length") or 0),
            "text": self.text,  # the text as the Popup opens; later updates leave it alone
            "status": self.status,
        }

    @action
    def toggle(self, event: Event) -> None:
        self.ctx.popup(POPUP, data=self.data())

    @action
    def edit(self, event: Event, text: str) -> None:
        """The editor's text changed: remember it and write it ``Autosave_Ms`` after the last
        change."""
        with self.lock:
            self.text = text
            if text == self.saved:
                return
            if self.timer is not None:
                self.timer.cancel()
            use = self.ctx.uses.get(event.use) or next(iter(self.ctx.uses.values()), None)
            ms = DEFAULT_AUTOSAVE_MS
            if use is not None and isinstance(use.params.get("Autosave_Ms"), int | float):
                ms = float(use.params["Autosave_Ms"])
            self.timer = threading.Timer(max(ms, 0.0) / 1000.0, self.save)
            self.timer.daemon = True
            self.timer.start()
        self.show("Saving")

    # -- saving ----------------------------------------------------------------------------------

    def save(self) -> None:
        """Write the text if it differs from the file (on the timer's thread, or at stop)."""
        with self.lock:
            text = self.text
            if text == self.saved:
                return
        try:
            write_notes(self.path, text)
        except OSError as exc:
            self.ctx.log.warning(f"the note could not be saved ({exc.strerror or exc})")
            self.ctx.call_soon(lambda: self.show("Not saved"))
            return
        with self.lock:
            self.saved = text
            still = self.text != text
        self.ctx.call_soon(lambda: self.show("Saving" if still else "Saved"))

    def show(self, status: str) -> None:
        """Say the status in the open Popup (loop thread)."""
        self.status = status
        if self.ctx.is_popup_open(POPUP):
            self.ctx.update_popup(POPUP, self.data())
