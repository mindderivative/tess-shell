"""The Screenshot module: a capture through the desktop's screenshot portal (Screenshot Module).

The portal owns the permission and the selection; the module owns the delay, the file and the
message. The pure parts (the file name, the folder, the portal's answer) are plain functions;
:class:`ScreenshotMixin` is the state and the actions. The shipped module extends ``Module``
directly and keeps its ``@action`` methods."""

from __future__ import annotations

import asyncio
import os
import shutil
import time
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import TYPE_CHECKING, Any
from urllib.parse import unquote, urlparse

if TYPE_CHECKING:
    from tess_shell.modules.context import UseRecord
    from tess_shell.modules.ticks import Cancellable

PORTAL = "org.freedesktop.portal.Desktop"
PATH = "/org/freedesktop/portal/desktop"
INTERFACE = "org.freedesktop.portal.Screenshot"
IDLE, COUNTING, WAITING = "IDLE", "COUNTING", "WAITING"
MODES = ("FULL", "WINDOW", "REGION")
MAX_DELAY = 60
LABELS = {"FULL": "full screen", "WINDOW": "window", "REGION": "region"}
UNREADABLE = "Could not read the screenshot"
DENIED = "No permission to capture the screen"


def mode_of(value: Any) -> str:
    """A ``Mode`` param: ``FULL``, ``WINDOW`` or ``REGION``; ``ValueError`` otherwise."""
    text = str(value).strip().upper()
    if text not in MODES:
        raise ValueError(f"Mode is one of {', '.join(MODES)}, not {value!r}")
    return text


