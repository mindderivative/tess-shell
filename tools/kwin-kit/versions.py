"""Part of the self-verifying kit pattern (tools/kwin-kit/README.md). Prints what is installed in the kit's venv and checks it is the build the kit says it is.

Exits 1 with a clear message when the wheels in ./wheel are not the ones BUILT_FROM.txt names, when
the venv was not installed from them, or when the installed code lacks something the build must
have (a symbol of each fix the retests are about). Run with the venv's python."""

from __future__ import annotations

import hashlib
import importlib
import sys
from pathlib import Path

# what a current build has: (module, name) in the shell and in the configuration app. These are the
# symbols the starter kit's retests were about: a new kit lists the symbols of its own fixes.
SHELL_NEEDS = [
    ("tess_shell.init_command", "run"),
    ("tess_shell.preview", "SAMPLE_ICONS"),
    ("tess_shell.preview", "_resolved"),
]
CONFIG_NEEDS = [
    ("tess_shell_config.preview_view", "svg_icon"),
    ("tess_shell_config.preview_view", "module_face"),
]


def main(kit: Path) -> int:
    built = (kit / "wheel" / "BUILT_FROM.txt").read_text().splitlines()
    facts = dict(line.split(" ", 1) for line in built if not line.startswith("sha256"))
    print(f"kit build: shell {facts.get('shell')}, config app {facts.get('config-app')}")
    problems: list[str] = []
    for line in built:
        if not line.startswith("sha256"):
            continue
        _, digest, name = line.split(" ", 2)
        wheel = kit / "wheel" / name
        if not wheel.exists() or hashlib.sha256(wheel.read_bytes()).hexdigest() != digest:
            problems.append(f"wheel/{name} is not the file the build recorded")
    installed = kit / "venv" / "BUILT_FROM.txt"
    if not installed.exists() or installed.read_text() != (kit / "wheel" / "BUILT_FROM.txt").read_text():
        problems.append("the venv was not installed from these wheels")
    for module, name in [*SHELL_NEEDS, *CONFIG_NEEDS]:
        try:
            ok = hasattr(importlib.import_module(module), name)
        except Exception as exc:
            ok = False
            print(f"  {module}: {exc}")
        print(f"  {module}.{name}: {'present' if ok else 'MISSING'}")
        if not ok:
            problems.append(f"the installed code has no {module}.{name}")
    # what is only in the source text of a module (a method, not a module-level name)
    for module, word, why in (
        ("tess_ui.composed", "_wire_syntax", "the toolkit of main"),
        ("tess_shell_config.preview_view", "_crowded", "the View's surface names, #464"),
    ):
        source = Path(importlib.import_module(module).__file__ or "").read_text()
        ok = word in source
        print(f"  {module}: {word} ({why}): {'present' if ok else 'MISSING'}")
        if not ok:
            problems.append(f"the installed code of {module} lacks {word} ({why})")
    if problems:
        print("STALE KIT: " + "; ".join(problems))
        print("run  fish setup.fish  (after  fish tools/build-wheels.fish  if the wheels are old)")
        return 1
    print("the installed code is the build this kit names")
    return 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1])))
