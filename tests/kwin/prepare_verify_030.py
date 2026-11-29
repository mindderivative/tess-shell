"""Writes the 0.3.0 real-KWin verification kit to a folder (not collected by pytest).

``python -m tests.kwin.prepare_verify_030 DEST [--shots]`` copies ``tests/kwin/verify030`` (the
configs, the scripts, ``CHECKLIST.md``) to DEST and, with ``--shots``, regenerates ``DEST/expected``
with ``tests/kwin/shots_verify030.py`` on a private sway. It starts nothing real. The kit installs
tesserae-shell 0.3.0 from PyPI on the owner's machine (``setup.fish``); the repository only holds
what the kit is made of. ``tests/kwin/dryrun_verify030.py`` runs it end to end on a private KWin."""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

SOURCE = Path(__file__).with_name("verify030")


def write_kit(dest: Path) -> Path:
    dest.mkdir(parents=True, exist_ok=True)
    shutil.copytree(
        SOURCE, dest, dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__", "*.pyc")
    )
    for script in (*dest.glob("*.fish"), dest / "bin" / "marker"):
        script.chmod(0o755)
    return dest


def main(argv: list[str]) -> int:
    if not argv:
        print(__doc__)
        return 2
    dest = write_kit(Path(argv[0]).resolve())
    if "--shots" in argv:
        from tests.kwin import shots_verify030

        shots_verify030.main([str(dest)])
    print(f"kit written to {dest}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
