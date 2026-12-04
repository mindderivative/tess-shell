"""``tesserae-shell init``: write the starter configuration into an empty configuration folder."""

from __future__ import annotations

import json
from pathlib import Path

from tess_shell.config.paths import config_dir, ensure_config_dir
from tess_shell.exit_codes import ExitCode
from tess_shell.options import Options

STARTER = Path(__file__).parent / "starter"


def starter_files() -> list[Path]:
    """The files of the starter, as paths relative to its folder."""
    return sorted(p.relative_to(STARTER) for p in STARTER.rglob("*") if p.is_file())


def _existing_files(folder: Path) -> list[Path]:
    return sorted(p for p in folder.rglob("*") if not p.is_dir())


def run(options: Options) -> int:
    """Write the starter only into a folder that holds no file (empty subfolders do not count).
    Nothing is overwritten: a folder with any file in it is left as it is, with exit code 1."""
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
    for relative in starter_files():
        target = folder / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("x", encoding="utf-8") as handle:
            handle.write((STARTER / relative).read_text(encoding="utf-8"))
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
