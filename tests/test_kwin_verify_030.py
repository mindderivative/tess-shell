"""The 0.3.0 real-KWin verification kit (``tests/kwin/prepare_verify_030.py``): its files exist, its
configs check clean, the scripts parse, the safety rules are in the scripts, and the checklist
is numbered once and names only pictures the kit makes. Nothing here starts a shell, touches
``~/.config`` or the real bus; the end-to-end dry run is ``tests/kwin/dryrun_verify030.py``."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from tests.kwin import prepare_verify_030 as kit

VARIANTS = ("main", "frame", "shortcuts")
PICTURES = {
    "main-dark.png",
    "tooltip-and-hover.png",
    "multi-select.png",
    "launcher.png",
    "main-light.png",
    "frame.png",
}


@pytest.fixture
def root(tmp_path: Path) -> Path:
    return kit.write_kit(tmp_path / "kit")


def test_every_file_of_the_kit_exists_and_the_scripts_are_executable(root: Path) -> None:
    for name in ("setup.fish", "run.fish", "ctl.fish", "bin/marker", "CHECKLIST.md", "README.md"):
        assert (root / name).is_file(), name
    for name in ("setup.fish", "run.fish", "ctl.fish", "bin/marker"):
        assert os.access(root / name, os.X_OK), name
    for variant in VARIANTS:
        assert (root / f"config-{variant}" / "Shells" / "Main_Shell.tdl").is_file()
        assert (root / f"config-{variant}" / "settings.tdl").is_file()


@pytest.mark.parametrize("variant", VARIANTS)
def test_each_config_checks_clean(root: Path, variant: str) -> None:
    config = root / f"config-{variant}"
    done = subprocess.run(
        [sys.executable, "-m", "tess_shell", "check", "--config-dir", str(config)],
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert done.returncode == 0, done.stdout + done.stderr
    assert "warning" not in done.stdout + done.stderr


def test_every_config_names_hdmi_a_1_and_never_dp_1(root: Path) -> None:
    for variant in VARIANTS:
        text = (root / f"config-{variant}" / "Shells" / "Main_Shell.tdl").read_text()
        assert "Connector: HDMI-A-1" in text and "DP-1" not in text


def test_only_the_shortcuts_variant_registers_global_keys(root: Path) -> None:
    for variant in VARIANTS:
        text = (root / f"config-{variant}" / "settings.tdl").read_text()
        assert ("Global_Shortcuts: true" in text) == (variant == "shortcuts"), variant


@pytest.mark.skipif(shutil.which("fish") is None, reason="no fish")
def test_the_fish_scripts_parse(root: Path) -> None:
    for name in ("setup.fish", "run.fish", "ctl.fish"):
        done = subprocess.run(["fish", "-n", str(root / name)], capture_output=True, text=True)
        assert done.returncode == 0, f"{name}: {done.stderr}"


@pytest.mark.skipif(shutil.which("fish") is None, reason="no fish")
def test_run_refuses_dp_1_before_it_does_anything(root: Path) -> None:
    done = subprocess.run(
        ["fish", str(root / "run.fish"), "main"],
        env={**os.environ, "TESS_OUTPUT": "DP-1"},
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert done.returncode == 2 and "DP-1 is never used" in done.stdout
    assert not (root / "work").exists()


def test_the_scripts_signal_nothing_by_name_and_end_the_shell_by_timeout(root: Path) -> None:
    by_name = re.compile(r"\b(" + "|".join(["pk" + "ill", "kill" + "all", "pg" + "rep"]) + r")\b")
    for name in ("setup.fish", "run.fish", "ctl.fish"):
        assert not by_name.search((root / name).read_text()), name
    run = (root / "run.fish").read_text()
    assert "timeout --signal=TERM" in run and "XDG_STATE_HOME $work/state" in run


def test_the_checklist_numbers_each_item_once_and_names_only_pictures_the_kit_makes(
    root: Path,
) -> None:
    text = (root / "CHECKLIST.md").read_text()
    ids = re.findall(r"^\* ([A-Z]\d+) ", text, re.M)
    assert len(ids) == len(set(ids)) >= 40, ids
    for picture in re.findall(r"expected/([a-z-]+\.png)", text):
        assert picture in PICTURES, picture


def test_no_key_the_kit_asks_for_quits_or_closes_an_ordinary_application(root: Path) -> None:
    # An owner pressed Ctrl+Q for the mode's exit key and his editor quit without saving.
    hazards = ("Ctrl+Q", "Ctrl+W", "Alt+F4", "Ctrl+Shift+Q")
    for variant in VARIANTS:
        settings = (root / f"config-{variant}" / "settings.tdl").read_text()
        for line in settings.splitlines():
            if "Exit_Shortcut_Mode" in line:
                assert not any(h.lower() in line.lower() for h in hazards), line
    checklist = (root / "CHECKLIST.md").read_text()
    for hazard in hazards:
        assert hazard not in checklist, hazard
    assert checklist.lstrip().splitlines()[2].startswith("**SAVE AFTER EVERY SECTION")


@pytest.mark.skipif(shutil.which("fish") is None, reason="no fish")
def test_ctl_note_appends_a_timestamped_line_to_answers_md(root: Path) -> None:
    for text in ("B3 pass", "B4 fail: it did not fade"):
        done = subprocess.run(
            ["fish", str(root / "ctl.fish"), "note", *text.split(" ", 1)],
            capture_output=True,
            text=True,
        )
        assert done.returncode == 0, done.stderr
    lines = (root / "answers.md").read_text().splitlines()
    assert len(lines) == 2
    assert re.match(r"\d{4}-\d\d-\d\d \d\d:\d\d:\d\d  B3 pass$", lines[0])
    assert lines[1].endswith("B4 fail: it did not fade")


def test_the_readme_says_where_to_start_and_what_each_section_needs(root: Path) -> None:
    readme = (root / "README.md").read_text()
    assert "To start at section C" in readme
    assert "global keys" in readme and "systemd/user" in readme


def test_every_variant_runs_the_build_from_main_and_section_r_retests_run_1(root: Path) -> None:
    run = (root / "run.fish").read_text()
    assert "set venv $kit/venv-main" in run and "$venv/bin/tesserae-shell run" in run
    assert (
        "git+https://github.com/mindderivative/tess-shell@main" in (root / "setup.fish").read_text()
    )
    readme = (root / "README.md").read_text()
    assert "fish setup.fish main" in readme and "Start with section R" in readme
    checklist = (root / "CHECKLIST.md").read_text()
    assert "known finding" not in checklist.lower()
    assert "H4b" in checklist and "ctl.fish denied" in checklist
    for item in ("R1", "R2", "R3", "R4", "R5", "R6", "R7"):
        assert f"* {item} (" in checklist, item
    assert "Margin" not in (root / "config-frame" / "Shells" / "Main_Shell.tdl").read_text()
    assert "./venv/bin" not in checklist and "$kit/venv/" not in run
