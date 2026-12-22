"""What the shell does for its control interface (``services/control.py``): the loop-side half.

``ShellCommands`` holds the manager, the module host and the reloader. ``status``, ``surface``,
``close_popup``, ``call`` and ``set_log_level`` run on the loop thread (the interface queues them
with ``call_soon``); ``reload_validate`` runs on a worker thread, ``quit`` on any.
"""

from __future__ import annotations

import concurrent.futures
import difflib
import sys
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from loguru import logger

from tess_shell import __version__
from tess_shell.config.settings import LEVELS
from tess_shell.logging import set_level
from tess_shell.modules.actions import action_spec, actions_of
from tess_shell.modules.host import ActionError, ModuleHost
from tess_shell.reloader import Outcome, Reloader
from tess_shell.services.control import CommandError
from tess_shell.services.shortcuts import Action
from tess_shell.surfaces.manager import SurfaceManager


def versions() -> dict[str, str]:
    """The versions of the shell and what it stands on (the ``version`` command's keys)."""
    from importlib.metadata import version

    import tess_dl
    import tess_el

    return {
        "shell": __version__,
        "tess_re": version("tesserae-engine"),
        "tess_el": tess_el.__version__,
        "tess_dl": tess_dl.__version__,
        "python": ".".join(map(str, sys.version_info[:3])),
    }


def _as_command_result(future: concurrent.futures.Future[Any]) -> concurrent.futures.Future[Any]:
    """``future`` with its ``ActionError`` as the ``CommandError`` of a failed control call."""
    out: concurrent.futures.Future[Any] = concurrent.futures.Future()

    def done(finished: concurrent.futures.Future[Any]) -> None:
        exc = finished.exception()
        if isinstance(exc, ActionError):
            out.set_exception(CommandError(str(exc), "ActionFailed"))
        elif exc is not None:
            out.set_exception(exc)
        else:
            out.set_result(finished.result())

    future.add_done_callback(done)
    return out


LAUNCHER = "Launcher"  # the Panel a dmenu is shown in
DMENU_MODULE = "Applications"
DMENU_LINES = 2000  # at most, and at most DMENU_WIDTH characters each (IPC and CLI > Dmenu)
DMENU_WIDTH = 200


@dataclass(frozen=True, slots=True)
class DmenuTicket:
    """A dmenu that is open: ``future`` holds ``(True, line)`` when a line was chosen and
    ``(False, "")`` when the user canceled. The control service waits on it without holding up
    the loop."""

    future: concurrent.futures.Future[tuple[bool, str]]


def check_dmenu_lines(lines: object) -> list[str]:
    """The lines of a dmenu as a list of strings, or ``CommandError`` (``BadArguments``) for more
    than the limits, a NUL byte or something that is not text."""
    if not isinstance(lines, list) or not lines:
        raise CommandError("a dmenu needs at least one line", "BadArguments")
    if len(lines) > DMENU_LINES:
        raise CommandError(f"a dmenu takes at most {DMENU_LINES} lines", "BadArguments")
    for line in lines:
        if not isinstance(line, str) or len(line) > DMENU_WIDTH or "\0" in line:
            raise CommandError(
                f"a dmenu line is text of at most {DMENU_WIDTH} characters with no NUL byte",
                "BadArguments",
            )
    return list(lines)


