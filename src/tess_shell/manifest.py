"""What ``tesserae-shell check`` does with a module's ``Manifest`` and with ``modules.lock``
(Module Manifest).

Everything here is a warning, never an error: a manifest is a label the module's author wrote, not
a limit the shell enforces, and a missing need only means the module hides itself or fails soft.
A service is asked with the bus daemon's ``NameHasOwner`` (it is never called and never started), a
command is looked up on the path, and the lock file is only read: nothing is fetched, no git runs.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

from tess_shell.doctor import Owns, bus_owns
from tess_shell.monitor_sources import walk_uses
from tess_shell.schema.findings import Finding

LOCK_FILE = "modules.lock"
MAX_LOCK_BYTES = 1024 * 1024
_BUS_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_-]*(\.[A-Za-z0-9_-]+)+")
Which = Callable[[str], str | None]


def _warn(file: str, line: int, column: int, rule: str, message: str, hint: str = "") -> Finding:
    return Finding(file, line, column, "warning", rule, message, hint)


def used_modules(shells: Mapping[Any, Any], modules: Mapping[str, Any]) -> set[str]:
    """The modules a shell file calls, and those they call in their own layouts: a module nobody
    uses is not warned about (its need does not matter to this configuration)."""
    used: set[str] = set()
    todo = [use.module for shell in shells.values() for use in walk_uses(shell)]
    while todo:
        name = todo.pop()
        if name in used or name not in modules:
            continue
        used.add(name)
        todo.extend(use.module for use in walk_uses(modules[name].definition.children))
    return used


def manifest_findings(
    modules: Mapping[str, Any],
    shells: Mapping[Any, Any],
    config: Path,
    owns: Owns = bus_owns,
    which: Which = shutil.which,
) -> list[Finding]:
    """The warnings for what the manifests of the modules in use need, and for ``modules.lock``.
    ``modules`` is the scan's ``name -> ModuleFile``, ``shells`` its shell files."""
    found: list[Finding] = []
    probes: dict[tuple[str, str], bool | None] = {}

    def owned(bus: str, name: str) -> bool | None:
        if (bus, name) not in probes:
            probes[bus, name] = owns(bus, name)
        return probes[bus, name]

    for name in sorted(used_modules(shells, modules)):
        definition = modules[name].definition
        manifest = definition.manifest
        if manifest is None:
            continue
        where = definition.origin
        at = (where.file, where.line, where.column)
        for command in manifest.commands:
            if which(command) is None:
                found.append(
                    _warn(*at, "manifest-command", f"{name} needs the command {command}: not found")
                )
        for service in manifest.services:
            bus, _, text = service.rpartition(":")
            if bus not in ("", "session", "system"):
                continue  # a socket path with a colon, or a form this check does not know
            if text.startswith("/"):
                if not os.path.exists(text):
                    found.append(_warn(*at, "manifest-service", f"{name} needs {text}: not there"))
            elif _BUS_NAME.fullmatch(text) and owned(bus or "session", text) is False:
                found.append(
                    _warn(
                        *at,
                        "manifest-service",
                        f"{name} needs the service {text} on the {bus or 'session'} bus: "
                        "nobody owns it",
                    )
                )
        if manifest.compositor == "KWIN" and owned("session", "org.kde.KWin") is False:
            found.append(_warn(*at, "manifest-compositor", f"{name} works on KWin only"))
    return [*found, *lock_findings(modules, config)]


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(65536), b""):
            digest.update(block)
    return digest.hexdigest()


def _read_lock(path: Path) -> list[dict[str, Any]] | str:
    """The ``modules`` entries of a lock file, or the one problem with it."""
    try:
        with path.open("rb") as handle:
            raw = handle.read(MAX_LOCK_BYTES + 1)
    except OSError as exc:
        return f"cannot be read ({exc.strerror})"
    if len(raw) > MAX_LOCK_BYTES:
        return "is larger than 1 MB"
    try:
        data = json.loads(raw)
    except ValueError:
        return "is not valid JSON"
    listed = data.get("modules") if isinstance(data, dict) else None
    ok = (
        isinstance(listed, list)
        and data.get("version") == 1
        and all(
            isinstance(e, dict)
            and isinstance(e.get("name"), str)
            and isinstance(e.get("files"), dict)
            and all(isinstance(k, str) and isinstance(v, str) for k, v in e["files"].items())
            for e in listed
        )
    )
    return listed if ok and isinstance(listed, list) else "is not a version 1 lock file"


def lock_findings(modules: Mapping[str, Any], config: Path) -> list[Finding]:
    """Compare each file ``modules.lock`` lists with the file on disk. No lock file: nothing."""
    path = config / LOCK_FILE
    if not path.is_file():
        return []
    listed = _read_lock(path)
    if isinstance(listed, str):
        return [_warn(LOCK_FILE, 1, 1, "lock-malformed", f"modules.lock {listed}; it is skipped")]
    found: list[Finding] = []
    for entry in listed:
        name = entry["name"]
        module = modules.get(name)
        folder = module.path.parent if module is not None else config / "Modules" / name
        known = set()
        for rel, expected in sorted(entry["files"].items()):
            parts = Path(rel).parts
            if Path(rel).is_absolute() or ".." in parts or not parts:
                found.append(
                    _warn(LOCK_FILE, 1, 1, "lock-malformed", f"{name}: '{rel}' is not safe")
                )
                continue
            known.add(Path(*parts).as_posix())
            target = folder / rel
            if target.is_symlink() or not target.is_file():
                found.append(_warn(LOCK_FILE, 1, 1, "lock-missing", f"{rel} of {name} is missing"))
            elif _sha256(target) != expected:
                found.append(
                    _warn(
                        LOCK_FILE, 1, 1, "lock-differs", f"{rel} differs from modules.lock ({name})"
                    )
                )
        if folder.name == name and folder.is_dir():  # the module has a folder of its own
            for file in sorted(p for p in folder.rglob("*") if p.is_file()):
                rel = file.relative_to(folder).as_posix()
                if rel not in known and "__pycache__" not in file.parts:
                    found.append(
                        _warn(
                            LOCK_FILE,
                            1,
                            1,
                            "lock-unlisted",
                            f"{rel} of {name} is not in modules.lock",
                        )
                    )
    return found
