"""Expected-look screenshots for the 0.3.0 verification kit (not collected by pytest).

``python -m tests.kwin.shots_verify030 KIT_DIR`` starts the kit's configs on a PRIVATE headless
sway (1920x1080, software rendering) and writes ``KIT_DIR/expected/*.png`` with ``grim``. It is
what the shell draws on a test compositor: on KWin the fonts and shadows differ a little, so the
pictures show WHAT to look for (layout, state, colour), not pixels. Pointer and key states are
reached by ``swaymsg`` and ``wtype``; the places to point at come from the preview model's
measured layout (``tess_shell.preview``), not from guesses. Nothing real is touched."""

from __future__ import annotations

import os
import re
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

from tess_shell.preview import VirtualOutput, preview
from tests import kitlib
from tests.live_pointer import VirtualPointer
from tests.sway import PrivateSway

KIT_FILES = ("config-main", "config-frame", "config-shortcuts", "bin")


def prepare(kit: Path, work: Path, variant: str, output: str) -> Path:
    shutil.rmtree(work, ignore_errors=True)
    (work / "state").mkdir(parents=True)
    (work / "data" / "applications").mkdir(parents=True)
    (work / "share").mkdir()
    for n in range(1, 31):
        (work / "data" / "applications" / f"kit-app-{n:02d}.desktop").write_text(
            f"[Desktop Entry]\nType=Application\nName=Kit App {n:02d}\n"
            f"Comment=Fake application {n:02d}\nExec={kit}/bin/marker {n:02d}\n"
        )
    real = os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share"
    for d in (Path(p) for p in real.split(":") if p):
        if d.is_dir():
            for e in d.iterdir():
                if e.name != "applications" and not (work / "share" / e.name).exists():
                    (work / "share" / e.name).symlink_to(e)
    config = work / f"config-{variant}"
    shutil.copytree(kit / f"config-{variant}", config)
    shell = config / "Shells" / "Main_Shell.tdl"
    shell.write_text(shell.read_text().replace("HDMI-A-1", output))
    return config


class Run:
    def __init__(
        self, sway: PrivateSway, kit: Path, work: Path, config: Path, bus_address: str
    ) -> None:
        self.sway, self.config, self.work = sway, config, work
        env = {
            **sway.env,
            "XDG_STATE_HOME": str(work / "state"),
            "XDG_DATA_HOME": str(work / "data"),
            "XDG_DATA_DIRS": str(work / "share"),
            "TESS_KIT_WORK": str(work),
            "DBUS_SESSION_BUS_ADDRESS": bus_address,  # the sandbox's, for the CLI
        }
        self.env = env
        self.pointer = VirtualPointer(sway.env, 1920, 1080)
        self.holder: subprocess.Popen[bytes] | None = None
        self.log = open(work / "shell.log", "w")  # noqa: SIM115
        self.process = subprocess.Popen(
            [sys.executable, "-m", "tess_shell", "run", "--config-dir", str(config)],
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=self.log,
            start_new_session=True,
        )

    def text(self) -> str:
        return (self.work / "shell.log").read_text(errors="replace")

    def wait(self, pattern: str, timeout: float = 40) -> None:
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            if re.search(pattern, self.text()):
                return
            time.sleep(0.2)
        raise TimeoutError(f"never saw /{pattern}/:\n{self.text()[-800:]}")

    def cli(self, *args: str) -> str:
        done = subprocess.run(
            [sys.executable, "-m", "tess_shell", "--config-dir", str(self.config), *args],
            env=self.env,
            capture_output=True,
            text=True,
            timeout=30,
        )
        return done.stdout + done.stderr

    def shot(self, path: Path) -> None:
        time.sleep(0.8)
        data = subprocess.run(
            ["grim", "-t", "png", "-"], env=self.sway.env, capture_output=True, check=True
        ).stdout
        path.write_bytes(data)

    def move(self, x: float, y: float) -> None:
        self.pointer.move(int(x), int(y))

    def click(self, x: float, y: float) -> None:
        self.move(x, y)
        time.sleep(0.2)
        self.pointer.click()

    def hold_keyboard(self) -> None:
        """A virtual keyboard that stays (our own child, ended in ``stop``): the seat keeps a
        keyboard between the short-lived ``wtype`` runs, so no key is lost to a new device."""
        self.holder = subprocess.Popen(
            ["wtype", "-k", "F24", "-s", "300000"], env=self.sway.env, start_new_session=True
        )
        time.sleep(0.8)

    def keys(self, *args: str) -> None:
        subprocess.run(["wtype", "-s", "300", *args], env=self.sway.env, timeout=20, check=True)

    def stop(self) -> None:
        self.pointer.close()
        if self.holder is not None and self.holder.poll() is None:
            self.holder.terminate()  # our own child
            self.holder.wait(timeout=10)
        if self.process.poll() is None:
            os.killpg(self.process.pid, signal.SIGTERM)  # our own process group
            try:
                self.process.wait(timeout=15)
            except subprocess.TimeoutExpired:
                os.killpg(self.process.pid, signal.SIGKILL)
        self.log.close()


