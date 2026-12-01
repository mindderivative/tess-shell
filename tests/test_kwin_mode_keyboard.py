"""Shortcut mode takes the keyboard from an application that has it (private KWin, two clients).

KWin activates a layer surface only when its keyboard interactivity changes between none and a
word that accepts focus. The shipped configs write ``Keyboard: ON_DEMAND`` on bars, so the mode's
``EXCLUSIVE`` on top of it changed nothing KWin acts on and Tab and the exit key went to the
application (the 0.3.0 finding on a real KWin 6.8). The mode now goes through ``none``."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

from tests import kitdrive, kitlib
from tests.kwin.dryrun_verify030 import TRE_PY, output_name
from tests.kwin.prepare_verify_030 import SOURCE

CLIENT = Path(__file__).parent / "kwin" / "mode_key_client.py"


def wait_for(path: Path, text: str, seconds: float) -> bool:
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if path.exists() and text in path.read_text(errors="replace"):
            return True
        time.sleep(0.25)
    return False


@pytest.mark.skipif(
    not (
        shutil.which("kwin_wayland")
        and shutil.which("dbus-run-session")
        and shutil.which("gdbus")
        and Path(TRE_PY).exists()
    ),
    reason="needs kwin_wayland, dbus-run-session, gdbus and tre's venv",
)
def test_the_mode_takes_the_keyboard_from_an_application_that_has_it(tmp_path: Path) -> None:
    shutil.copytree(SOURCE / "config-shortcuts", tmp_path / "cfg")
    (tmp_path / "state").mkdir()
    shell_log, client_log = tmp_path / "shell.log", tmp_path / "client.log"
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
        client = None
        keys = None
        try:
            assert wait_for(shell_log, "5 of 5 actions registered", 30), shell_log.read_text()
            client = subprocess.Popen(
                [sys.executable, str(CLIENT), str(client_log)],
                env=env,
                stdin=subprocess.DEVNULL,
                start_new_session=True,
            )
            assert wait_for(client_log, "client up", 20)
            time.sleep(2)
            keys = kitdrive.Input(TRE_PY, env)
            keys.click(300, 300)  # the application has the keyboard
            time.sleep(1)
            keys.key("a")
            assert wait_for(client_log, "key a", 5), "the client does not hear keys: test is blind"
            keys.chord("Ctrl", "Alt", "Shift", "F9")  # the global key: the mode starts
            assert wait_for(shell_log, "takes the keyboard (exclusive)", 10)
            time.sleep(0.5)
            keys.key("Tab")
            assert wait_for(shell_log, "mode Top_Bar, focus Notes", 5), shell_log.read_text()
            time.sleep(2.5)  # past the wait after which the mode would have ended
            assert "key tab" not in client_log.read_text().lower()
            assert "did not give" not in shell_log.read_text()
            # the exit key is a four-key chord: a layer window never reports the held modifiers
            # on a key event (tre), so the shell reads them from the modifier keys' own events
            keys.chord("Ctrl", "Alt", "Shift", "F11")
            assert wait_for(shell_log, "shortcut mode: off", 5), shell_log.read_text()
            assert "f11" not in client_log.read_text().lower()
        finally:
            if keys is not None:
                keys.close()
            for proc in (client, shell):
                if proc is not None:
                    os.killpg(proc.pid, 15)
                    proc.wait(timeout=30)
