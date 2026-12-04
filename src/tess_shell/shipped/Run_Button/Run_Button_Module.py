"""The Run_Button: a button that runs a command written in the file and shows how it went.

``Command`` is one string split into words with :func:`shlex.split` and started with no shell: no
variable, no ``~``, no pattern, no pipe reaches the program unchanged by anything but quoting. A
command is only ever a ``Command`` param written in a config file.
"""

from __future__ import annotations

import os
import shlex
import subprocess
import threading
import time
from typing import TYPE_CHECKING, Any

from tess_shell import Module, action

if TYPE_CHECKING:
    from tess_shell.module import Event
    from tess_shell.modules.context import UseRecord
    from tess_shell.modules.ticks import Cancellable

RESULT_SECONDS = 3.0  # how long a result glyph stays
GLYPHS = {
    "IDLE": "",
    "RUNNING": "mdi:clock-outline",
    "RESULT_OK": "mdi:check",
    "RESULT_ERROR": "mdi:alert-circle",
}


def words_of(command: str) -> list[str]:
    """The words of a command string, as quoting says (no expansion of any kind). Raises
    ``ValueError`` for an empty command or a quote that is not closed."""
    words = shlex.split(command)
    if not words:
        raise ValueError("Command is empty: write the program and its arguments")
    return words


def derive(label: str, command: str, state: str, detail: str, asking: bool) -> dict[str, Any]:
    """Everything the layout shows for one button."""
    hint = {
        "IDLE": command,
        "RUNNING": f"Running {command}",
        "RESULT_OK": "Done",
        "RESULT_ERROR": detail,
    }[state]
    word = {"RUNNING": ", running", "RESULT_OK": ", done", "RESULT_ERROR": ", failed"}.get(
        state, ""
    )
    return {
        "state": state,
        "asking": asking,
        "running": state == "RUNNING",
        "glyph": GLYPHS[state],
        "hint": hint,
        "name": f"{label}{word}",
    }


class Run_Button(Module):
    def __init__(self) -> None:
        self.state: dict[str, tuple[str, str]] = {}  # use key -> (state, detail)
        self.asking: set[str] = set()
        self.until: dict[str, float] = {}  # use key -> when a result goes back to IDLE
        self.tick: Cancellable | None = None
        self.lock = threading.Lock()

    def validate_use(self, use: UseRecord) -> None:
        try:
            words_of(str(use.params.get("Command", "")))
        except ValueError as exc:
            raise ValueError(f"Command: {exc}") from exc

    def start(self) -> None:
        for use in list(self.ctx.uses.values()):
            self.use_added(use)

    def use_added(self, use: UseRecord) -> None:
        self.publish(use)

    def use_removed(self, use: UseRecord) -> None:
        with self.lock:
            self.state.pop(use.key, None)
            self.until.pop(use.key, None)
            self.asking.discard(use.key)

    def stop(self) -> None:
        if self.tick is not None:
            self.tick.cancel()
            self.tick = None

    # -- what is shown ---------------------------------------------------------------------------

    def publish(self, use: UseRecord) -> None:
        with self.lock:
            state, detail = self.state.get(use.key, ("IDLE", ""))
            asking = use.key in self.asking
        derived = derive(
            str(use.params.get("Label", "Run")),
            str(use.params.get("Command", "")),
            state,
            detail,
            asking,
        )
        for key, value in derived.items():
            self.ctx.send(key, value, use=use)

    def set_state(self, use: UseRecord, state: str, detail: str = "") -> None:
        with self.lock:
            self.state[use.key] = (state, detail)
            if state in ("RESULT_OK", "RESULT_ERROR"):
                self.until[use.key] = time.monotonic() + RESULT_SECONDS
        self.publish(use)
        if state in ("RESULT_OK", "RESULT_ERROR"):
            self.ctx.call_soon(self.arm)

    def arm(self) -> None:
        """On the loop thread: tick once a second while a result is on screen (and only then)."""
        if self.tick is None:
            self.tick = self.ctx.on_tick("second", self.expire)

    def expire(self) -> None:
        now = time.monotonic()
        with self.lock:
            done = [k for k, t in self.until.items() if t <= now]
            for key in done:
                del self.until[key]
                self.state[key] = ("IDLE", "")
            left = bool(self.until)
        for key in done:
            use = self.ctx.uses.get(key)
            if use is not None:
                self.publish(use)
        if not left and self.tick is not None:
            self.tick.cancel()
            self.tick = None

    # -- the actions -----------------------------------------------------------------------------

    def use_of(self, event: Event) -> UseRecord | None:
        return self.ctx.uses.get(event.use)

    @action
    def press(self, event: Event) -> None:
        use = self.use_of(event)
        if use is None or self.state.get(use.key, ("IDLE", ""))[0] == "RUNNING":
            return
        if use.params.get("Confirm"):
            with self.lock:
                self.asking.add(use.key)
            self.publish(use)
            return
        self.run(use)

    @action
    def confirm(self, event: Event) -> None:
        use = self.use_of(event)
        if use is None:
            return
        with self.lock:
            self.asking.discard(use.key)
        self.run(use)

    @action
    def cancel(self, event: Event) -> None:
        use = self.use_of(event)
        if use is None:
            return
        with self.lock:
            self.asking.discard(use.key)
        self.publish(use)

    def run(self, use: UseRecord) -> None:
        try:
            words = words_of(str(use.params.get("Command", "")))
        except ValueError as exc:
            self.set_state(use, "RESULT_ERROR", str(exc))
            return
        self.set_state(use, "RUNNING")
        threading.Thread(target=self.work, args=(use, words), daemon=True).start()

    def work(self, use: UseRecord, words: list[str]) -> None:
        """Start the program and wait for it (on its own thread): the result is its exit code."""
        try:
            child = subprocess.Popen(  # noqa: S603 - argv, no shell: the words are as written
                words,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
                env=dict(os.environ),
            )
            code = child.wait()
        except OSError as exc:
            self.ctx.log.warning(f"{use.key}: {words[0]} did not start ({exc.strerror or exc})")
            self.set_state(
                use, "RESULT_ERROR", f"Could not start {words[0]}: {exc.strerror or exc}"
            )
            return
        if code == 0:
            self.set_state(use, "RESULT_OK")
        else:
            self.set_state(use, "RESULT_ERROR", f"Exited with code {code}")
