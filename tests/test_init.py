"""``tesserae-shell init`` writes the Default Desktop (or, with ``--starter``, the teaching starter)
into an empty configuration folder and never overwrites anything."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tess_shell import init_command
from tess_shell.cli import main
from tess_shell.init_command import STARTER


@pytest.fixture(autouse=True)
def no_machine_entries(monkeypatch: pytest.MonkeyPatch) -> None:
    """The pinned launchers come from the machine's desktop entries: a test fixes them."""
    monkeypatch.setattr(init_command, "installed_entries", lambda: set())


def snapshot(root: Path) -> dict[str, str]:
    return {
        p.relative_to(root).as_posix(): p.read_text()
        for p in sorted(root.rglob("*"))
        if p.is_file()
    }


def test_init_writes_the_starter_into_a_folder_that_does_not_exist(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    folder = tmp_path / "new" / "config"
    assert main(["init", "--starter", "--config-dir", str(folder)]) == 0
    assert snapshot(folder) == snapshot(STARTER)
    assert "Shells/Main_Shell.tdl" in capsys.readouterr().out


def test_init_accepts_the_empty_folders_the_shell_makes(tmp_path: Path) -> None:
    for name in ("Shells", "Modules", "Themes"):
        (tmp_path / name).mkdir()
    assert main(["init", "--starter", "--config-dir", str(tmp_path)]) == 0
    assert snapshot(tmp_path) == snapshot(STARTER)


def test_the_written_starter_passes_check(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["init", "--quiet", "--config-dir", str(tmp_path)]) == 0
    capsys.readouterr()
    assert main(["check", "--json", "--config-dir", str(tmp_path)]) == 0
    assert json.loads(capsys.readouterr().out)["ok"] is True


@pytest.mark.parametrize("existing", ["settings.tdl", "Shells/Mine.tdl", "Modules/Deep/note.txt"])
def test_init_never_touches_a_folder_that_has_a_file(
    tmp_path: Path, existing: str, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / existing
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("mine\n")
    before = snapshot(tmp_path)
    assert main(["init", "--config-dir", str(tmp_path)]) == 1
    assert snapshot(tmp_path) == before
    err = capsys.readouterr().err
    assert "already has files" in err and "nothing was changed" in err


def test_init_json_says_what_it_wrote_or_why_not(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["init", "--json", "--config-dir", str(tmp_path)]) == 0
    done = json.loads(capsys.readouterr().out)
    desktop = init_command.starter_files(init_command.DESKTOP)
    assert done["ok"] is True and done["written"] == [p.as_posix() for p in desktop]
    assert main(["init", "--json", "--config-dir", str(tmp_path)]) == 1
    assert json.loads(capsys.readouterr().out)["ok"] is False


def test_init_refuses_a_path_that_is_a_file(tmp_path: Path) -> None:
    target = tmp_path / "file"
    target.write_text("x")
    assert main(["init", "--config-dir", str(target)]) == 1
    assert target.read_text() == "x"
