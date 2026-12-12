"""Tasks parity, the user's pins (Tasks Parity): ``pin``, ``unpin``, ``move``, ``reset`` and
Alt+Left/Right on a pinned launcher, the ``tasks.json`` file (mode 600, ids only, nothing trusted)
and that the file wins over the ``Pinned`` param until ``reset``."""

from __future__ import annotations

import importlib.util
import json
import os
import stat
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any

import pytest

from tess_shell.module import Event
from tests.widgets_live import SHIPPED


def load() -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "shipped_tasks_pins", SHIPPED / "Tasks" / "Tasks_Module.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


T = load()


class Apps:
    ready = True

    def get(self, app: str) -> object:
        return object()

    def launch(
        self, app: str, *, use: str | None = None, action: str = "", on_done: Any = None
    ) -> None:
        pass

    def on_changed(self, callback: Any) -> object:
        return SimpleNamespace(cancel=lambda: None)


def tasks(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, pinned: str = "", windows: Any = ()
) -> tuple[Any, list[tuple[str, str]], list[str]]:
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    instance = T.Tasks()
    said: list[tuple[str, str]] = []
    logged: list[str] = []
    use = SimpleNamespace(key="Tasks@u1", monitor="M", params={"Pinned": pinned, "icon_size": 18})
    instance.ctx = SimpleNamespace(  # type: ignore[assignment]
        apps=Apps(),
        uses={"Tasks@u1": use},
        windows=SimpleNamespace(list=lambda: tuple(windows), ready=True, available=True),
        log=SimpleNamespace(warning=logged.append),
        announce=lambda text, politeness="polite", use=None: said.append((text, politeness)),
    )
    instance.name = lambda app: app.title()  # type: ignore[method-assign]
    instance.icon = lambda app, size: f"icon:{app}"  # type: ignore[method-assign]
    instance.refresh = lambda: None  # type: ignore[method-assign]
    instance.state_file = T.state_path()
    return instance, said, logged


EVENT = Event("click", "Tasks@u1")


def file_pins(tmp_path: Path) -> list[str]:
    return json.loads((tmp_path / "tesserae-shell" / "tasks.json").read_text())["pins"]


