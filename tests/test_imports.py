"""The import rules of Shell Package Layout, checked on the source with ``ast``."""

from __future__ import annotations

import ast
import sys
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parent.parent / "src" / "tess_shell"
STDLIB = sys.stdlib_module_names
ANY = None  # no restriction

# Allowed non-standard-library imports per module, by dotted path relative to ``tess_shell``.
# A dotted entry allows that package and everything under it.
RULES: dict[str, set[str] | None] = {
    "schema": {
        "tess_dl",
        "tess_shell.appearance",
        "tess_shell.config.confine",  # PathOutsideConfig: a path that leaves the folders
        "tess_shell.schema",
        "tess_shell.binder.model",
        "tess_shell.binder.convert",
    },
    # the export of the schema to JSON reads the loader's own tables, the settings reader's and the
    # shipped theme; only the command line calls it
    "schema.export": {
        "tess_dl",
        "tess_shell.__version__",
        "tess_shell.binder.defaults",
        "tess_shell.binder.marquee",
        "tess_shell.binder.model",
        "tess_shell.binder.motion",
        "tess_shell.binder.reorder",
        "tess_shell.config.paths",
        "tess_shell.config.settings",
        "tess_shell.schema",
    },
    "files": {"tess_dl", "tess_shell.schema", "tess_shell.config", "tess_shell.files"},
    # ``migrate`` rewrites a user's files as text (``slots`` needs the standard library only);
    # ``run`` is the command, which reads the settings, locks and options
    "migrate": {
        "tess_dl",
        "tess_shell.config",
        "tess_shell.exit_codes",
        "tess_shell.migrate",
        "tess_shell.options",
        "tess_shell.schema",
        "tess_shell.app",  # ``run`` asks ``check`` for its verdict on the result
    },
    "config": {
        "tess_dl",
        "tess_shell.schema",
        "tess_shell.config",
        "tess_shell.exit_codes",
    },
    "model": {
        "tess_el",
        "loguru",
        "tess_shell.appearance",
        "tess_shell.binder.model",
        "tess_shell.binder.focus",
        "tess_shell.binder.shadow",
        "tess_shell.plain",
        "tess_shell.schema",
        "tess_shell.model",
    },
    "module": set(),
    "modules": {
        "loguru",
        "tess_shell.logging",  # ModuleHost.report tells the control interface of a finding
        "tess_shell.binder.model",
        "tess_shell.module",
        "tess_shell.model",
        "tess_shell.modules",
        "tess_shell.plain",
        "tess_shell.schema",
        "tess_shell.services.api",
    },
    # the resource meters' base and readers: pure, they need only the public ``Module``
    "modules.meter": {"tess_shell.Module", "tess_shell.modules.context"},
    "monitor_sources": {"tess_shell.binder.model", "tess_shell.schema.findings"},
    # ``check`` says where a file writes a reorder key the engine cannot use
    "reorder_notes": {
        "tess_shell.binder.model",
        "tess_shell.binder.reorder",
        "tess_shell.binder.tables",
        "tess_shell.schema.findings",
    },
    "modules.sampling": set(),
    # which use a popup module's action works for (standard library only)
    "modules.calls": set(),
    "modules.calendar_grid": set(),
    # the Stopwatch and the Timer: the clock and the counting (standard library only)
    "modules.countdown": set(),
    # the Power Menu: logind and KDE calls, the menu state (standard library only)
    "modules.power": {"tess_shell.modules.calls"},
    # the Screenshot: the portal's answer, the file and the folder (standard library only)
    "modules.screenshot": set(),
    # the Weather and its request: standard library and the request helper (a network module)
    "modules.netfetch": set(),
    "modules.weather": {"tess_shell.modules.netfetch", "tess_shell.modules.calls"},
    # the Bluetooth: BlueZ's objects and the calls (standard library only)
    "modules.bluetooth": {"tess_shell.modules.calls"},
    # the launcher's web search: engines and addresses (standard library only)
    "modules.web_search": set(),
    "modules.emoji": set(),
    # the launcher's calculator: a parser of its own (standard library only)
    "modules.calculator": set(),
    # the launcher's optional parts: Files, Categories and the grid (standard library only)
    "modules.launcher_files": set(),
    "modules.launcher_categories": set(),
    "modules.launcher_grid": set(),
    # the Audio Mixer: the rows and the setters over ctx.audio (standard library only)
    "modules.audio_mixer": {"tess_shell.modules.calls"},
    # the Brightness: the level, the floor and the set (standard library only)
    # the fallback is imported only when it is the source (and reads the bus's failure types)
    "modules.brightness": {"tess_shell.modules.calls", "tess_shell.modules.brightness_logind"},
    "modules.brightness_logind": {"tess_shell.modules.brightness", "tess_shell.services.api"},
    # the Keyboard Layout: the list and the label (standard library only)
    "modules.keyboard_layout": {"tess_shell.modules.calls"},
    "modules.peripherals": {"tess_shell.modules.calls"},
    # the Processes: /proc, the shares and the pidfd signal (the meters' size text, nothing else)
    "modules.processes": {"tess_shell.modules.sampling", "tess_shell.modules.calls"},
    # the Wi-Fi List: the networks, rows and the join (standard library only)
    "modules.wifi": {"tess_shell.modules.calls"},
    # the Keep Awake: the cookies and the timer (standard library only)
    "modules.keep_awake": set(),
    # the Clipboard History: the entries, the file and the classification (standard library only)
    "modules.clipboard_history": {"tess_shell.modules.calls"},
    # the Quick Settings: the services it fronts (the Bluetooth model, standard library only)
    "modules.quick_settings": {"tess_shell.modules.bluetooth", "tess_shell.modules.calls"},
    # the Notification Mirror: the list and its rules; the monitor is started when the module runs
    "modules.notification_mirror": {
        "tess_shell.services.notification_monitor",
        "tess_shell.modules.calls",
    },
    "services.notification_monitor": {"dbus_fast", "loguru"},
    # the Monitor's reader and base: standard library only (urllib, json)
    "modules.jsonsource": {"tess_shell.modules.netfetch"},
    "modules.monitor": {"tess_shell.modules"},
    # the shipped modules are module code: only the public names a module author may use (and the
    # meters' base and readers, which are built on those names alone)
    "shipped": {
        "tess_shell.Module",
        "tess_shell.action",
        "tess_shell.modules.meter",
        "tess_shell.modules.sampling",
        "tess_shell.modules.monitor",
        "tess_shell.modules.calendar_grid",
        "tess_shell.modules.countdown",
        "tess_shell.modules.power",
        "tess_shell.modules.screenshot",
        "tess_shell.modules.weather",
        "tess_shell.modules.bluetooth",
        "tess_shell.modules.web_search",
        "tess_shell.modules.emoji",
        "tess_shell.modules.calculator",
        "tess_shell.modules.launcher_files",
        "tess_shell.modules.launcher_categories",
        "tess_shell.modules.launcher_grid",
        "tess_shell.modules.recents",
        "tess_shell.modules.audio_mixer",
        "tess_shell.modules.brightness",
        "tess_shell.modules.keyboard_layout",
        "tess_shell.modules.osd",
        "tess_shell.modules.mpris",
        "tess_shell.modules.lock_keys",
        "tess_shell.modules.peripherals",
        "tess_shell.modules.processes",
        "tess_shell.modules.wifi",
        "tess_shell.modules.keep_awake",
        "tess_shell.modules.clipboard_history",
        "tess_shell.modules.quick_settings",
        "tess_shell.modules.notification_mirror",
    },
    "watch": {"inotify_simple", "loguru"},
    # note_module_error makes a Finding (the record: standard library only)
    "logging": {"loguru", "tess_shell.schema.findings"},
    "exit_codes": set(),
    "options": set(),
    "signals": set(),
    "binder": {"tess_re", "loguru", "tess_utils", "tess_shell.binder"},
    "appearance": set(),
    "services": {
        "dbus_fast",
        "inotify_simple",
        "loguru",
        "tess_utils",  # services.icons decodes a png the way the Image path does
        "tess_shell.services",
        "tess_shell.appearance",
        "tess_shell.schema.keys",  # services.shortcuts reads key strings (pure, no I/O)
    },
    # the desktop-entry index follows the folders with the same file watcher the shell's files use
    "services.desktop_entries": {"loguru", "tess_shell.watch"},
    "surfaces": set(),
    "surfaces.bar": {"tess_shell.binder.model"},
    "surfaces.panel": {"tess_shell.binder.model", "tess_shell.surfaces.bar"},
    # the order of the shell's surfaces for keyboard focus: pure, over the shell definition
    "surfaces.focus": {"tess_shell.binder.focus", "tess_shell.schema.model"},
    # shortcut mode: the rules are pure (keys and the surface order); the driver applies a change
    # to the windows it is given
    "surfaces.mode": {"tess_shell.schema.keys", "tess_shell.surfaces.focus"},
    # Ctrl+C on a selectable Text: walks tre nodes and writes the clipboard
    "surfaces.selection_copy": {"loguru"},
    "surfaces.autohide": {"loguru", "tess_shell.schema.model", "tess_shell.surfaces"},
    "surfaces.mode_driver": {
        "loguru",
        "tess_shell.binder",  # the View whose first Tab stop gets the ring (a type only)
        "tess_shell.schema.findings",  # nearest names for ``ctx.focus``
        "tess_shell.schema.keys",
        "tess_shell.schema.model",
        "tess_shell.surfaces",
    },
    "surfaces.manager": {
        "tess_re",
        "loguru",
        "tess_shell.binder",
        "tess_shell.model",
        "tess_shell.schema.default_popups",
        "tess_shell.schema.findings",  # nearest names for the control commands
        "tess_shell.schema.model",
        "tess_shell.surfaces",
    },
    "surfaces.hotplug": {
        "loguru",
        "tess_shell.schema.model",
        "tess_shell.surfaces",
    },
    "surfaces.outline": set(),
    # the joins of a melded Panel (Frame > Comparing the Join Options): nodes come from the painter
    # they are given; only the shader join builds an engine object of its own
    "surfaces.join": {"tess_shell.surfaces"},
    "surfaces.join_concave": {"tess_shell.surfaces"},
    "surfaces.join_param": {"tess_shell.surfaces"},
    "surfaces.join_shader": {"tess_re", "tess_shell.surfaces"},
    "surfaces.join_structure": {"tess_shell.surfaces"},
    "surfaces.ring": {"tess_shell.surfaces.outline"},
    # the Frame's ring as one shader that blends in linear light (Debug { Frame_Blend: LINEAR })
    "surfaces.frame_shader": {"tess_re", "tess_shell.surfaces"},
    "surfaces.frame": {
        "tess_re",
        "loguru",
        "tess_shell.binder",
        "tess_shell.model",
        "tess_shell.schema.model",
        "tess_shell.surfaces",
    },
    "surfaces.popup_measure": {"tess_shell.binder", "tess_shell.surfaces"},
    "surfaces.popup": {
        "tess_re",
        "loguru",
        "tess_shell.plain",
        "tess_shell.binder",
        "tess_shell.model",
        "tess_shell.schema.default_popups",  # the Popups the shell provides
        "tess_shell.schema.model",
        "tess_shell.surfaces",
    },
    # the control commands' client: the standard library and jeepney, nothing that costs time to
    # import (tests/test_client.py lists what a run imports)
    "client": {
        "jeepney",
        "tess_shell.__version__",
        "tess_shell.exit_codes",
        "tess_shell.options",
        "tess_shell.recovery_state",  # the crash lines of ``status`` with no shell running
        "tess_shell.session",  # the stale-unit warning of ``status``
    },
    # the two files of the desktop session and the systemd notice: standard library only (the
    # client imports ``session``; ``app`` imports ``notify``)
    "session": {"tess_shell.exit_codes"},
    "notify": set(),
    # the crash record: the writer takes the names it shares with the reader (which the client
    # imports, so the reader is standard library only); nothing else, no log: the app reports
    "recovery": {"tess_shell.recovery_state"},
    "recovery_state": set(),
    # the watchdog thread: reads the module host's running-callback record (a plain dataclass in
    # modules.running), sends through ``notify`` and logs; it never touches the engine or a node
    "watchdog": {"loguru", "tess_shell.modules.running", "tess_shell.notify"},
    # user modules in child processes (posture C): the shell's side holds the host, the model and
    # the findings; the two files both sides read are standard library only
    "modproc": {
        "loguru",
        "tess_shell.logging",
        "tess_shell.model",
        "tess_shell.module",
        "tess_shell.modproc",
        "tess_shell.modules",
        "tess_shell.schema",
        "tess_shell.services.api",
        "tess_shell.watchdog",
    },
    "modproc.broker": {
        "dbus_fast",  # a ``v`` argument of a D-Bus call is rebuilt from its signature
        "loguru",
        "tess_shell.modproc",
        "tess_shell.modules.context",  # the caps of ``ctx.emit``, checked again here
        "tess_shell.plain",
    },
    "plain": set(),  # plain data: standard library only (a module process imports it)
    "modproc.static": set(),
    "modproc.wire": set(),
    # the module process imports nothing of the shell's services, binder, surfaces or the engine:
    # what the context and the contract need, and the pipe (tests/test_modproc_child.py lists what
    # a process really imports)
    "modproc.child": {
        "loguru",
        "tess_shell.logging",
        "tess_shell.model.store",
        "tess_shell.modproc.childctx",
        "tess_shell.modproc.wire",
        "tess_shell.module",
        "tess_shell.modules.actions",
        "tess_shell.modules.context",
        "tess_shell.modules.running",
        "tess_shell.modules.supervise",
        "tess_shell.modules.ticks",
        "tess_shell.schema.findings",
    },
    "modproc.childctx": {"loguru", "tess_shell.modproc.wire", "tess_shell.services.api"},
    # the ``kwin`` commands: like the client, standard library and jeepney, and the pure KWin files
    "kwin_commands": {
        "jeepney",
        "tess_shell.client",
        "tess_shell.exit_codes",
        "tess_shell.options",
        "tess_shell.services.kwin_package",
    },
    # ``doctor`` reads the environment, files, the path and the bus daemon's NameHasOwner
    "doctor": {
        "jeepney",
        "tess_shell.exit_codes",
        "tess_shell.kwin_commands",
        "tess_shell.options",
        "tess_shell.services.kwin_package",
        "tess_shell.session",
    },
    # ``init`` writes the starter files into an empty configuration folder
    "init_command": {
        "tess_shell.services.desktop_entries",
        "tess_shell.config.paths",
        "tess_shell.exit_codes",
        "tess_shell.options",
    },
    # ``profile``: files of the config copied, checked with the loader's own scan, then a reload
    "profiles": {
        "tess_dl",
        "tess_shell.client",
        "tess_shell.config.paths",
        "tess_shell.config.settings",
        "tess_shell.exit_codes",
        "tess_shell.options",
        "tess_shell.scanner",
    },
    # ``check``: what a module's Manifest needs and what modules.lock says (warnings only)
    "manifest": {
        "tess_shell.doctor",
        "tess_shell.monitor_sources",
        "tess_shell.schema.findings",
    },
    "commands": ANY,  # the shell's side of the control interface: it holds the model
    "scanner": ANY,
    "preview": ANY,  # the preview model: the whole pipeline, as plain data, for a drawing tool
    "preview_measure": ANY,  # lays the preview out with the binder in a headless window
    "shortcuts": ANY,  # the actions the shell declares: settings and shell files put together
    "reloader": ANY,
    "app": ANY,
    "cli": ANY,
    "__main__": ANY,
    "__init__": ANY,
}


