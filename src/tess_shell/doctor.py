"""``tesserae-shell doctor`` (IPC and CLI > Doctor): what the shell needs from the system, and what
each missing piece switches off.

Read-only and needs no running shell and no configuration. A service is asked with the bus
daemon's ``NameHasOwner``, which never starts one, and no method of a service is ever called; the
rest are environment variables, files and executables on the path. Nothing personal is printed (no
network or device names, no window titles, no paths of the user's files but the config ones).

A check is ``ok``, ``missing``, ``not applicable`` (it does not apply here: the bus is not there, or
the compositor is not KWin) or ``unknown`` (there is no way to tell). The exit code is 0 unless a
*required* check is ``missing`` (a Wayland session, the engine version): then 1.
"""

from __future__ import annotations

import json
import os
import re
import shutil
from collections.abc import Callable, Mapping
from dataclasses import asdict, dataclass
from importlib import metadata
from pathlib import Path

from tess_shell.exit_codes import ExitCode
from tess_shell.options import Options

OK, MISSING, NOT_APPLICABLE, UNKNOWN = "ok", "missing", "not applicable", "unknown"


@dataclass(frozen=True, slots=True)
class Check:
    id: str
    status: str
    detail: str
    disables: str  # what is off while it is missing ("" when it is nothing)
    required: bool = False


# (check id, bus, name, what a missing owner switches off)
SERVICES = (
    ("networkmanager", "system", "org.freedesktop.NetworkManager", "Network, Wifi_List"),
    ("bluez", "system", "org.bluez", "Bluetooth and Bluetooth_List"),
    ("upower", "system", "org.freedesktop.UPower", "Battery and its tooltip"),
    ("logind", "system", "org.freedesktop.login1", "Power_Menu and Keep_Awake"),
    ("powerdevil", "session", "org.kde.Solid.PowerManagement", "Brightness, the night-light pause"),
    ("notifications", "session", "org.freedesktop.Notifications", "Notification_Mirror, notices"),
    ("portal", "session", "org.freedesktop.portal.Desktop", "Screenshot"),
)  # fmt: skip
# (check id, program, what a missing program switches off)
TOOLS = (
    ("systemd-run", "systemd-run", "applications start without their own scope"),
    ("xdg-open", "xdg-open", "the Web provider of the Launcher"),
    ("xdg-terminal-exec", "xdg-terminal-exec", "applications with Terminal=true"),
    ("spectacle", "spectacle", "screen recording (when it is built)"),
)  # fmt: skip
PIN_RE = re.compile(r"^(?P<name>[A-Za-z0-9_.-]+)\s*(?P<spec>.*)$")


def version_tuple(text: str) -> tuple[int, ...]:
    """``0.6.14`` or ``0.6.14.dev3`` as ``(0, 6, 14)`` (a dev or other suffix is cut)."""
    parts: list[int] = []
    for piece in text.split("."):
        match = re.match(r"\d+", piece)
        if match is None:
            break
        parts.append(int(match.group()))
        if match.end() != len(piece):
            break
    return tuple(parts)


def satisfies(installed: str, spec: str) -> bool:
    """Does ``installed`` meet a comma separated ``>=a,<b`` specifier? Anything else it does not
    understand counts as met (this is a hint for the person, not the installer)."""
    have = version_tuple(installed)
    for clause in (c.strip() for c in spec.split(",") if c.strip()):
        match = re.match(r"(>=|<=|==|<|>)\s*(\S+)$", clause)
        if match is None:
            continue
        op, want = match.group(1), version_tuple(match.group(2))
        width = max(len(have), len(want))
        a, b = have + (0,) * (width - len(have)), want + (0,) * (width - len(want))
        ok = {">=": a >= b, "<=": a <= b, "==": a == b, "<": a < b, ">": a > b}[op]
        if not ok:
            return False
    return True


