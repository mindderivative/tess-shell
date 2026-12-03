"""Shift+F6 held goes back through every surface (private KWin).

Run 2 on a real KWin: the first Shift+F6 went back, the next ones forward, because the keyboard had
moved to a surface that never saw Shift go down (tre 0.6.13 reported no held modifiers on a
layer surface and the shell tracked them itself; tre 0.6.14 reports them, and this test holds
Shift across the hand-over on a real KWin)."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

from tests import kitdrive, kitlib
from tests.kwin.dryrun_verify030 import TRE_PY, output_name
from tests.kwin.prepare_verify_030 import SOURCE
from tests.test_kwin_mode_keyboard import wait_for


def focus_lines(log: Path) -> list[str]:
    found = re.findall(r"shortcut mode: mode \S+, focus (\S+)", log.read_text(errors="replace"))
    return [f for i, f in enumerate(found) if i == 0 or f != found[i - 1]]


@pytest.mark.skipif(
    not (
        shutil.which("kwin_wayland")
        and shutil.which("dbus-run-session")
        and shutil.which("gdbus")
        and Path(TRE_PY).exists()
    ),
    reason="needs kwin_wayland, dbus-run-session, gdbus and tre's venv",
)
def test_a_held_shift_f6_goes_back_through_every_surface(tmp_path: Path) -> None:
    shutil.copytree(SOURCE / "config-main", tmp_path / "cfg")
    (tmp_path / "state").mkdir()
    shell_log = tmp_path / "shell.log"
    with (
        kitlib.private_bus() as bus,
        kitlib.private_kwin(bus, width=1920, height=1080) as kwin,
    ):
        env = {**kwin.env, "XDG_STATE_HOME": str(tmp_path / "state")}
        main = tmp_path / "cfg" / "Shells" / "Main_Shell.tdl"
        main.write_text(main.read_text().replace("HDMI-A-1", output_name(kwin.env, sys.executable)))
        shell = subprocess.Popen(
            [sys.executable, "-m", "tess_shell", "run", "--config-dir", str(tmp_path / "cfg")],
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=shell_log.open("w"),
            start_new_session=True,
        )
        keys = None
        try:
            assert wait_for(shell_log, "kwin: the script", 30), shell_log.read_text()
            time.sleep(2)
            keys = kitdrive.Input(TRE_PY, env)
            keys.click(1000, 12)  # an empty place of the top bar: it has the keyboard
            time.sleep(1)
            for _ in range(4):  # a whole cycle forward
                keys.key("F6")
                time.sleep(0.6)
            forward = focus_lines(shell_log)
            assert len(forward) >= 4, forward
            cycle = forward[-4:]  # ... ends where it began
            keys.down("Shift")
            for _ in range(3):
                keys.key("F6")
                time.sleep(0.6)
            keys.up("Shift")
            back = focus_lines(shell_log)[len(forward) :]
            assert back == [cycle[2], cycle[1], cycle[0]], (cycle, back)
        finally:
            if keys is not None:
                keys.close()
            os.killpg(shell.pid, 15)
            shell.wait(timeout=30)
