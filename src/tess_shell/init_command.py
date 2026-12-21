"""``tesserae-shell init``: write the Default Desktop (or, with ``--starter``, the teaching starter)
into an empty configuration folder."""

from __future__ import annotations

import json
from pathlib import Path

from tess_shell.config.paths import config_dir, ensure_config_dir
from tess_shell.exit_codes import ExitCode
from tess_shell.options import Options

STARTER = Path(__file__).parent / "starter"  # the teaching starter (init --starter)
DESKTOP = Path(__file__).parent / "desktop"  # the Default Desktop (init)
PINNED_MARK = 'Pinned: ""'  # where the Default Desktop's Tasks takes the pinned applications
# the desktop entries a pinned launcher may be, one group at a time: the first one found stays
PIN_GROUPS = (
    ("firefox", "org.mozilla.firefox", "chromium", "org.chromium.Chromium", "google-chrome",
     "brave-browser", "vivaldi-stable"),
    ("org.kde.dolphin", "org.gnome.Nautilus", "thunar", "pcmanfm", "nemo"),
    ("org.kde.konsole", "org.gnome.Terminal", "kitty", "Alacritty", "foot", "xterm"),
)  # fmt: skip


def starter_files(source: Path = STARTER) -> list[Path]:
    """The files of a configuration (the starter by default), as paths relative to its folder."""
    return sorted(p.relative_to(source) for p in source.rglob("*") if p.is_file())


def pinned_found(known: set[str]) -> list[str]:
    """The pinned launchers for the Default Desktop: from each group the first desktop entry id
    that this machine has (``known`` are the ids of the application index, with or without
    ``.desktop``); none found is an empty list. Nothing is written for an entry that is not
    there, and no path of a user file is ever written."""
    found: list[str] = []
    for group in PIN_GROUPS:
        found.extend(next(([n] for n in group if n in known or f"{n}.desktop" in known), []))
    return found


def installed_entries() -> set[str]:
    """The ids of the desktop entries of this machine (reads the ``applications`` folders)."""
    from tess_shell.services.desktop_entries import ApplicationIndex

    return {entry.id.removesuffix(".desktop") for entry in ApplicationIndex().applications()}


def _existing_files(folder: Path) -> list[Path]:
    return sorted(p for p in folder.rglob("*") if not p.is_dir())


def run(options: Options, starter: bool = False, known: set[str] | None = None) -> int:
    """Write the Default Desktop (the teaching starter with ``starter``) only into a folder that
    holds no file (empty subfolders do not count). Nothing is overwritten: a folder with any file
    in it is left as it is, with exit code 1. ``known`` is the set of desktop entry ids the
    pinned launchers are taken from (the machine's own by default)."""
    source = STARTER if starter else DESKTOP
    folder = config_dir(options.config_dir)
    if folder.exists() and not folder.is_dir():
        return _fail(options, folder, f"{folder} is not a folder")
    existing = _existing_files(folder) if folder.exists() else []
    if existing:
        return _fail(
            options,
            folder,
            f"{folder} already has files ({existing[0].relative_to(folder).as_posix()}"
            f"{', ...' if len(existing) > 1 else ''}); init writes only into an empty "
            "folder, so nothing was changed",
        )
    ensure_config_dir(folder)
    written: list[str] = []
    pins = ", ".join(pinned_found(installed_entries() if known is None else known))
    for relative in starter_files(source):
        target = folder / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        text = (source / relative).read_text(encoding="utf-8")
        if not starter and relative.name == "Main_Shell.tdl":
            text = text.replace(PINNED_MARK, f'Pinned: "{pins}"')
        with target.open("x", encoding="utf-8") as handle:
            handle.write(text)
        written.append(relative.as_posix())
    if options.json:
        print(json.dumps({"ok": True, "config_dir": str(folder), "written": written}))
    elif not options.quiet:
        for name in written:
            print(f"wrote {folder / name}")
        print("Start the shell with: tesserae-shell run (tesserae-shell check validates the files)")
    return ExitCode.OK


def _fail(options: Options, folder: Path, message: str) -> int:
    if options.json:
        print(json.dumps({"ok": False, "config_dir": str(folder), "error": message}))
    else:
        import sys

        print(f"tesserae-shell: {message}", file=sys.stderr)
    return ExitCode.CONFIG