def pins() -> list[tuple[str, str]]:
    """The engine, TDL and TEL requirements of the shell: ``(distribution, specifier)``."""
    out: list[tuple[str, str]] = []
    try:
        requires = metadata.requires("tesserae-shell") or []
    except metadata.PackageNotFoundError:
        return out
    for line in requires:
        match = PIN_RE.match(line.split(";")[0].strip())
        if match and match.group("name") in ("tesserae-engine", "tesserae-el", "tesserae-dl"):
            out.append((match.group("name"), match.group("spec").strip("() ")))
    return out


Owns = Callable[[str, str], bool | None]  # (bus, name) -> owned; None: that bus is not there


def bus_owns(bus: str, name: str) -> bool | None:
    """``NameHasOwner`` on the ``session`` or ``system`` bus; ``None`` when the bus cannot be
    reached. The one call doctor makes to the bus daemon."""
    try:
        from jeepney import DBusAddress, new_method_call
        from jeepney.io.blocking import open_dbus_connection

        connection = open_dbus_connection(bus=bus.upper(), enable_fds=False)
    except Exception:
        return None
    try:
        daemon = DBusAddress(
            "/org/freedesktop/DBus",
            bus_name="org.freedesktop.DBus",
            interface="org.freedesktop.DBus",
        )
        reply = connection.send_and_get_reply(
            new_method_call(daemon, "NameHasOwner", "s", (name,)), timeout=2.0
        )
        return bool(reply.body[0])
    except Exception:
        return None
    finally:
        connection.close()


def collect(
    env: Mapping[str, str] | None = None,
    owns: Owns = bus_owns,
    which: Callable[[str], str | None] = shutil.which,
    installed_version: Callable[[str], str | None] | None = None,
    kwin_script: Callable[[], tuple[bool, bool]] | None = None,
    session_files: Callable[[], tuple[bool, bool]] | None = None,
) -> list[Check]:
    """Every check, in the order they are printed. The arguments are the probes (a test passes
    fakes): the environment, ``NameHasOwner``, the executable lookup, a distribution's version,
    the KWin script's ``(installed, enabled)`` and the session files' ``(unit, desktop file)``."""
    env = os.environ if env is None else env
    installed_version = installed_version or _installed_version
    checks: list[Check] = []

    def add(id_: str, status: str, detail: str, disables: str = "", required: bool = False) -> None:
        checks.append(Check(id_, status, detail, disables, required))

    # session
    wayland = env.get("XDG_SESSION_TYPE") == "wayland" or bool(env.get("WAYLAND_DISPLAY"))
    add(
        "wayland",
        OK if wayland else MISSING,
        "a Wayland session"
        if wayland
        else "no Wayland session (XDG_SESSION_TYPE, WAYLAND_DISPLAY)",
        "" if wayland else "everything: the shell draws with layer-shell surfaces",
        required=True,
    )
    desktop = env.get("XDG_CURRENT_DESKTOP", "")
    kde = "KDE" in desktop.upper().split(":")
    kwin_owned = owns("session", "org.kde.KWin")
    on_kwin = kwin_owned if kwin_owned is not None else kde
    add(
        "kwin",
        OK if on_kwin else NOT_APPLICABLE,
        "KWin is the compositor" if on_kwin else "the compositor is not KWin",
        "" if on_kwin else "Tasks and Workspaces are off (they read KWin)",
    )
    add(
        "layer-shell",
        UNKNOWN,
        "cannot be asked without opening a window; the shell says so itself when it starts",
        "",
        required=True,
    )
    # the KWin script
    if on_kwin:
        installed, enabled = kwin_script() if kwin_script else _kwin_script()
        add(
            "kwin-script",
            OK if installed and enabled else MISSING,
            "the script is installed and enabled"
            if installed and enabled
            else "the script is " + ("not enabled" if installed else "not installed"),
            "" if installed and enabled else "fullscreen hiding and the window list of Tasks",
        )
    else:
        add("kwin-script", NOT_APPLICABLE, "only on KWin", "")
    # services
    for id_, bus, name, disables in SERVICES:
        got = owns(bus, name)
        if got is None:
            add(id_, NOT_APPLICABLE, f"the {bus} bus cannot be reached", "")
        else:
            add(
                id_,
                OK if got else MISSING,
                f"{name} has an owner" if got else f"{name}: no owner",
                "" if got else disables,
            )
    sound = _sound_socket(env)
    add(
        "sound-server",
        OK if sound else MISSING,
        "the sound server's native socket is there" if sound else "no PulseAudio/PipeWire socket",
        "" if sound else "Audio, Audio_Mixer and the volume OSD",
    )
    # tools
    for id_, program, disables in TOOLS:
        found = which(program) is not None
        add(
            id_,
            OK if found else MISSING,
            f"{program} is on the path" if found else f"{program} is not on the path",
            "" if found else disables,
        )
    # setup
    unit, desktop_file = session_files() if session_files else _session_files()
    add(
        "session-files",
        OK if unit and desktop_file else MISSING,
        "the user unit and the desktop file are written"
        if unit and desktop_file
        else "the user unit or the desktop file is missing",
        "" if unit and desktop_file else "starting at login (run `tesserae-shell install-session`)",
    )
    for distribution, spec in pins():
        have = installed_version(distribution)
        required = distribution == "tesserae-engine"
        if have is None:
            add(
                f"pin:{distribution}",
                MISSING,
                f"{distribution} is not installed",
                "the shell",
                required,
            )
        elif satisfies(have, spec):
            add(
                f"pin:{distribution}",
                OK,
                f"{distribution} {have} meets {spec or 'any version'}",
                "",
                required,
            )
        else:
            add(
                f"pin:{distribution}",
                MISSING,
                f"{distribution} {have} does not meet {spec}",
                "what the newer version brings",
                required,
            )
    return checks


