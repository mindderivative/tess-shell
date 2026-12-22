"""The control commands (``reload``, ``quit``, ``status``, ``show``, ``hide``, ``toggle``, ``call``,
``log-level``): a thin client of the shell's own D-Bus interface (IPC and CLI > The Command Line).

Fast to start: this module imports the standard library and ``jeepney`` (a blocking, pure Python
D-Bus client) and nothing else of the shell: never the engine, Loguru, the TDL parser, TEL or
``dbus-fast``, so a command from a keyboard shortcut costs about what a bare Python start and one
bus call cost (``tests/test_client_fast.py`` lists the imported modules). The names of the bus, the
object and the interface are repeated here from ``services/control.py`` for that reason; a test
keeps the two equal.

Exit codes (IPC and CLI > Exit Codes of the Client): 0 done, 1 the command ran and failed (an
unknown name, a rejected action, errors in the files), 2 no session bus, 3 no shell is running, 5
the call timed out. With ``--json`` the answer is one JSON object on standard output, an error
too (``{"ok": false, "error": ..., "exit": N}``) next to the exit code, so a program that drives the
command reads one stream.
"""

from __future__ import annotations

import json
import os
import sys
from collections.abc import Sequence
from typing import Any

from tess_shell import __version__
from tess_shell.exit_codes import ExitCode
from tess_shell.options import Options

NAME = "io.github.mindderivative.TesseraeShell"
PATH = "/io/github/mindderivative/TesseraeShell"
INTERFACE = "io.github.mindderivative.TesseraeShell1"

_NO_OWNER = (
    "org.freedesktop.DBus.Error.ServiceUnknown",
    "org.freedesktop.DBus.Error.NameHasNoOwner",
)
_UNKNOWN_METHOD = (
    "org.freedesktop.DBus.Error.UnknownMethod",
    "org.freedesktop.DBus.Error.UnknownInterface",
)