class ShellCommands:
    """The shell's side of the control interface."""

    def __init__(
        self,
        manager: SurfaceManager,
        host: ModuleHost,
        reloader: Reloader,
        stop: Callable[[], None],
        errors: Callable[[], list[dict[str, Any]]],
    ) -> None:
        self.manager = manager
        self.host = host
        self.reloader = reloader
        self._stop = stop
        self._errors = errors
        # the five fixed shortcut actions (Focus and Keyboard), run by a global key: shortcut mode
        # (``surfaces/mode_driver.py``). An action with no entry is "not built" and a press of it
        # does nothing
        self.fixed_actions: dict[str, Callable[[], None]] = manager.mode.actions()
        # what the shell kept of its crashes (``recovery.py``): set by the app; ``None`` in a test
        self.recovery: Callable[[], dict[str, Any]] | None = None
        self.dmenu_state: tuple[str, concurrent.futures.Future[tuple[bool, str]]] | None = None
        self._hidden_watch = manager.watch_hidden(self._launcher_hidden)

    # -- loop thread ------------------------------------------------------------------------------

    def press(self, action: Action) -> None:
        """A global shortcut was pressed (``services.shortcuts``, on the loop thread): the same
        command the control interface runs for ``Toggle``, ``Show``, ``Hide`` and ``Call``, with no
        trip through the bus. A key press never opens a Popup (``control_surface`` refuses one)."""
        if action.kind == "fixed":
            hook = self.fixed_actions.get(action.target)
            if hook is None:
                logger.debug(f"shortcut {action.id}: not built; nothing done")
                return
            hook()
            return
        if action.kind in ("toggle", "show", "hide"):
            self._surface_press(action, action.kind.title(), action.target)
            return
        handler = action.handler
        if handler is None:
            logger.debug(f"shortcut {action.id}: no handler")
        elif handler.builtin:
            self._surface_press(action, handler.action, str(handler.args.get("Target", "")))
        else:
            try:
                self.host.call_named(handler.module, handler.action, handler.args)
            except ActionError as exc:
                logger.warning(f"shortcut {action.id} ({action.where}): {exc}")

    def _surface_press(self, action: Action, verb: str, name: str) -> None:
        ok, message = self.manager.control_surface(verb, name)
        if ok:
            logger.debug(f"shortcut {action.id}: {message}")
        else:
            logger.warning(f"shortcut {action.id} ({action.where}): {message}")

    def status(self) -> dict[str, Any]:
        """The state of the shell: versions, monitors, surfaces, module names, last errors. Names,
        kinds and flags only: never the value of a param and never a line of the log."""
        infos = self.manager.surface_infos()
        monitors: dict[tuple[str, str], None] = {}
        for i in infos:
            monitors[(i.monitor, i.output)] = None
        recovery = {} if self.recovery is None else {"recovery": self.recovery()}
        # the modules that run in a process of their own: only when there are some
        listed = [] if self.host.processes is None else self.host.processes.status()
        processes = {"module_processes": listed} if listed else {}
        return {
            "version": versions(),
            "monitors": [{"name": m, "output": o} for m, o in monitors],
            "surfaces": [
                {"name": i.name, "kind": i.kind, "shown": i.shown, "output": i.output}
                for i in infos
            ],
            "modules": sorted(self.host.loaded),
            **self._capabilities(),
            **processes,
            "errors": self._errors(),
            **recovery,
        }

    def _capabilities(self) -> dict[str, Any]:
        """``capabilities``: the names a module declares in its ``Manifest`` (Network, Process,
        Files), only for those that declare any. Names only: never a value of a param."""
        declared = {
            name: caps
            for name, loaded in sorted(self.host.loaded.items())
            if (manifest := loaded.definition.manifest) is not None
            and (caps := manifest.capabilities())
        }
        return {"capabilities": declared} if declared else {}

    def list_actions(self) -> dict[str, Any]:
        """What ``call`` and ``show``, ``hide`` and ``toggle`` accept (IPC and CLI > Listing
        Actions): each running module with its ``@action`` names and the names of their arguments
        (read from the signature: never a value, never a default), and the Bars, Panels and Frames.
        ``call`` names a module, so a module is listed once."""
        modules: list[dict[str, Any]] = []
        for name in sorted(self.host.loaded):
            loaded = self.host.loaded[name]
            if loaded.state != "running":
                continue
            actions = [
                {"name": a, "args": list(action_spec(getattr(loaded.instance, a)).names)}
                for a in actions_of(type(loaded.instance))
            ]
            modules.append({"name": name, "module": name, "actions": actions})
        seen: dict[str, str] = {}
        for info in self.manager.surface_infos():
            seen.setdefault(info.name, info.kind)
        surfaces = [{"name": n, "kind": k} for n, k in sorted(seen.items())]
        return {"modules": modules, "surfaces": surfaces}

    def dmenu(self, lines: list[str], prompt: str) -> DmenuTicket:
        """Show ``lines`` in the launcher Panel and answer when the user decides (IPC and CLI >
        Dmenu). One at a time and not while the launcher is open (``Busy``). The lines are never
        logged; the answer goes only to the caller."""
        check_dmenu_lines(lines)
        loaded = self.host.loaded.get(DMENU_MODULE)
        keys = self.manager.panel_uses(LAUNCHER)
        if loaded is None or loaded.state != "running" or not keys:
            raise CommandError(
                f"there is no {LAUNCHER} Panel to show a dmenu in (name Toggle_{LAUNCHER} in "
                "Shortcuts, or write the Panel)",
                "Failed",
            )
        shown = [i for i in self.manager.surface_infos() if i.name == LAUNCHER and i.shown]
        if self.dmenu_state is not None or shown:
            raise CommandError("another dmenu or the launcher is open", "Busy")
        key = next((k for k in keys if k.startswith(f"{DMENU_MODULE}@")), None)
        future: concurrent.futures.Future[tuple[bool, str]] = concurrent.futures.Future()

        def done(line: str | None) -> None:
            self._dmenu_over(future, (False, "") if line is None else (True, line))

        module: Any = loaded.instance
        opened = module.dmenu_open(key, lines, prompt[:200], done) if key else False
        if not opened:
            raise CommandError("the launcher cannot show a dmenu now", "Busy")
        self.dmenu_state = (key or "", future)
        self.manager.control_surface("Show", LAUNCHER)
        return DmenuTicket(future)

    def _dmenu_over(
        self, future: concurrent.futures.Future[tuple[bool, str]], answer: tuple[bool, str]
    ) -> None:
        if self.dmenu_state is not None and self.dmenu_state[1] is future:
            self.dmenu_state = None
        if not future.done():
            future.set_result(answer)

    def dmenu_cancel(self) -> None:
        """The caller gave up (its timeout): the session ends and the Panel hides."""
        state = self.dmenu_state
        if state is None:
            return
        key, future = state
        self._dmenu_over(future, (False, ""))
        loaded = self.host.loaded.get(DMENU_MODULE)
        if loaded is not None:
            module: Any = loaded.instance
            module.dmenu_end(key)
        self.manager.control_surface("Hide", LAUNCHER)

    def _launcher_hidden(self, name: str) -> None:
        """The launcher Panel went (Escape, a click away, a key, a timer): a dmenu in it is over."""
        if name != LAUNCHER or self.dmenu_state is None:
            return
        key, future = self.dmenu_state
        self._dmenu_over(future, (False, ""))
        loaded = self.host.loaded.get(DMENU_MODULE)
        if loaded is not None:
            module: Any = loaded.instance
            module.dmenu_end(key)

    def surface(self, action: str, name: str) -> tuple[bool, str]:
        return self.manager.control_surface(action, name)

    def close_popup(self) -> None:
        self.manager.popups.close_named()

    def exit_shortcut_mode(self) -> bool:
        """``Exit_Shortcut_Mode`` for the command line: the way out of the mode whatever window
        has the keyboard. True when the shell was in the mode."""
        was = self.manager.mode.machine.on
        self.manager.mode.exit()
        return was

    def call(self, module: str, action: str, values: list[Any]) -> Any:
        try:
            result = self.host.call_action(module, action, values)
        except ActionError as exc:
            raise CommandError(str(exc), "ActionFailed") from exc
        if isinstance(result, concurrent.futures.Future):
            # an action of a module in a process: it answers later
            return _as_command_result(result)
        return result

    def set_log_level(self, level: str) -> None:
        name = level.upper()
        if name not in LEVELS:
            close = difflib.get_close_matches(name, LEVELS, n=2)
            hint = f" (did you mean {' or '.join(close)}?)" if close else ""
            raise CommandError(
                f"no log level {level}{hint}; the levels: {', '.join(LEVELS)}", "BadArguments"
            )
        if not set_level(name):
            raise CommandError("logging is not configured", "Failed")
        if self.host.processes is not None:
            self.host.processes.set_level(name)  # the module processes log at the same level

    def reload_apply(self, ticket: Any) -> tuple[bool, str]:
        outcome = self.reloader.apply_for_control(ticket)
        return outcome.ok, outcome.message

    # -- any other thread -------------------------------------------------------------------------

    def reload_validate(self) -> Any:
        """Check the files (this blocks on them). A refusal is ``(False, errors)``; else the
        ticket ``reload_apply`` applies."""
        got = self.reloader.validate_for_control()
        if isinstance(got, Outcome):
            return (got.ok, got.message)
        return got

    def quit(self) -> None:
        self._stop()