def _installed_version(distribution: str) -> str | None:
    try:
        return metadata.version(distribution)
    except metadata.PackageNotFoundError:
        return None


def _sound_socket(env: Mapping[str, str]) -> bool:
    server = env.get("PULSE_SERVER", "")
    if server.startswith("unix:"):
        return os.path.exists(server[5:])
    runtime = env.get("XDG_RUNTIME_DIR", "")
    return bool(runtime) and os.path.exists(os.path.join(runtime, "pulse", "native"))


def _kwin_script() -> tuple[bool, bool]:
    from tess_shell.kwin_commands import ENABLED_KEY, Paths
    from tess_shell.services.kwin_package import ini_get, installed_main

    paths = Paths()
    try:
        text = paths.kwinrc.read_text(encoding="utf-8")
    except OSError:
        text = ""
    return installed_main(paths.scripts).is_file(), ini_get(text, "Plugins", ENABLED_KEY) == "true"


def _session_files() -> tuple[bool, bool]:
    from tess_shell.session import Targets

    targets = Targets.from_environ()
    return Path(targets.unit_file).is_file(), Path(targets.desktop_file).is_file()


def text_report(checks: list[Check]) -> str:
    lines = []
    for c in checks:
        tail = f" -> off: {c.disables}" if c.disables else ""
        star = " (required)" if c.required and c.status == MISSING else ""
        lines.append(f"{c.status:<14} {c.id}: {c.detail}{tail}{star}")
    missing = [c for c in checks if c.required and c.status == MISSING]
    lines.append("a required item is missing" if missing else "nothing required is missing")
    return "\n".join(lines)


def run(options: Options) -> int:
    """Print the checks (``--json``: a list of ``{id, status, detail, disables}``); 1 when a
    required one is missing."""
    checks = collect()
    if options.json:
        print(
            json.dumps(
                [
                    {k: v for k, v in asdict(c).items() if k != "required"}
                    | {"required": c.required}
                    for c in checks
                ]
            )
        )
    else:
        print(text_report(checks))
    failed = any(c.required and c.status == MISSING for c in checks)
    return int(ExitCode.CONFIG if failed else ExitCode.OK)
