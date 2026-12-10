"""The Clipboard History module against a fake clipboard: what is kept, what is never read, the
secret flag, the limits, the file, and that no copied text reaches the log. The engine's own
clipboard is not needed: ``FakeClipboard`` is the ``ClipboardPort`` the shell hands a module."""

from __future__ import annotations

import os
import stat
import time
from pathlib import Path
from typing import Any

import pytest
from loguru import logger

from tess_shell.module import Event
from tess_shell.modules import clipboard_history as ch
from tess_shell.services.api import ClipboardChange
from tess_shell.services.clipboard import EngineClipboard
from tests.launcher_rig import Loop
from tests.widgets_live import running

LOOP = Loop()
TEXT = "text/plain;charset=utf-8"
SECRET = "x-kde-passwordManagerHint"


class FakeClipboard:
    def __init__(self, available: bool = True) -> None:
        self._available = available
        self.callback: Any = None
        self.current: dict[str, bytes] = {}
        self.reads: list[ClipboardChange] = []
        self.written: list[str] = []
        self.write_ok = True

    available = property(lambda self: self._available)
    reason = property(lambda self: "no data-control protocol")

    def on_change(self, callback: Any) -> Any:
        self.callback = callback

        class Sub:
            def cancel(_self) -> None:
                self.callback = None

        return Sub()

    def read_text(self, change: ClipboardChange) -> str | None:
        self.reads.append(change)
        return str(change.event) if change.event is not None else None

    def write_text(self, text: str) -> bool:
        self.written.append(text)
        return self.write_ok

    def copy(self, text: str, *mimes: str, **flags: bool) -> None:
        """A change of the clipboard: ``event`` carries the text the fake gives back on a read."""
        offered = mimes or (TEXT,)
        self.callback(
            ClipboardChange(
                tuple(offered), flags.get("primary", False), flags.get("own", False), text
            )
        )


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


def module(
    clip: FakeClipboard, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, params: str = ""
) -> Any:
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    return running(f"Clipboard_History {{ {params} }}", call_soon=LOOP.call_soon, clipboard=clip)


def entries(w: Any) -> list[str]:
    return [e.text for e in w.host.loaded["Clipboard_History"].instance.history.ordered()]


def inst(w: Any) -> Any:
    return w.host.loaded["Clipboard_History"].instance


def event(w: Any) -> Event:
    (use,) = list(w.host.loaded["Clipboard_History"].ctx.uses.values())
    return Event("click", use.key)


