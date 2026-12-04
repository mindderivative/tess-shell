"""The Notes module: the file (read, atomic write, nothing lost), the autosave timer and the status,
and the Popup with its editor on a headless Bar. The data folder is the test's own."""

from __future__ import annotations

import importlib.util
import time
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from tess_shell.module import Event
from tests.launcher_rig import Loop
from tests.widgets_live import SHIPPED, running


def load() -> ModuleType:
    path = SHIPPED / "Notes" / "Notes_Module.py"
    spec = importlib.util.spec_from_file_location("shipped_notes", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


N = load()


def test_the_note_is_one_file_in_the_data_folder(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    assert N.notes_path() == tmp_path / "tesserae-shell" / "notes.txt"
    assert N.read_notes(N.notes_path()) == ""  # no file yet: an empty note
    N.write_notes(N.notes_path(), "first\nsecond é")
    assert N.read_notes(N.notes_path()) == "first\nsecond é"
    N.write_notes(N.notes_path(), "replaced")
    assert N.read_notes(N.notes_path()) == "replaced"
    assert [p.name for p in N.notes_path().parent.iterdir()] == ["notes.txt"]  # no temp file left


LOOP = Loop()


def wait(w: Any, predicate: Any, seconds: float = 5.0) -> bool:
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        LOOP.drain()
        w.flush()
        w.advance(16)
        if predicate():
            return True
        time.sleep(0.01)
    return False


def notes(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, params: str = "") -> Any:
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    return running(f"Notes {{ {params} }}", call_soon=LOOP.call_soon)


def test_a_change_is_saved_after_the_autosave_time_and_the_status_follows(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    with notes(monkeypatch, tmp_path, "Autosave_Ms: 100") as w:
        inst = w.host.loaded["Notes"].instance
        (use,) = list(w.host.loaded["Notes"].ctx.uses.values())
        inst.edit(Event("changed", use.key), "hello")
        assert inst.status == "Saving" and not N.notes_path().exists()
        assert wait(w, lambda: inst.status == "Saved"), inst.status
        assert N.read_notes(N.notes_path()) == "hello"
        inst.edit(Event("changed", use.key), "hello again")
        inst.edit(Event("changed", use.key), "hello again!")  # one write for a burst
        assert wait(w, lambda: N.read_notes(N.notes_path()) == "hello again!")
        w.host.stop_all()


def test_a_change_not_yet_saved_is_written_when_the_module_stops(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    with notes(monkeypatch, tmp_path, "Autosave_Ms: 60000") as w:
        inst = w.host.loaded["Notes"].instance
        (use,) = list(w.host.loaded["Notes"].ctx.uses.values())
        inst.edit(Event("changed", use.key), "typed a moment ago")
        assert not N.notes_path().exists()
        w.host.stop_all()
    assert N.read_notes(N.notes_path()) == "typed a moment ago"


def test_the_note_is_read_at_start_and_a_failed_write_says_not_saved(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    N.write_notes(tmp_path / "tesserae-shell" / "notes.txt", "kept from before")
    with notes(monkeypatch, tmp_path, "Autosave_Ms: 50") as w:
        inst = w.host.loaded["Notes"].instance
        (use,) = list(w.host.loaded["Notes"].ctx.uses.values())
        assert inst.text == "kept from before" and inst.data()["text"] == "kept from before"
        (tmp_path / "tesserae-shell" / "notes.txt").unlink()
        (tmp_path / "tesserae-shell").rmdir()
        (tmp_path / "tesserae-shell").write_text("a file where the folder should be")
        inst.edit(Event("changed", use.key), "cannot be written")
        assert wait(w, lambda: inst.status == "Not saved"), inst.status
        assert inst.text == "cannot be written"  # the text stays
        w.host.stop_all()


def test_the_popup_opens_with_the_editor_the_text_and_the_status(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    N.write_notes(tmp_path / "tesserae-shell" / "notes.txt", "remember the milk")
    with notes(
        monkeypatch, tmp_path, 'Title: "My notes", Placeholder: "Type here", Max_Length: 500'
    ) as w:
        inst = w.host.loaded["Notes"].instance
        data = inst.data()
        assert data == {
            "title": "My notes",
            "placeholder": "Type here",
            "max_length": 500,
            "text": "remember the milk",
            "status": "Saved",
        }
        w.host.stop_all()


def test_the_button_opens_the_shipped_popup_with_the_note_and_the_status(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    N.write_notes(tmp_path / "tesserae-shell" / "notes.txt", "remember the milk")
    with notes(monkeypatch, tmp_path) as w:
        assert w.manager.popups.current is None
        (button,) = [n for k, n in w.view.nodes.items() if k.endswith("Open/Root")][:1]
        w.window.simulate("click", node=button)
        LOOP.drain()
        op = w.manager.popups.current
        assert op is not None and op.plan.popup.name == "Notes_Popup", w.log()[-1500:]
        texts = [str(n.get("text")) for n in op.view.nodes.values() if n.get("kind") == "text"]
        assert "Saved" in texts
        fields = [n for n in op.view.nodes.values() if n.get("kind") == "text_input"]
        assert [f.get("text") for f in fields] == ["remember the milk"]
        assert [n.get("role") for k, n in op.view.nodes.items() if k.endswith("/Root")][:1] == [
            "dialog"
        ]
        assert not [x for x in w.warnings() if "Notes" in x], w.warnings()
        w.host.stop_all()
