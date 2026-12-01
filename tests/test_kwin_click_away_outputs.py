"""A click on another output closes a shown Launcher too (private KWin with two outputs).

The click-away catcher (M7k) was one transparent surface on the Launcher's own output, so a click on
a window of the other output neither closed the Launcher nor was swallowed: the Launcher stayed up
over the owner's other screen (found on a real KWin, run 1, D5)."""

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
from tests.kwin.dryrun_verify030 import TRE_PY
from tests.kwin.prepare_verify_030 import SOURCE
from tests.test_kwin_mode_keyboard import wait_for


@pytest.mark.skipif(
    not (
        shutil.which("kwin_wayland")
        and shutil.which("dbus-run-session")
        and shutil.which("gdbus")
        and Path(TRE_PY).exists()
    ),
    reason="needs kwin_wayland, dbus-run-session, gdbus and tre's venv",
)
def test_a_click_on_the_other_output_closes_the_launcher(tmp_path: Path) -> None:
    shutil.copytree(SOURCE / "config-main", tmp_path / "cfg")
    (tmp_path / "state").mkdir()
    shell_log = tmp_path / "shell.log"
    with (
        kitlib.private_bus() as bus,
        kitlib.private_kwin(bus, width=1280, height=720, outputs=2) as kwin,
    ):
        env = {**kwin.env, "XDG_STATE_HOME": str(tmp_path / "state")}
        code = "import tess_re;print(','.join(o.name for o in tess_re.App().outputs()))"
        names = (
            subprocess.run(
                [sys.executable, "-c", code], env=env, capture_output=True, text=True, timeout=30
            )
            .stdout.strip()
            .split(",")
        )
        assert len(names) == 2, names
        main = tmp_path / "cfg" / "Shells" / "Main_Shell.tdl"
        main.write_text(main.read_text().replace("HDMI-A-1", names[0]))
        cfg = ["--config-dir", str(tmp_path / "cfg")]
        shell = subprocess.Popen(
            [sys.executable, "-m", "tess_shell", "run", *cfg],
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=shell_log.open("w"),
            start_new_session=True,
        )
        keys = None
        try:
            assert wait_for(shell_log, "kwin: the script", 30), shell_log.read_text()
            time.sleep(2)
            subprocess.run(
                [sys.executable, "-m", "tess_shell", *cfg, "toggle", "Launcher"],
                env=env,
                check=True,
                timeout=30,
            )
            assert wait_for(shell_log, f"Panel Launcher on {names[0]} shown", 15)
            time.sleep(1)
            # a catcher covers each output: two layer surfaces of the size of an output, side by
            # side (the second output sits right of the first one)
            script = tmp_path / "windows.js"
            script.write_text(
                "(function () { const ws = workspace.windowList();"
                " for (let i = 0; i < ws.length; i++) { const g = ws[i].frameGeometry;"
                ' console.log("CATCHER? " + g.x + "," + g.y + " " + g.width + "x" + g.height);'
                " } })();"
            )
            loaded = kitdrive.gdbus(
                env, "org.kde.KWin", "/Scripting", "org.kde.kwin.Scripting.loadScript",
                str(script), "list-windows",
            )  # fmt: skip
            number = re.search(r"(\d+)", loaded.stdout)
            assert number, loaded.stderr
            kitdrive.gdbus(
                env, "org.kde.KWin", f"/Scripting/Script{number.group(1)}",
                "org.kde.kwin.Script.run",
            )  # fmt: skip
            assert wait_for(kwin.log, "CATCHER? 1280,0 1280x720", 10), kwin.log.read_text()[-800:]
            assert "CATCHER? 0,0 1280x720" in kwin.log.read_text()
            keys = kitdrive.Input(TRE_PY, env)
            keys.click(1280 + 640, 300)  # the other output
            assert wait_for(shell_log, "Panel Launcher: a click elsewhere closes it", 10), (
                shell_log.read_text()[-1500:]
            )
        finally:
            if keys is not None:
                keys.close()
            os.killpg(shell.pid, 15)
            shell.wait(timeout=30)