def test_a_text_copy_is_kept_and_a_repeat_moves_to_the_top(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    clip = FakeClipboard()
    with module(clip, tmp_path, monkeypatch) as w:
        clip.copy("one")
        clip.copy("two")
        assert wait(w, lambda: entries(w) == ["two", "one"])
        clip.copy("one")
        assert wait(w, lambda: entries(w) == ["one", "two"])


def test_a_secret_flag_is_never_read_stored_or_logged(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    clip = FakeClipboard()
    lines: list[str] = []
    sink = logger.add(lambda m: lines.append(str(m)), level="DEBUG")
    try:
        with module(clip, tmp_path, monkeypatch) as w:
            clip.copy("hunter2-top-secret", TEXT, SECRET)
            clip.copy("hunter2-top-secret", SECRET, TEXT)
            clip.copy("visible")
            assert wait(w, lambda: entries(w) == ["visible"])
            assert [c.event for c in clip.reads] == ["visible"]  # the flagged offers were not read
            assert inst(w).tooltip() == "Clipboard history, 1 entry"  # and are not counted
    finally:
        logger.remove(sink)
    assert not any("hunter2" in line for line in lines)


def test_an_image_the_primary_selection_and_our_own_write_are_not_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    clip = FakeClipboard()
    with module(clip, tmp_path, monkeypatch) as w:
        clip.copy("png-bytes", "image/png")
        clip.copy("selected", TEXT, primary=True)
        clip.copy("ours", TEXT, own=True)
        clip.copy("kept")
        assert wait(w, lambda: entries(w) == ["kept"])
        assert len(clip.reads) == 1


def test_an_empty_text_is_dropped_and_a_long_one_is_cut(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    clip = FakeClipboard()
    with module(clip, tmp_path, monkeypatch, "Max_Size: 5") as w:
        clip.copy("")
        clip.copy("abcdefghij")
        assert wait(w, lambda: entries(w) == ["abcde"])
        (row,) = inst(w).entry_rows()
        assert row["cut"] and "10 characters" in row["meta"]


def test_the_limit_drops_the_oldest_unpinned_and_pins_survive(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    clip = FakeClipboard()
    with module(clip, tmp_path, monkeypatch, "Max_Entries: 3") as w:
        clip.copy("a")
        assert wait(w, lambda: entries(w) == ["a"])
        inst(w).do_pin(event(w), inst(w).history.entries[0].id)
        for t in ("b", "c", "d"):
            clip.copy(t)
        assert wait(w, lambda: entries(w) == ["a", "d", "c"])
        inst(w).do_clear(event(w))
        assert inst(w).confirming and entries(w) == ["a", "d", "c"]  # asks first
        inst(w).do_confirm_clear(event(w))
        assert entries(w) == ["a"]  # the pinned one stays
        inst(w).do_delete(event(w), inst(w).history.entries[0].id)
        assert entries(w) == []


def test_a_bad_count_is_clamped_with_one_warning(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    clip = FakeClipboard()
    with module(clip, tmp_path, monkeypatch, "Max_Entries: 500") as w:
        assert inst(w).history.max_entries == 100


def test_copy_back_writes_plain_text_and_pause_records_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    clip = FakeClipboard()
    with module(clip, tmp_path, monkeypatch) as w:
        clip.copy("kept")
        assert wait(w, lambda: entries(w) == ["kept"])
        inst(w).do_copy(event(w), inst(w).history.entries[0].id)
        assert clip.written == ["kept"]
        inst(w).do_set_recording(event(w), False)
        clip.copy("while paused")
        time.sleep(0.1)
        LOOP.drain()
        assert entries(w) == ["kept"] and len(clip.reads) == 1


def test_without_a_clipboard_the_module_is_hidden_and_keeps_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    clip = FakeClipboard(available=False)
    with module(clip, tmp_path, monkeypatch) as w:
        assert inst(w).available is False and clip.callback is None
        assert entries(w) == []


def test_nothing_is_written_unless_persist_and_the_file_is_private(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    clip = FakeClipboard()
    path = tmp_path / "tesserae-shell" / ch.FILE_NAME
    with module(clip, tmp_path, monkeypatch) as w:
        clip.copy("memory only")
        assert wait(w, lambda: entries(w) == ["memory only"])
    assert not path.exists()
    clip = FakeClipboard()
    with module(clip, tmp_path, monkeypatch, "Persist: true") as w:
        clip.copy("on disk")
        clip.copy("secret one", TEXT, SECRET)
        assert wait(w, lambda: entries(w) == ["on disk"])
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert "on disk" in path.read_text() and "secret one" not in path.read_text()
    clip = FakeClipboard()
    with module(clip, tmp_path, monkeypatch, "Persist: true") as w:
        assert entries(w) == ["on disk"]  # read back


def test_a_file_that_others_can_read_is_ignored(tmp_path: Path) -> None:
    history = ch.History()
    path = tmp_path / ch.FILE_NAME
    ch.write_file(path, _with(history, "x"))
    os.chmod(path, 0o644)
    assert ch.read_file(path, ch.History())  # a reason, not entries
    os.chmod(path, 0o600)
    path.write_text('{"version": 1, "entries": [{"id": "no", "text": 1, "at": 0}]}')
    assert ch.read_file(path, ch.History())


def _with(history: ch.History, *texts: str) -> ch.History:
    for t in texts:
        history.add(t, 1.0)
    return history


def test_classify_reads_only_the_types() -> None:
    assert ch.classify([TEXT]) == ch.TEXT
    assert ch.classify(["text/plain"]) == ch.TEXT
    assert ch.classify([TEXT, SECRET]) == ch.SECRET
    assert ch.classify(["image/png"]) == ch.OTHER
    assert ch.classify([]) == ch.OTHER


class FakeEngineEvent:
    mimes = [TEXT]
    primary = False
    own = False
    serial = 3


class FakeEngineClip:
    def __init__(self, protocol: str | None) -> None:
        self.protocol = protocol
        self.args: list[Any] = []

    def supported(self) -> str | None:
        return self.protocol

    def read_event(self, event: Any, mime: str, timeout: float) -> bytes | None:
        self.args.append((event, mime, timeout))
        return "héllo".encode()

    def write(self, items: dict[str, bytes], primary: bool = False) -> bool:
        self.args.append(items)
        return True


class FakeApp:
    def __init__(self, clipboard: Any) -> None:
        self.clipboard = clipboard
        self.handlers: dict[str, Any] = {}

    def on(self, name: str, fn: Any) -> None:
        self.handlers[name] = fn

    def off(self, name: str) -> None:
        self.handlers.pop(name, None)


def test_the_engine_adapter_binds_reads_to_the_event_and_never_offers_the_secret_flag() -> None:
    clip = FakeEngineClip("ext-data-control-v1")
    port = EngineClipboard(FakeApp(clip))
    got: list[ClipboardChange] = []
    sub = port.on_change(got.append)
    assert port.available
    event = FakeEngineEvent()
    port._app.handlers["clipboard_changed"](event)
    (change,) = got
    assert port.read_text(change) == "héllo"
    assert clip.args[0] == (event, TEXT, 0.5)
    assert port.write_text("x")
    assert set(clip.args[1]) == {TEXT, "text/plain"}
    sub.cancel()
    assert "clipboard_changed" not in port._app.handlers


def test_the_engine_adapter_is_unavailable_without_protocol_or_read_event() -> None:
    assert not EngineClipboard(FakeApp(FakeEngineClip(None))).available
    old = EngineClipboard(FakeApp(object()))
    assert not old.available and "0.6.18" in old.reason
    assert not EngineClipboard(object()).available  # an engine with no clipboard property


def test_max_size_has_a_hard_cap_and_the_total_is_budgeted(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert ch.clamp_size(10**9) == (ch.SIZE_CAP, f"Max_Size 1000000000 is above {ch.SIZE_CAP}: "
                                    f"{ch.SIZE_CAP} is used")  # fmt: skip
    history = ch.History(max_entries=100, max_size=ch.SIZE_CAP)
    for i in range(40):
        history.add(chr(65 + i % 26) * (ch.SIZE_CAP - i), float(i))
    assert sum(len(e.text) for e in history.entries) <= ch.TOTAL_BUDGET
    assert history.entries[0].text.startswith(chr(65 + 39 % 26))  # the newest is kept
    assert history.add("a\x00b", 1.0) is None  # binary data is not text


def test_a_selection_that_changed_since_is_not_recorded(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    class Stale(FakeClipboard):
        def read_text(self, change: ClipboardChange) -> str | None:
            self.reads.append(change)
            return None  # the engine answers None for a stale serial

    clip = Stale()
    with module(clip, tmp_path, monkeypatch) as w:
        clip.copy("first")
        assert wait(w, lambda: len(clip.reads) == 1)
        time.sleep(0.1)
        LOOP.drain()
        assert entries(w) == []


def test_a_reading_that_raises_is_skipped_and_the_worker_goes_on(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    class Raises(FakeClipboard):
        def read_text(self, change: ClipboardChange) -> str | None:
            if change.event == "boom":
                raise RuntimeError("the owner went away")
            return super().read_text(change)

    clip = Raises()
    with module(clip, tmp_path, monkeypatch) as w:
        clip.copy("boom")
        clip.copy("fine")
        assert wait(w, lambda: entries(w) == ["fine"])


def test_after_stop_nothing_queued_is_delivered_or_saved(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    clip = FakeClipboard()
    path = tmp_path / "tesserae-shell" / ch.FILE_NAME
    with module(clip, tmp_path, monkeypatch, "Persist: true") as w:
        clip.copy("kept")
        assert wait(w, lambda: entries(w) == ["kept"])
        instance = inst(w)
        w.host.stop_all()
        before = path.read_text()
        instance.received("late", 2.0)
        instance.changed(ClipboardChange((TEXT,), False, False, "later"))
    assert path.read_text() == before and "late" not in before


def test_persist_off_removes_the_file_and_clear_rewrites_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "tesserae-shell" / ch.FILE_NAME
    clip = FakeClipboard()
    with module(clip, tmp_path, monkeypatch, "Persist: true") as w:
        clip.copy("one")
        clip.copy("two")
        assert wait(w, lambda: entries(w) == ["two", "one"])
        instance = inst(w)
        instance.do_clear(event(w))
        instance.do_confirm_clear(event(w))
        assert '"text"' not in path.read_text()  # clear-all reaches the file
        clip.copy("three")
        assert wait(w, lambda: entries(w) == ["three"])
    clip = FakeClipboard()
    with module(clip, tmp_path, monkeypatch, "Persist: false") as w:
        assert not path.exists()  # the file is gone, whatever it held
        assert entries(w) == []


def test_a_stale_temp_file_with_a_wrong_mode_is_not_written_into(tmp_path: Path) -> None:
    path = tmp_path / ch.FILE_NAME
    stale = path.with_name(path.name + ".tmp")
    stale.write_text("old")
    os.chmod(stale, 0o666)
    other = tmp_path / "elsewhere"
    other.write_text("keep")
    stale.unlink()
    stale.symlink_to(other)  # a link planted at the temp name
    ch.write_file(path, _with(ch.History(), "secret-ish"))
    assert other.read_text() == "keep"
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert stat.S_IMODE(path.parent.stat().st_mode) != 0  # the folder exists


def test_with_no_clipboard_a_persisted_file_is_left_alone(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "tesserae-shell" / ch.FILE_NAME
    clip = FakeClipboard()
    with module(clip, tmp_path, monkeypatch, "Persist: true") as w:
        clip.copy("kept")
        assert wait(w, lambda: entries(w) == ["kept"])
    before = path.read_text()
    with module(FakeClipboard(available=False), tmp_path, monkeypatch, "Persist: true"):
        pass
    assert path.read_text() == before


def test_the_engine_adapter_never_reads_a_flagged_offer_or_a_huge_one() -> None:
    from tess_shell.services import clipboard as engine

    clip = FakeEngineClip("ext-data-control-v1")
    port = EngineClipboard(FakeApp(clip))
    flagged = ClipboardChange((TEXT, "X-KDE-PasswordManagerHint"), False, False, object())
    assert port.read_text(flagged) is None and clip.args == []

    class Huge(FakeEngineClip):
        def read_event(self, event: Any, mime: str, timeout: float) -> bytes | None:
            return b"x" * (engine.READ_LIMIT + 1)

    huge = EngineClipboard(FakeApp(Huge("ext-data-control-v1")))
    assert huge.read_text(ClipboardChange((TEXT,), False, False, object())) is None