def external_imports(path: Path) -> set[str]:
    """Imported module names, ignoring ``if TYPE_CHECKING:`` blocks."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    skipped: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.If) and "TYPE_CHECKING" in ast.unparse(node.test):
            skipped.update(id(n) for child in node.body for n in ast.walk(child))
    names: set[str] = set()
    for node in ast.walk(tree):
        if id(node) in skipped:
            continue
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0, f"{path}: relative imports are not used here"
            assert node.module is not None
            # `from a.b import c` may import the module a.b.c: judge it as a.b.c
            names.update(f"{node.module}.{alias.name}" for alias in node.names)
    return names


def rule_for(path: Path) -> tuple[str, set[str] | None]:
    relative = path.relative_to(SRC)
    dotted = ".".join(relative.with_suffix("").parts)
    key = dotted if dotted in RULES else relative.parts[0].removesuffix(".py")
    assert key in RULES, f"{relative}: no import rule; add one to tests/test_imports.py"
    return key, RULES[key]


def allowed(name: str, rule: set[str]) -> bool:
    top = name.split(".")[0]
    if top in STDLIB:
        return True
    return any(name == a or name.startswith(a + ".") for a in rule)


SOURCES = sorted(p for p in SRC.rglob("*.py"))


@pytest.mark.parametrize("path", SOURCES, ids=lambda p: str(p.relative_to(SRC)))
def test_module_imports_follow_the_layout(path: Path) -> None:
    key, rule = rule_for(path)
    if rule is None:
        return
    bad = sorted(n for n in external_imports(path) if not allowed(n, rule))
    assert not bad, f"{path.relative_to(SRC)} ({key}) may not import {bad}"


def test_only_app_and_cli_import_the_engine() -> None:
    importers = {
        p.relative_to(SRC).parts[0].removesuffix(".py")
        for p in SOURCES
        if any(n.split(".")[0] == "tess_re" for n in external_imports(p))
    }
    # ``preview_measure`` lays the preview out in a headless window (no compositor)
    assert importers <= {"app", "binder", "preview_measure", "surfaces"}, importers


def test_shell_modules_never_import_the_engine() -> None:
    for path in (SRC / "modules").rglob("*.py") if (SRC / "modules").is_dir() else []:
        assert not any(n.split(".")[0] == "tess_re" for n in external_imports(path)), path


def test_only_tess_utils_imports_pillow() -> None:
    for path in SOURCES:
        assert not any(n.split(".")[0] == "PIL" for n in external_imports(path)), path
