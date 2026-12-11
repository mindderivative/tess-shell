"""The engine's clipboard as ``ctx.clipboard`` (Clipboard History Module).

The engine (``tesserae-engine`` from 0.6.18.dev6) has an App clipboard: a ``clipboard_changed``
event that carries the MIME types on offer and nothing else, and ``read_event`` that binds a read
to that event, so a selection that changed since is never read by mistake. Older engines have no
clipboard: the port is then not available and a module that needs it hides itself.

There is one handler per event in the engine; this class owns it and hands each change to every
subscriber. Nothing is connected until a module subscribes."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from loguru import logger

from tess_shell.services.api import ClipboardChange

TEXT = "text/plain;charset=utf-8"
PLAIN = "text/plain"
SECRET_MIME = "x-kde-passwordmanagerhint"
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
IMAGE_LIMIT = 64 << 20  # bytes: what the engine accepts in one write
READ_LIMIT = 1 << 20  # bytes: a larger selection is not read into the history
READ_TIMEOUT = 0.5  # seconds: the owner of the selection answers or the read is skipped


class _Subscription:
    def __init__(self, owner: EngineClipboard, callback: Callable[[ClipboardChange], None]) -> None:
        self._owner = owner
        self._callback: Callable[[ClipboardChange], None] | None = callback

    def cancel(self) -> None:
        if self._callback is not None:
            self._owner.drop(self._callback)
            self._callback = None


class EngineClipboard:
    """``app`` is the engine's ``App``. Loop thread for ``on_change`` and its callbacks;
    ``read_text`` may be called from a worker thread (the engine's clipboard is thread-safe)."""

    def __init__(self, app: Any) -> None:
        self._app = app
        self._subs: list[Callable[[ClipboardChange], None]] = []
        self._probed: bool | None = None
        self._reason = ""
        self._attached = False

    def _clip(self) -> Any:
        return self._app.clipboard

    def _probe(self) -> bool:
        if self._probed is not None:
            return self._probed
        try:
            clip = self._clip()
        except AttributeError:
            clip = None
        if clip is None or not hasattr(clip, "read_event"):
            self._reason = "this engine has no clipboard (tesserae-engine 0.6.18.dev6 or later)"
            self._probed = False
        else:
            try:
                protocol = clip.supported()
            except Exception:
                protocol = None
            if protocol is None:
                self._reason = "the desktop offers no data-control protocol for the clipboard"
            self._probed = protocol is not None
        return self._probed

    @property
    def available(self) -> bool:
        return self._probe()

    @property
    def reason(self) -> str:
        self._probe()
        return self._reason

    def on_change(self, callback: Callable[[ClipboardChange], None]) -> _Subscription:
        self._subs.append(callback)
        if not self._attached and self._probe():
            self._attached = True
            self._app.on("clipboard_changed", self._changed)
        return _Subscription(self, callback)

    def drop(self, callback: Callable[[ClipboardChange], None]) -> None:
        if callback in self._subs:
            self._subs.remove(callback)
        if not self._subs and self._attached:
            self._attached = False
            try:
                self._app.off("clipboard_changed")
            except Exception:
                logger.debug("clipboard: the handler could not be removed", exc_info=True)

    def _changed(self, event: Any) -> None:
        mimes = tuple(str(m) for m in getattr(event, "mimes", ()) or ())
        change = ClipboardChange(
            mimes,
            bool(getattr(event, "primary", False)),
            bool(getattr(event, "own", False)),
            event,
        )
        for callback in list(self._subs):
            try:
                callback(change)
            except Exception:
                logger.opt(exception=True).error("clipboard: a subscriber raised")

    def read_text(self, change: ClipboardChange) -> str | None:
        if not self._probe():
            return None
        if any(m.lower() == SECRET_MIME for m in change.mimes):
            return None  # defense in depth: a flagged offer is never read, whoever asks
        clip = self._clip()
        for mime in (TEXT, PLAIN):
            if mime in change.mimes:
                data = clip.read_event(change.event, mime, READ_TIMEOUT)
                if data is None or len(data) > READ_LIMIT:
                    return None
                return bytes(data).decode("utf-8", errors="replace")
        return None

    def write_image(self, png: bytes) -> bool:
        if not self._probe() or not png.startswith(PNG_MAGIC) or len(png) > IMAGE_LIMIT:
            return False
        try:
            return bool(self._clip().write({"image/png": bytes(png)}))
        except Exception:
            return False

    def write_text(self, text: str) -> bool:
        if not self._probe():
            return False
        data = text.encode("utf-8")
        try:
            return bool(self._clip().write({TEXT: data, PLAIN: data}))
        except Exception:
            return False