def run_script(env: dict[str, str], folder: Path, name: str, body: str) -> None:
    """Run a one-shot KWin script on the private KWin (its console.log goes to kwin.log)."""
    script = folder / f"{name}.js"
    script.write_text("(function () { " + body + " })();")
    loaded = kitdrive.gdbus(
        env, "org.kde.KWin", "/Scripting", "org.kde.kwin.Scripting.loadScript", str(script), name
    )
    number = re.search(r"(\d+)", loaded.stdout)
    assert number, loaded.stderr
    kitdrive.gdbus(
        env, "org.kde.KWin", f"/Scripting/Script{number.group(1)}", "org.kde.kwin.Script.run"
    )


@pytest.mark.skipif(
    not (
        shutil.which("kwin_wayland")
        and shutil.which("dbus-run-session")
        and shutil.which("gdbus")
        and Path(TRE_PY).exists()
    ),
    reason="needs kwin_wayland, dbus-run-session, gdbus and tre's venv",
)
def test_a_click_away_gives_the_window_under_the_pointer_the_keyboard(tmp_path: Path) -> None:
    """Run 1 (D5): the click that closes the Launcher is the catcher's, so the window the user
    clicked never saw it and the keyboard stayed where it was. The shell now asks KWin to make
    the window under the pointer the active one."""
    shutil.copytree(SOURCE / "config-main", tmp_path / "cfg")
    (tmp_path / "state").mkdir()
    shell_log, client_log = tmp_path / "shell.log", tmp_path / "client.log"
    client_py = Path(__file__).parent / "kwin" / "mode_key_client.py"
    with (
        kitlib.private_bus() as bus,
        kitlib.private_kwin(bus, width=1280, height=720, outputs=2) as kwin,
    ):
        env = {**kwin.env, "XDG_STATE_HOME": str(tmp_path / "state")}
        code = "import tess_re;print(','.join(o.name for o in tess_re.App().outputs()))"
        names = (
            subprocess.run(
                [sys.executable, "-c", code], env=env, capture_output=True, text=True, timeout=30
            )
            .stdout.strip()
            .split(",")
        )
        main = tmp_path / "cfg" / "Shells" / "Main_Shell.tdl"
        main.write_text(main.read_text().replace("HDMI-A-1", names[0]))
        cfg = ["--config-dir", str(tmp_path / "cfg")]
        shell = subprocess.Popen(
            [sys.executable, "-m", "tess_shell", "run", *cfg],
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=shell_log.open("w"),
            start_new_session=True,
        )
        client = None
        keys = None
        try:
            assert wait_for(shell_log, "kwin: the script", 30), shell_log.read_text()
            client = subprocess.Popen(
                [sys.executable, str(client_py), str(client_log)],
                env=env,
                stdin=subprocess.DEVNULL,
                start_new_session=True,
            )
            assert wait_for(client_log, "client up", 20)
            time.sleep(2)
            # the application window sits on the second output
            run_script(
                env, tmp_path, "move",
                "const ws = workspace.windowList(); for (let i = 0; i < ws.length; i++) {"
                ' if (ws[i].caption === "Key Client") {'
                " ws[i].frameGeometry = {x: 1500, y: 100, width: 400, height: 300}; } }",
            )  # fmt: skip
            time.sleep(1)
            subprocess.run(
                [sys.executable, "-m", "tess_shell", *cfg, "toggle", "Launcher"],
                env=env,
                check=True,
                timeout=30,
            )
            assert wait_for(shell_log, f"Panel Launcher on {names[0]} shown", 15)
            time.sleep(1)
            keys = kitdrive.Input(TRE_PY, env)
            keys.click(1700, 250)  # in the application window, on the other output
            assert wait_for(shell_log, "Panel Launcher: a click elsewhere closes it", 10)
            time.sleep(1.5)
            run_script(
                env, tmp_path, "who",
                "const a = workspace.activeWindow;"
                ' console.log("ACTIVE_IS " + (a ? a.caption : "-"));',
            )  # fmt: skip
            assert wait_for(kwin.log, "ACTIVE_IS Key Client", 10), kwin.log.read_text()[-600:]
        finally:
            if keys is not None:
                keys.close()
            for proc in (client, shell):
                if proc is not None:
                    os.killpg(proc.pid, 15)
                    proc.wait(timeout=30)