def center(
    config: Path, surface: str, text: str, out: tuple[int, int] = (1920, 1080)
) -> tuple[float, float]:
    """The middle of the block or module with ``text`` in ``surface`` (output pixels), from the
    measured preview."""
    outputs = [VirtualOutput("HEADLESS-1", out[0], out[1])]
    model = preview(config, None, outputs, measure=[surface]).to_dict()
    bar = next(s for s in model["surfaces"] if s["name"] == surface)

    def find(blocks: list[dict[str, Any]]) -> dict[str, Any] | None:
        for b in blocks:
            said = b.get("text") or (b.get("params") or {}).get("Text")
            said = said or (b.get("params") or {}).get("Label")
            if said == text and b.get("layout"):
                return b
            if (hit := find(b.get("children") or [])) is not None:
                return hit
        return None

    hit = find(bar["blocks"])
    if hit is None:
        raise LookupError(f"nothing with the text {text!r} in {surface}")
    box = hit["layout"]
    return (
        bar["rect"]["x"] + box["x"] + box["width"] / 2,
        bar["rect"]["y"] + box["y"] + box["height"] / 2,
    )


def main(argv: list[str]) -> int:
    kit = Path(argv[0]).resolve()
    shots = kit / "expected"
    shots.mkdir(exist_ok=True)
    made: list[str] = []
    for variant, steps in (("main", main_steps), ("frame", frame_steps)):
        sway = PrivateSway().start()
        run: Run | None = None
        try:
            with kitlib.private_bus() as bus:
                sway.msg("output", "HEADLESS-1", "mode", "1920x1080")
                sway.msg("output", "*", "bg", "#53606e", "solid_color")  # shadows need a ground
                work = Path(sway.runtime) / f"w-{variant}"
                config = prepare(kit, work, variant, "HEADLESS-1")
                run = Run(sway, kit, work, config, bus.address)
                run.wait(r"Top_Bar|Ring")
                made += steps(run, config, shots)
        finally:
            if run is not None:
                run.stop()
            sway.stop()
    print("\n".join(made))
    return 0


def main_steps(run: Run, config: Path, shots: Path) -> list[str]:
    run.wait(r"Panel Lists .*(anchor|opened|configured)")
    time.sleep(1.5)
    out = []
    run.shot(shots / "main-dark.png")
    out.append("main-dark.png")
    # tooltip card and hover on a Lab button: the pointer rests on "One"
    x, y = center(config, "Lab", "One")
    run.move(x - 40, y - 40)
    time.sleep(0.3)
    run.move(x, y)
    time.sleep(1.0)
    run.shot(shots / "tooltip-and-hover.png")
    out.append("tooltip-and-hover.png")
    run.move(960, 500)
    # the multi-select list: click Apple, Shift+Down twice (the engine's own range)
    lx, ly = center(config, "Lists", "Fruit")  # the List module's middle; its rows are 28 high
    box = 150 / 2
    run.click(lx, ly - box + 14)
    time.sleep(0.4)
    run.hold_keyboard()  # a fresh virtual keyboard loses its first key: keep one
    # two presses: on this compositor the first one after a click only wakes the list (see the kit's
    # checklist, C4: the owner is asked whether one press already extends on KWin)
    run.keys("-M", "shift", "-k", "Down", "-k", "Down", "-m", "shift")
    run.shot(shots / "multi-select.png")
    out.append("multi-select.png")
    # the Launcher: 30 entries, a scrollbar
    run.cli("toggle", "Launcher")
    time.sleep(1.0)
    run.shot(shots / "launcher.png")
    out.append("launcher.png")
    run.cli("hide", "Launcher")
    # the light scheme, live
    settings = config / "settings.tdl"
    settings.write_text(re.sub(r"Scheme: [A-Z]+", "Scheme: LIGHT", settings.read_text()))
    time.sleep(2.5)
    run.shot(shots / "main-light.png")
    out.append("main-light.png")
    return out


def frame_steps(run: Run, config: Path, shots: Path) -> list[str]:
    run.wait(r"melded Panel Dock built")
    time.sleep(1.5)
    run.shot(shots / "frame.png")
    return ["frame.png"]


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
