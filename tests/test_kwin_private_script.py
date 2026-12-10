"""The KWin action script is written only into a folder that is the user's own and private."""

from __future__ import annotations

import os
import stat
from pathlib import Path

import pytest

from tess_shell.services.kwin import UnsafeFolder, write_private_script


def test_the_script_is_new_and_mode_600_in_a_private_folder(tmp_path: Path) -> None:
    folder = tmp_path / "run"
    path = folder / "a.js"
    write_private_script(folder, path, "one")
    write_private_script(folder, path, "two")  # an older file of the name is replaced
    assert path.read_text() == "two"
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert stat.S_IMODE(folder.stat().st_mode) == 0o700


def test_our_own_folder_that_is_open_to_others_is_closed_to_700(tmp_path: Path) -> None:
    folder = tmp_path / "open"
    folder.mkdir()
    os.chmod(folder, 0o755)
    write_private_script(folder, folder / "a.js", "x")
    assert stat.S_IMODE(folder.stat().st_mode) == 0o700 and (folder / "a.js").read_text() == "x"


def test_a_folder_of_another_owner_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder = tmp_path / "theirs"
    folder.mkdir(mode=0o700)
    monkeypatch.setattr(os, "getuid", lambda: os.stat(folder).st_uid + 1)
    with pytest.raises(UnsafeFolder):
        write_private_script(folder, folder / "a.js", "x")
    assert list(folder.iterdir()) == []


def test_a_failed_write_leaves_no_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    folder = tmp_path / "run"
    real = os.fdopen

    def broken(fd: int, *args: object, **kwargs: object) -> object:
        handle = real(fd, *args, **kwargs)  # type: ignore[call-overload]
        handle.write = lambda text: (_ for _ in ()).throw(OSError(28, "No space left"))  # type: ignore[method-assign]
        return handle

    monkeypatch.setattr(os, "fdopen", broken)
    with pytest.raises(OSError):
        write_private_script(folder, folder / "a.js", "x")
    assert list(folder.iterdir()) == []


def test_a_folder_a_link_or_a_file_is_refused(tmp_path: Path) -> None:
    plain = tmp_path / "file"
    plain.write_text("x")
    with pytest.raises(UnsafeFolder):
        write_private_script(plain, plain / "a.js", "x")
    real = tmp_path / "real"
    real.mkdir(mode=0o700)
    link = tmp_path / "link"
    link.symlink_to(real)
    with pytest.raises(UnsafeFolder):
        write_private_script(link, link / "a.js", "x")
    assert list(real.iterdir()) == []


def test_a_planted_link_at_the_file_name_is_not_followed(tmp_path: Path) -> None:
    folder = tmp_path / "run"
    folder.mkdir(mode=0o700)
    target = tmp_path / "target"
    target.write_text("keep")
    (folder / "a.js").symlink_to(target)
    write_private_script(folder, folder / "a.js", "new")
    assert target.read_text() == "keep"
    assert (folder / "a.js").read_text() == "new" and not (folder / "a.js").is_symlink()
