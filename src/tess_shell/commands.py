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
            **processes,
            "errors": self._errors(),
            **recovery,
        }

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