def delay_of(value: Any) -> int:
    """A ``Delay`` param as whole seconds, 0 to 60; ``ValueError`` otherwise."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("Delay is a number of seconds")
    if not 0 <= value <= MAX_DELAY:
        raise ValueError(f"Delay is 0 to {MAX_DELAY} seconds, not {value}")
    return int(value)


def pictures_folder(environ: Mapping[str, str] | None = None, home: Path | None = None) -> Path:
    """The Pictures folder: ``XDG_PICTURES_DIR`` in ``user-dirs.dirs``, else ``~/Pictures``."""
    env = os.environ if environ is None else environ
    base = home or Path(env.get("HOME") or Path.home())
    config = Path(env.get("XDG_CONFIG_HOME") or base / ".config") / "user-dirs.dirs"
    try:
        for line in config.read_text(encoding="utf-8").splitlines():
            key, _, value = line.partition("=")
            if key.strip() == "XDG_PICTURES_DIR":
                text = value.strip().strip('"').replace("$HOME", str(base))
                if text:
                    return Path(text)
    except OSError:
        pass
    return base / "Pictures"


def folder_of(param: Any, environ: Mapping[str, str] | None = None) -> Path:
    """The folder files go to: the ``Folder`` param, else ``Screenshots`` in the Pictures folder."""
    text = str(param or "").strip()
    return Path(text).expanduser() if text else pictures_folder(environ) / "Screenshots"


def file_name(at: float) -> str:
    return time.strftime("Screenshot_%Y%m%d_%H%M%S.png", time.localtime(at))


def path_of(uri: Any) -> Path | None:
    """The file a portal ``uri`` names; ``None`` for anything that is not a local file."""
    parsed = urlparse(str(uri))
    if parsed.scheme != "file" or not parsed.path:
        return None
    return Path(unquote(parsed.path))


def free_name(folder: Path, name: str) -> Path:
    """``name`` in ``folder``; a second capture in the same second gets a number."""
    target = folder / name
    n = 1
    while target.exists():
        n += 1
        target = folder / f"{Path(name).stem}_{n}{Path(name).suffix}"
    return target


def save_copy(source: Path, folder: Path, at: float) -> Path:
    """Write the captured file to ``folder``; raises ``OSError`` when it cannot."""
    folder.mkdir(parents=True, exist_ok=True)
    target = free_name(folder, file_name(at))
    shutil.copyfile(source, target)
    return target


MAX_IMAGE = 64 << 20  # the engine's limit for one clipboard write
NOT_WRITABLE = "the folder is not writable"


def copy_image(source: Path, copy: Callable[[bytes], bool]) -> bool:
    """Read the captured file once and hand its bytes to ``copy`` (the clipboard); False when the
    file is too large or ``copy`` refuses. Never raises."""
    try:
        if source.stat().st_size > MAX_IMAGE:
            return False
        return bool(copy(source.read_bytes()))
    except Exception:
        return False


def message_for(
    code: int,
    results: Mapping[str, Any],
    save: bool,
    folder: Path,
    at: float,
    copy: Callable[[bytes], bool] | None = None,
) -> str:
    """What happened, as the short message the module shows (empty after a cancel). ``copy``, when
    given, puts the image on the clipboard (it returns whether it did). Reads the file; runs on a
    worker thread."""
    if code == 1:
        return ""
    if code != 0:
        return DENIED
    source = path_of(results.get("uri", ""))
    if source is None or not source.is_file():
        return UNREADABLE
    copied = copy_image(source, copy) if copy is not None else None
    name = ""
    if save:
        try:
            name = save_copy(source, folder, at).name
        except OSError:
            return (
                f"Copied, could not save: {NOT_WRITABLE}"
                if copied
                else f"Could not save: {NOT_WRITABLE}"
            )
    if copied is None:
        return f"Saved {name}" if save else "Screenshot taken"
    if copied:
        return f"Copied and saved {name}" if save else "Copied"
    return (
        f"Saved {name}, could not copy to the clipboard"
        if save
        else ("Could not copy to the clipboard")
    )


class ScreenshotMixin:
    """The state of the capture (one at a time across uses) and its actions. ``ctx`` is the
    module's context."""

    ctx: Any

    def __init__(self) -> None:
        self.state = IDLE
        self.using: str | None = None  # the key of the use that is capturing
        self.left = 0
        self.message: dict[str, str] = {}
        self.tick: Cancellable | None = None
        self.serial = 0
        self.token = ""
        self.warned_clipboard = False
        self.chosen = "REGION"  # what the capture asked for: the tooltip and the announcement

    # -- the module's lifecycle --

    def validate_use(self, use: UseRecord) -> None:
        mode_of(use.params.get("Mode", "REGION"))
        delay_of(use.params.get("Delay", 0))

    def start(self) -> None:
        self.ctx.dbus.session().proxy(PORTAL, PATH, INTERFACE)  # watch the portal: ``available``
        for use in list(self.ctx.uses.values()):
            self.publish(use)

    def use_added(self, use: UseRecord) -> None:
        self.publish(use)

    def reload(self) -> None:
        for use in list(self.ctx.uses.values()):
            self.publish(use)

    def stop(self) -> None:
        self.cancel_tick()
        if self.state == WAITING:
            self.close_request()

    # -- what is shown --

    def publish(self, use: UseRecord) -> None:
        mode = mode_of(use.params.get("Mode", "REGION"))
        mine = self.using == use.key and self.state != IDLE
        busy = self.state != IDLE
        state = self.state if mine else IDLE
        if mine:
            tooltip = "Cancel screenshot"
        else:
            tooltip = f"Take screenshot ({LABELS[mode]})"
        name = tooltip if not busy or mine else f"{tooltip}, busy"
        self.ctx.send("state", state, use=use)
        self.ctx.send("seconds", self.left if mine and self.state == COUNTING else 0, use=use)
        self.ctx.send("message", self.message.get(use.key, ""), use=use)
        self.ctx.send("has_message", bool(self.message.get(use.key)), use=use)
        self.ctx.send("busy", mine, use=use)
        self.ctx.send("tooltip", tooltip, use=use)
        self.ctx.send("name", name, use=use)
        self.ctx.send("text", str(self.left) if mine and self.state == COUNTING else "", use=use)

    def publish_all(self) -> None:
        for use in list(self.ctx.uses.values()):
            self.publish(use)

    # -- the actions' work --

    def use_of(self, event: Any) -> UseRecord | None:
        return self.ctx.uses.get(event.use)  # type: ignore[no-any-return]

    def do_capture(self, event: Any, mode: str | None = None) -> None:
        """A press: starts a capture, or cancels the one that is running (a press while counting or
        waiting ends it). A second capture from another use while one runs is ignored."""
        use = self.use_of(event)
        if use is None:
            return
        if self.state != IDLE:
            if self.using == use.key:
                self.do_cancel(event)
            return
        self.message.pop(use.key, None)
        delay = delay_of(use.params.get("Delay", 0))
        self.using = use.key
        self.chosen = mode_of(mode or use.params.get("Mode", "REGION"))
        if delay > 0:
            self.state, self.left = COUNTING, delay
            self.tick = self.ctx.on_tick("second", self.count_down)
            self.publish_all()
            what = LABELS[self.chosen]
            self.ctx.announce(f"Screenshot ({what}) in {delay} seconds", politeness="polite")
        else:
            self.call_portal(use)

    def do_cancel(self, event: Any) -> None:
        if self.state == IDLE:
            return
        self.cancel_tick()
        if self.state == WAITING:
            self.close_request()  # the portal answers with code 1: back to IDLE then
            return
        self.reset()
        self.publish_all()

    def reset(self) -> None:
        self.state, self.using, self.left = IDLE, None, 0

    def cancel_tick(self) -> None:
        if self.tick is not None:
            self.tick.cancel()
            self.tick = None

    def count_down(self) -> None:
        self.left -= 1
        use = self.ctx.uses.get(self.using or "")
        if use is None:
            self.cancel_tick()
            self.reset()
            return
        if self.left > 0:
            self.publish_all()
            return
        self.cancel_tick()
        self.call_portal(use)

    # -- the portal --

    def call_portal(self, use: UseRecord) -> None:
        self.state, self.left = WAITING, 0
        self.serial += 1
        self.token = f"tess_shell_{os.getpid()}_{self.serial}"
        copy = bool(use.params.get("Copy_To_Clipboard", True))
        save = bool(use.params.get("Save", True)) or not copy
        writer = self.clipboard_writer() if copy else None
        if not use.params.get("Save", True) and not copy:
            self.ctx.log.warning("Copy_To_Clipboard and Save are both false: Save is used")
        folder = folder_of(use.params.get("Folder", ""))
        self.publish_all()
        bus = self.ctx.dbus.session()
        future = bus.run(self.portal(bus, self.token, save, folder, writer))

        def done(f: Any) -> None:
            try:
                message = f.result()
            except Exception as exc:
                self.ctx.log.warning(f"the screenshot portal failed ({exc})")
                message = "The screenshot service did not answer"
            self.ctx.call_soon(lambda: self.finished(message))

        future.add_done_callback(done)

    def clipboard_writer(self) -> Callable[[bytes], bool]:
        """The function that puts a PNG on the clipboard, or one that always says no (with one
        warning naming why) when the desktop or the engine has no clipboard."""
        try:
            port = self.ctx.clipboard
            if port.available:
                writer: Callable[[bytes], bool] = port.write_image
                return writer
            reason = port.reason
        except Exception:
            reason = "the shell has no clipboard"
        if not self.warned_clipboard:
            self.warned_clipboard = True
            self.ctx.log.warning(f"Copy_To_Clipboard: the clipboard is not available: {reason}")
        return lambda png: False

    async def portal(
        self,
        bus: Any,
        token: str,
        save: bool,
        folder: Path,
        copy: Callable[[bytes], bool] | None = None,
    ) -> str:
        # the portal's own dialog picks what to capture: the ``target`` option and what
        # ``AvailableTargets`` means on KDE are not settled, so none is sent (Screenshot Module)
        code, results = await bus.request(
            PORTAL,
            PATH,
            INTERFACE,
            "Screenshot",
            [""],
            "s",
            {"interactive": ("b", True)},
            token=token,
        )
        at = time.time()
        return await asyncio.to_thread(message_for, code, results, save, folder, at, copy)

    def close_request(self) -> None:
        bus = self.ctx.dbus.session()
        bus.run(bus.close_request(PORTAL, self.token))

    def finished(self, message: str) -> None:
        key = self.using
        self.reset()
        if key is not None:
            if message:
                self.message[key] = message
            else:
                self.message.pop(key, None)
        self.publish_all()
        if message:
            failed = (
                message in (UNREADABLE, DENIED)
                or message.startswith(("Could not", "The "))
                or "could not" in message
            )
            self.ctx.announce(message, politeness="assertive" if failed else "polite")
