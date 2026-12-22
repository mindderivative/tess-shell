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
        log=SimpleNamespace(warning=logged.append, debug=lambda text: None),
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


# -- Reorderable (Reorderable Adoption): a drop, the same move by the keys and the menu --------


def launchers(instance: Any, *ids: str) -> None:
    """The pinned launchers the row shows (``refresh`` is stubbed here)."""
    instance.launchers["Tasks@u1"] = list(ids)


def test_a_drop_puts_the_launchers_in_the_new_order_and_says_where_it_went(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    instance, said, _ = tasks(monkeypatch, tmp_path, "a, b, c")
    launchers(instance, "a", "b", "c")
    instance.reorder(EVENT, 0, 2)
    assert file_pins(tmp_path) == ["b", "c", "a"]
    assert said == [("A, position 3 of 3", "polite")]
    launchers(instance, "b", "c", "a")  # the row after the refresh the module sent
    instance.reorder(EVENT, 2, 1)
    assert file_pins(tmp_path) == ["b", "a", "c"]
    assert said[-1] == ("A, position 2 of 3", "polite")


def test_a_drop_and_the_keys_and_the_menu_save_the_same_order(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    dropped, _, _ = tasks(monkeypatch, tmp_path / "drop", "a, b, c")
    launchers(dropped, "a", "b", "c")
    dropped.reorder(EVENT, 1, 0)
    keyed, _, _ = tasks(monkeypatch, tmp_path / "keys", "a, b, c")
    keyed.pinned_key(
        Event("key", "Tasks@u1", key="arrow_left", alt=True, ctrl=False, shift=False, meta=False),
        "b",
    )
    moved, _, _ = tasks(monkeypatch, tmp_path / "menu", "a, b, c")
    moved.move(EVENT, "b", 0)
    assert dropped.state_pins == keyed.state_pins == moved.state_pins == ["b", "a", "c"]


def test_a_drop_keeps_a_pinned_application_that_has_a_window_where_it_was(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    instance, _, _ = tasks(monkeypatch, tmp_path, "a, w, b, c")
    launchers(instance, "a", "b", "c")  # "w" has a window: it is not in the row
    instance.reorder(EVENT, 2, 0)
    assert instance.state_pins == ["c", "w", "a", "b"]


@pytest.mark.parametrize(
    ("source", "target"),
    [(0, 0), (-1, 1), (1, 3), (3, 0), (True, 2), ("0", 1), (None, 1), (1.0, 2)],
)
def test_a_stale_or_odd_index_changes_nothing(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, source: Any, target: Any
) -> None:
    instance, said, _ = tasks(monkeypatch, tmp_path, "a, b, c")
    launchers(instance, "a", "b", "c")
    instance.reorder(EVENT, source, target)
    assert instance.state_pins is None and said == []
    assert not (tmp_path / "tesserae-shell" / "tasks.json").exists()


def test_a_row_that_is_not_the_pinned_list_changes_nothing(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    instance, said, _ = tasks(monkeypatch, tmp_path, "a, b, c")
    launchers(instance, "b", "a")  # the pins changed since the row was shown
    instance.reorder(EVENT, 0, 1)
    assert instance.state_pins is None and said == []


def test_allow_reorder_false_turns_off_the_drop_the_keys_and_the_menu_entries(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    instance, _, _ = tasks(monkeypatch, tmp_path, "a, b, c")
    instance.ctx.uses["Tasks@u1"].params["allow_reorder"] = False
    launchers(instance, "a", "b", "c")
    instance.reorder(EVENT, 0, 1)
    instance.pinned_key(
        Event("key", "Tasks@u1", key="arrow_right", alt=True, ctrl=False, shift=False, meta=False),
        "a",
    )
    assert instance.state_pins is None
    use = instance.ctx.uses["Tasks@u1"]
    assert not {"move_left", "move_right"} & {i["id"] for i in instance.menu_items(use, "b", True)}


def test_the_menu_of_a_pinned_launcher_has_move_left_and_right_where_it_can_move(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    instance, _, _ = tasks(monkeypatch, tmp_path, "a, b, c")
    use = instance.ctx.uses["Tasks@u1"]

    def ids(entry: str) -> list[str]:
        return [i["id"] for i in instance.menu_items(use, entry, True) if i["id"][:5] == "move_"]

    assert ids("a") == ["move_right"]
    assert ids("b") == ["move_left", "move_right"]
    assert ids("c") == ["move_left"]
    names = {i["id"]: i["name"] for i in instance.menu_items(use, "b", True)}
    assert (names["move_left"], names["move_right"]) == ("Move left", "Move right")