class Failure(Exception):
    """A command that ends with ``code``; ``message`` is what the user reads."""

    def __init__(self, code: ExitCode, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def session_address() -> str:
    """The session bus the way ``libdbus`` finds it: ``DBUS_SESSION_BUS_ADDRESS``, else the
    systemd user bus socket in ``XDG_RUNTIME_DIR``."""
    address = os.environ.get("DBUS_SESSION_BUS_ADDRESS")
    if address:
        return address
    runtime = os.environ.get("XDG_RUNTIME_DIR")
    if runtime and os.path.exists(f"{runtime}/bus"):
        return f"unix:path={runtime}/bus"
    raise Failure(
        ExitCode.ENVIRONMENT,
        "no session bus: DBUS_SESSION_BUS_ADDRESS is not set and "
        f"{runtime or '$XDG_RUNTIME_DIR'}/bus does not exist",
    )


class Shell:
    """One connection to the session bus, for the calls of one command."""

    def __init__(self, timeout: float | None) -> None:
        from jeepney import DBusAddress
        from jeepney.io.blocking import open_dbus_connection

        self.timeout = timeout
        self.address = DBusAddress(PATH, bus_name=NAME, interface=INTERFACE)
        try:
            self.connection = open_dbus_connection(bus=session_address(), enable_fds=False)
        except Failure:
            raise
        except (OSError, KeyError, ValueError) as exc:
            raise Failure(ExitCode.ENVIRONMENT, f"cannot reach the session bus ({exc})") from exc

    def close(self) -> None:
        self.connection.close()

    def call(self, method: str, signature: str = "", body: Sequence[Any] = ()) -> tuple[Any, ...]:
        """The reply's values. Raises :class:`Failure` for an error reply, a missing shell or a
        timeout."""
        from jeepney import HeaderFields, MessageType, new_method_call

        message = new_method_call(self.address, method, signature, tuple(body))
        try:
            reply = self.connection.send_and_get_reply(message, timeout=self.timeout)
        except TimeoutError as exc:
            raise Failure(
                ExitCode.TIMEOUT,
                f"the shell did not answer within {self.timeout:g} s (its loop is busy or stuck)",
            ) from exc
        except OSError as exc:
            raise Failure(ExitCode.ENVIRONMENT, f"lost the session bus ({exc})") from exc
        if reply.header.message_type == MessageType.error:
            name = reply.header.fields.get(HeaderFields.error_name, "")
            text = str(reply.body[0]) if reply.body else ""
            raise self.failure(name, text, method)
        return tuple(reply.body)

    def failure(self, name: str, text: str, method: str) -> Failure:
        if name in _NO_OWNER:
            return Failure(ExitCode.NOT_RUNNING, "no shell is running (nobody owns the bus name)")
        if name.endswith(".Error.Busy"):
            return Failure(ExitCode.BUSY, text or "busy")
        if name in _UNKNOWN_METHOD:
            return Failure(ExitCode.CONFIG, self.older(method))
        return Failure(ExitCode.CONFIG, text or name)

    def older(self, method: str) -> str:
        """The running shell does not know a method this client sends: say both versions."""
        from jeepney import Properties

        running = "unknown"
        try:
            reply = self.connection.send_and_get_reply(
                Properties(self.address).get("Version"), timeout=self.timeout
            )
            running = str(reply.body[0][1])
        except Exception:  # an old shell with no such property: the version stays unknown
            pass
        return (
            f"the running shell (version {running}) does not know '{method}'; "
            f"this client is version {__version__}"
        )


def _emit(options: Options, text: str, data: dict[str, Any]) -> None:
    print(json.dumps(data) if options.json else text)


def _unit_warnings() -> list[str]:
    """What is wrong with the installed systemd unit's ``ExecStart`` (``tess_shell.session``)."""
    from tess_shell import session

    return session.installed_warnings()


def _print_warnings(warnings: Sequence[str]) -> None:
    for warning in warnings:
        print(f"tesserae-shell: warning: {warning}", file=sys.stderr)


def _stopped_recovery(command: str, failure: Failure) -> dict[str, Any] | None:
    """What ``status`` can still say when no shell runs (Crash Recovery and Watchdog > The Crash
    Record): the unclean starts since the last clean stop, the last crash, and whether the next
    start is a safe start. Read from the state folder; ``None`` when there is nothing to say."""
    if command != "status" or failure.code != ExitCode.NOT_RUNNING:
        return None
    from tess_shell.recovery_state import iso, state_folder, summary

    found = summary(state_folder(), shell_running=False)
    if not found.unclean and found.last_crash is None:
        return None
    return {
        "unclean_starts": found.unclean,
        "last_crash": iso(found.last_crash),
        "next_start_safe": found.next_safe,
    }


def _fail(
    options: Options,
    failure: Failure,
    warnings: Sequence[str] = (),
    recovery: dict[str, Any] | None = None,
) -> int:
    if options.json:
        data: dict[str, Any] = {"ok": False, "error": failure.message, "exit": int(failure.code)}
        if warnings:
            data["warnings"] = list(warnings)
        if recovery is not None:
            data["recovery"] = recovery
        print(json.dumps(data))
    else:
        print(f"tesserae-shell: {failure.message}", file=sys.stderr)
        if recovery is not None:
            print(*recovery_lines(recovery), sep="\n", file=sys.stderr)
        _print_warnings(warnings)
    return int(failure.code)


def _answer(options: Options, ok: bool, message: str) -> int:
    """A ``(b ok, s message)`` reply: the message on standard output when it worked, on standard
    error (as ``--json``: one object on standard output) when it did not."""
    if options.json:
        print(json.dumps({"ok": ok, "message": message}))
    elif ok:
        print(message)
    else:
        print(message, file=sys.stderr)
    return int(ExitCode.OK if ok else ExitCode.CONFIG)


def parse_argument(text: str) -> Any:
    """One ``ARG`` of ``call``: a JSON value, or the text itself when it is not valid JSON."""
    try:
        return json.loads(text)
    except ValueError:
        return text


def recovery_lines(recovery: dict[str, Any]) -> list[str]:
    """The crash facts of ``status``, from the running shell's ``recovery`` object or from the
    state folder (``next_start_safe`` instead of ``safe_start`` when no shell runs)."""
    lines = [
        "unclean starts since the last clean stop: " + str(recovery.get("unclean_starts", 0)),
        "last crash: " + str(recovery.get("last_crash") or "none"),
    ]
    skipped = recovery.get("skipped_modules") or []
    if recovery.get("safe_start"):
        lines.append(
            "safe start: user modules were not loaded"
            + (f" ({', '.join(skipped)})" if skipped else "")
            + "; `tesserae-shell reload` or a restart tries them again"
        )
    if recovery.get("next_start_safe"):
        lines.append("the next start will be a safe start: user modules will not be loaded")
    return lines


def text_status(status: dict[str, Any]) -> str:
    version = status.get("version", {})
    lines = [
        f"state: {status.get('state')}",
        f"tesserae-shell {version.get('shell')} (tess_re {version.get('tess_re')}, "
        f"python {version.get('python')})",
    ]
    monitors = status.get("monitors", [])
    lines.append(
        "monitors: " + (", ".join(f"{m['name']} ({m['output']})" for m in monitors) or "none")
    )
    surfaces = status.get("surfaces", [])
    lines.append("surfaces:" + ("" if surfaces else " none"))
    for s in surfaces:
        lines.append(
            f"  {s['name']}  {s['kind']}  {'shown' if s['shown'] else 'hidden'}  {s['output']}"
        )
    lines.append("modules: " + (", ".join(status.get("modules", [])) or "none"))
    declared = status.get("capabilities", {})
    if declared:
        lines.append(
            "declared capabilities: "
            + ", ".join(f"{n} ({' '.join(c)})" for n, c in declared.items())
        )
    processes = status.get("module_processes", [])
    if processes:
        lines.append(
            "module processes: "
            + ", ".join(
                f"{p['module']} (pid {p['pid']}, {p['state']}"
                + (f", restart {p['tries']} of 5" if p.get("tries") else "")
                + ")"
                for p in processes
            )
        )
    errors = status.get("errors", [])
    lines.append("last errors:" + ("" if errors else " none"))
    for e in errors:
        module = f" [{e['module']}]" if e.get("module") else ""
        lines.append(f"  {e['file']}:{e['line']}: {e['rule']}: {e['message']}{module}")
    if isinstance(status.get("recovery"), dict):
        lines.extend(recovery_lines(status["recovery"]))
    return "\n".join(lines)


def text_actions(listed: dict[str, Any]) -> str:
    """The listing of ``ListActions`` for a person: ``MODULE.ACTION(ARGUMENTS)`` one to a line,
    then the surfaces ``show``, ``hide`` and ``toggle`` take."""
    lines = ["actions (tesserae-shell call MODULE ACTION [ARG...]):"]
    for module in listed.get("modules", []):
        for act in module["actions"]:
            lines.append(f"  {module['name']}.{act['name']}({', '.join(act['args'])})")
    lines.append("surfaces (tesserae-shell show|hide|toggle NAME):")
    lines.extend(f"  {s['name']} ({s['kind']})" for s in listed.get("surfaces", []))
    return "\n".join(lines)


DMENU_LINES = 2000  # the limits of IPC and CLI > Dmenu (the shell checks them again)
DMENU_WIDTH = 200


def read_dmenu_lines(stream: Any) -> list[str]:
    """The lines of standard input: at most ``DMENU_LINES``, of at most ``DMENU_WIDTH`` characters,
    no NUL byte. Raises :class:`Failure` (exit 2) otherwise, before anything is shown."""
    lines = stream.read().split("\n")  # not splitlines(): a form feed is not a line end here
    if lines and lines[-1] == "":
        lines.pop()  # the newline that ends the last line
    lines = [line.removesuffix("\r") for line in lines]
    problem = None
    if not lines:
        problem = "dmenu: no lines on standard input"
    elif len(lines) > DMENU_LINES:
        problem = f"dmenu: more than {DMENU_LINES} lines"
    elif any(len(line) > DMENU_WIDTH for line in lines):
        problem = f"dmenu: a line is longer than {DMENU_WIDTH} characters"
    elif any("\0" in line for line in lines):
        problem = "dmenu: a NUL byte in a line"
    if problem is not None:
        raise Failure(ExitCode.ENVIRONMENT, problem)
    return lines


def _dmenu(shell: Shell, args: Any, options: Options) -> int:
    """Read the lines, wait for the user's choice and print it (exit 0); a cancel or the timeout
    prints nothing and exits 1. Another dmenu or the launcher being open is exit 6."""
    lines = read_dmenu_lines(sys.stdin)
    seconds = max(int(options.timeout), 0) if options.timeout else 0
    shell.timeout = None if seconds == 0 else seconds + 5.0  # the shell enforces its own
    ok, line = shell.call("Dmenu", "assi", [lines, str(args.prompt), seconds])
    if not ok:
        if options.json:
            print(json.dumps({"ok": False, "error": "no line was chosen", "exit": 1}))
        return int(ExitCode.CONFIG)
    print(json.dumps({"ok": True, "line": line}) if options.json else line)
    return int(ExitCode.OK)


def run(command: str, args: Any, options: Options) -> int:
    """Run a control command; the exit code."""
    warnings = _unit_warnings() if command == "status" else []
    try:
        shell = Shell(options.timeout)
    except Failure as failure:
        return _fail(options, failure, warnings)
    try:
        return _run(shell, command, args, options, warnings)
    except Failure as failure:
        return _fail(options, failure, warnings, _stopped_recovery(command, failure))
    finally:
        shell.close()


def _run(
    shell: Shell, command: str, args: Any, options: Options, warnings: Sequence[str] = ()
) -> int:
    if command == "reload":
        ok, message = shell.call("Reload")
        return _answer(options, ok, message)
    if command == "quit":
        shell.call("Quit")
        _emit(options, "stopping", {"ok": True, "message": "stopping"})
        return int(ExitCode.OK)
    if command == "status":
        (text,) = shell.call("Status")
        if options.json:
            # the shell's own text, unless the unit has something to say: then the same object
            # with a "warnings" list (a key that is there only when there is a warning)
            if warnings:
                print(json.dumps({**json.loads(text), "warnings": list(warnings)}))
            else:
                print(text)
        else:
            print(text_status(json.loads(text)))
            _print_warnings(warnings)
        return int(ExitCode.OK)
    if command == "actions":
        (text,) = shell.call("ListActions")
        print(text if options.json else text_actions(json.loads(text)))
        return int(ExitCode.OK)
    if command == "dmenu":
        return _dmenu(shell, args, options)
    if command == "leave-shortcut-mode":
        (was,) = shell.call("ExitShortcutMode")
        message = "left shortcut mode" if was else "the shell was not in shortcut mode"
        return _answer(options, True, message)
    if command in ("show", "hide", "toggle"):
        ok, message = shell.call(command.capitalize(), "s", [args.name])
        return _answer(options, ok, message)
    if command == "call":
        values = [parse_argument(a) for a in args.args]
        (result,) = shell.call("Call", "sss", [args.module, args.action, json.dumps(values)])
        if options.json:
            print(json.dumps({"ok": True, "result": json.loads(result)}))
        else:
            print(result)
        return int(ExitCode.OK)
    if command == "log-level":
        shell.call("SetLogLevel", "s", [args.level])
        _emit(options, f"log level {args.level.upper()}", {"ok": True, "message": args.level})
        return int(ExitCode.OK)
    raise Failure(ExitCode.CONFIG, f"unknown command '{command}'")
