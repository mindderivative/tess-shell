"""Dry run of the 0.3.0 verification kit on a PRIVATE KWin (not collected by pytest).

``python -m tests.kwin.dryrun_verify030 KIT_DIR [variant ...]`` runs the kit's own ``run.fish`` (from
the PyPI venv that ``setup.fish`` made) inside a private bus and a private ``kwin_wayland --virtual``,
drives it with the kit's ``ctl.fish`` and reads the log: every surface opens, no error or warning,
the Launcher opens and closes, a live Scheme and Density switch reload clean, the shell ends by
itself on ``stop``. It touches nothing real: the bus, the runtime folder and the compositor are the
sandbox's (``tests/kitlib.py`` refuses a real one), and the output is named ``TESS_OUTPUT``."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

from tests import kitdrive, kitlib

# tre's own environment (it has pywayland: the key events go through KWin's fake input)
TRE_PY = str(
    Path(os.environ.get("TRE_DIR", Path.home() / "Projects/rustDev/projects/tre"))
    / ".venv/bin/python"
)
SURFACES = {
    "main": ["Top_Bar", "Fade_Bar", "Lab", "Lists"],
    "frame": ["Ring", "Dock"],
    "shortcuts": ["Top_Bar", "Notes"],
}


def output_name(env: dict[str, str], python: str) -> str:
    code = "import tess_re;print(','.join(o.name for o in tess_re.App().outputs()))"
    done = subprocess.run([python, "-c", code], env=env, capture_output=True, text=True, timeout=30)
    names = done.stdout.strip().split(",")
    return names[0] if names and names[0] else ""


def run_variant(kit: Path, variant: str, report: list[str]) -> bool:
    ok = True
    python = str(kit / "venv-main" / "bin" / "python")
    with kitlib.private_bus() as bus, kitlib.private_kwin(bus, width=1920, height=1080) as kw:
        env = {**kw.env, "TESS_OUTPUT": output_name(kw.env, python)}
        report.append(f"[{variant}] private output: {env['TESS_OUTPUT']!r}")
        shutil.rmtree(kit / "work", ignore_errors=True)
        log = kit / f"dryrun-{variant}.log"
        sink = open(log, "w")  # noqa: SIM115
        shell = subprocess.Popen(
            ["fish", str(kit / "run.fish"), variant, "4"],
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=sink,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )

        def text() -> str:
            return log.read_text(errors="replace")

        def wait(pattern: str, timeout: float = 40) -> bool:
            end = time.monotonic() + timeout
            while time.monotonic() < end:
                if re.search(pattern, text()):
                    return True
                if shell.poll() is not None:
                    return bool(re.search(pattern, text()))
                time.sleep(0.3)
            return False

        def ctl(*args: str) -> str:
            done = subprocess.run(
                ["fish", str(kit / "ctl.fish"), variant, *args],
                env=env,
                capture_output=True,
                text=True,
                timeout=30,
            )
            return (done.stdout + done.stderr).strip()

        try:
            for name in SURFACES[variant]:
                found = wait(
                    rf"(Bar|Panel|Frame) {name}\b.*(configured|opened|anchor|built)|melded Panel {name} built"
                )
                ok &= found
                report.append(f"[{variant}] surface {name}: {'opened' if found else 'NOT SEEN'}")
            keys = kitdrive.Input(TRE_PY, env)
            if variant == "main":
                # the Launcher by its own CLI, a search typed with real key events, Enter starts the
                # kit's fake application: its marker line is the proof
                ctl("launcher")
                time.sleep(1.0)
                keys.type("kit app 07")
                time.sleep(0.5)
                keys.key("Enter")
                marker = kit / "work" / "launched.txt"
                started = False
                for _ in range(40):
                    if marker.exists() and "07" in marker.read_text():
                        started = True
                        break
                    time.sleep(0.25)
                ok &= started
                report.append(
                    f"[{variant}] Launcher: typed 'kit app 07', Enter -> started: {started}"
                )
                for step in (
                    ("launcher",),
                    ("hide-launcher",),
                    ("scheme", "LIGHT"),
                    ("density", "DENSE"),
                    ("scheme", "DARK"),
                    ("density", "COMPACT"),
                ):
                    out = ctl(*step)
                    report.append(f"[{variant}] ctl {' '.join(step)}: {out[:90]}")
                    time.sleep(1.5)
            if variant == "shortcuts":
                reg = re.findall(r"shortcuts: \d+ of \d+ actions registered", text())
                ok &= bool(reg)
                report.append(f"[{variant}] {reg[:1]}")
                keys.chord("Ctrl", "Alt", "Shift", "F10")
                shown = wait(r"Panel Launcher .*(shown|opened)", 15)
                ok &= shown
                report.append(
                    f"[{variant}] global key Ctrl+Alt+Shift+F10 -> Launcher shown: {shown}"
                )
                keys.key("Escape")
            keys.close()
            report.append(f"[{variant}] status: {ctl('status')[:120]!r}")
            report.append(f"[{variant}] stop: {ctl('stop')[:60]!r}")
            ended = False
            for _ in range(60):
                if shell.poll() is not None:
                    ended = True
                    break
                time.sleep(0.5)
            ok &= ended
            report.append(f"[{variant}] ended by itself: {ended} (exit {shell.poll()})")
        finally:
            if shell.poll() is None:
                os.killpg(shell.pid, 15)  # our own process group
                shell.wait(timeout=20)
            sink.close()
        bad = [ln for ln in text().splitlines() if re.search(r"\| (WARNING|ERROR|CRITICAL) ", ln)]
        report.append(f"[{variant}] warnings/errors in the log: {len(bad)}")
        for ln in bad[:12]:
            report.append(f"    {ln[:200]}")
    return ok


def main(argv: list[str]) -> int:
    kit = Path(argv[0]).resolve()
    variants = argv[1:] or ["main", "frame", "shortcuts"]
    report: list[str] = []
    ok = True
    for variant in variants:
        ok &= run_variant(kit, variant, report)
    print("\n".join(report))
    print("DRY RUN", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