def test_pin_adds_an_application_and_the_file_is_private_and_holds_ids_only(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    window = SimpleNamespace(id="w1", app="org.kde.kate.desktop", title="a private title")
    instance, said, _ = tasks(monkeypatch, tmp_path, "firefox", windows=[window])
    instance.pin(EVENT, "dolphin")
    instance.pin(EVENT, "w1")  # a window id: its application is pinned
    instance.pin(EVENT, "firefox")  # already pinned: nothing
    assert file_pins(tmp_path) == ["firefox", "dolphin", "org.kde.kate"]
    path = tmp_path / "tesserae-shell" / "tasks.json"
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert "private title" not in path.read_text()
    assert said[0] == ("Dolphin pinned", "polite")
    assert instance.pinned_ids(instance.first_use()) == ["firefox", "dolphin", "org.kde.kate"]


def test_bad_ids_are_never_pinned(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    instance, _, _ = tasks(monkeypatch, tmp_path)
    for bad in ("rm -rf /", "a/b", "$(x)", "", 5, None):
        instance.pin(EVENT, bad)
    assert not (tmp_path / "tesserae-shell" / "tasks.json").exists()
    assert instance.state_pins is None


def test_unpin_and_the_file_wins_over_the_param_until_reset(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    instance, _, _ = tasks(monkeypatch, tmp_path, "firefox, kate")
    instance.unpin(EVENT, "firefox")
    assert file_pins(tmp_path) == ["kate"]
    assert instance.pinned_ids(instance.first_use()) == ["kate"]  # the param is not used now
    instance.reset(EVENT)
    assert not (tmp_path / "tesserae-shell" / "tasks.json").exists()
    assert instance.pinned_ids(instance.first_use()) == ["firefox", "kate"]
    again, _, _ = tasks(monkeypatch, tmp_path, "firefox, kate")  # a new start reads no file
    again.load_state()
    assert again.state_pins is None


def test_a_change_survives_a_restart(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    first, _, _ = tasks(monkeypatch, tmp_path, "firefox")
    first.pin(EVENT, "kate")
    second, _, _ = tasks(monkeypatch, tmp_path, "firefox")
    second.load_state()
    assert second.pinned_ids(second.first_use()) == ["firefox", "kate"]


def test_move_puts_a_pinned_launcher_at_a_place_and_says_where(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    instance, said, _ = tasks(monkeypatch, tmp_path, "a, b, c")
    instance.move(EVENT, "c", 0)
    assert instance.state_pins == ["c", "a", "b"]
    assert said[-1] == ("C, position 1 of 3", "polite")
    instance.move(EVENT, "c", 99)  # past the end: the last place
    assert instance.state_pins == ["a", "b", "c"]
    before = list(instance.state_pins)
    instance.move(EVENT, "ghost", 0)  # not pinned
    instance.move(EVENT, "a", True)
    instance.move(EVENT, "a", "1")
    assert instance.state_pins == before


def test_alt_arrows_move_a_pinned_launcher_and_other_keys_do_not(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    instance, _, _ = tasks(monkeypatch, tmp_path, "a, b, c")

    def key(name: str, **flags: bool) -> Event:
        return Event(
            "key", "Tasks@u1", key=name,
            alt=flags.get("alt", False), ctrl=flags.get("ctrl", False),
            shift=flags.get("shift", False), meta=flags.get("meta", False),
        )  # fmt: skip

    instance.pinned_key(key("arrow_right", alt=True), "a")
    assert instance.state_pins == ["b", "a", "c"]
    instance.pinned_key(key("arrow_left", alt=True), "a")
    assert instance.state_pins == ["a", "b", "c"]
    instance.pinned_key(key("arrow_right"), "a")  # no Alt
    instance.pinned_key(key("arrow_right", alt=True, ctrl=True), "a")
    instance.pinned_key(key("home", alt=True), "a")
    assert instance.state_pins == ["a", "b", "c"]
    instance.pinned_key(key("arrow_left", alt=True), "a")  # already first: nothing
    assert instance.state_pins == ["a", "b", "c"]


def test_a_file_that_cannot_be_used_is_moved_aside_with_one_warning(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    folder = tmp_path / "tesserae-shell"
    folder.mkdir()
    bads = [
        '{"version": 1, "pins": ["ok", "rm -rf /"]}',
        "not json",
        '{"version": 2, "pins": []}',
        '{"version": 1, "pins": [5]}',
    ]
    for bad in bads:
        (folder / "tasks.json").write_text(bad)
        instance, _, logged = tasks(monkeypatch, tmp_path, "firefox")
        instance.load_state()
        assert instance.state_pins is None and len(logged) == 1 and "ignored" in logged[0]
        assert not (folder / "tasks.json").exists() and (folder / "tasks.json.bad").exists()


def test_a_failed_save_is_told_once_and_the_pins_still_show(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    blocked = tmp_path / "file"
    blocked.write_text("x")  # the data folder is a file: nothing can be written under it
    monkeypatch.setenv("XDG_DATA_HOME", str(blocked))
    instance, _, logged = tasks(monkeypatch, blocked)
    monkeypatch.setenv("XDG_DATA_HOME", str(blocked))
    instance.state_file = T.state_path()
    instance.pin(EVENT, "kate")
    instance.pin(EVENT, "dolphin")
    assert instance.state_pins == ["kate", "dolphin"]
    assert len(logged) == 1 and "could not be saved" in logged[0]


def test_a_planted_link_at_the_temporary_name_is_not_followed(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    folder = tmp_path / "tesserae-shell"
    folder.mkdir()
    target = tmp_path / "target"
    target.write_text("keep")
    (folder / "tasks.json.tmp").symlink_to(target)
    instance, _, _ = tasks(monkeypatch, tmp_path)
    instance.pin(EVENT, "kate")
    assert target.read_text() == "keep" and file_pins(tmp_path) == ["kate"]
    assert not os.path.islink(folder / "tasks.json")


def test_a_fifo_a_link_a_huge_file_or_a_deep_nesting_is_not_read(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    folder = tmp_path / "tesserae-shell"
    folder.mkdir()
    path = folder / "tasks.json"
    os.mkfifo(path)  # reading this would wait for ever
    assert T.read_state(path) == (None, "it is not a regular file")
    path.unlink()
    target = tmp_path / "real.json"
    target.write_text('{"version": 1, "pins": ["x"]}')
    path.symlink_to(target)
    assert T.read_state(path)[0] is None  # a link is not followed
    path.unlink()
    path.write_text('{"version": 1, "pins": ["' + "a" * T.STATE_MAX + '"]}')
    assert T.read_state(path) == (None, "it is too large")
    path.write_text("[" * 100000)
    assert T.read_state(path)[0] is None


def test_the_data_folder_of_ours_is_closed_to_700_and_reset_removes_the_aside_file(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    folder = tmp_path / "tesserae-shell"
    folder.mkdir()
    os.chmod(folder, 0o755)
    instance, _, _ = tasks(monkeypatch, tmp_path)
    instance.pin(EVENT, "kate")
    assert stat.S_IMODE(folder.stat().st_mode) == 0o700
    (folder / "tasks.json.bad").write_text("old")
    instance.reset(EVENT)
    assert not (folder / "tasks.json").exists() and not (folder / "tasks.json.bad").exists()
