"""The Screenshot module: the countdown, one capture at a time, a cancel, and what a portal's
answer becomes (Screenshot Module). The portal is a stub bus; the files are real."""

from __future__ import annotations

import asyncio
import concurrent.futures
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from tess_shell.modules import screenshot as S


def png(folder: Path, name: str = "shot.png") -> Path:
    path = folder / name
    path.write_bytes(b"\x89PNG-bytes")
    return path


def test_mode_and_delay_are_checked() -> None:
    assert S.mode_of("region") == "REGION"
    with pytest.raises(ValueError, match="Mode is one of"):
        S.mode_of("screen")
    assert S.delay_of(5.0) == 5
    for bad in (-1, 61, True, "3"):
        with pytest.raises(ValueError):
            S.delay_of(bad)


def test_the_folder_is_the_param_or_screenshots_in_the_pictures_folder(tmp_path: Path) -> None:
    (tmp_path / ".config").mkdir()
    (tmp_path / ".config" / "user-dirs.dirs").write_text('XDG_PICTURES_DIR="$HOME/Bilder"\n')
    env = {"HOME": str(tmp_path)}
    assert S.pictures_folder(env) == tmp_path / "Bilder"
    assert S.folder_of("", env) == tmp_path / "Bilder" / "Screenshots"
    assert S.folder_of("/data/shots", env) == Path("/data/shots")
    assert S.pictures_folder({"HOME": str(tmp_path / "none")}) == tmp_path / "none" / "Pictures"


def test_a_response_becomes_a_file_with_the_same_bytes_and_a_message(tmp_path: Path) -> None:
    source = png(tmp_path)
    folder = tmp_path / "out"
    uri = {"uri": source.as_uri()}
    message = S.message_for(0, uri, True, folder, 1_700_000_000.0)
    saved = next(folder.iterdir())
    assert saved.name.startswith("Screenshot_2023") and saved.read_bytes() == source.read_bytes()
    assert message == f"Saved {saved.name}"
    # the same second again does not overwrite
    S.message_for(0, uri, True, folder, 1_700_000_000.0)
    assert len(list(folder.iterdir())) == 2


def test_the_other_responses_have_their_own_words(tmp_path: Path) -> None:
    uri = {"uri": png(tmp_path).as_uri()}
    assert S.message_for(1, {}, True, tmp_path, 0) == ""  # the user canceled: no message
    assert S.message_for(2, {}, True, tmp_path, 0) == S.DENIED
    assert S.message_for(0, {"uri": "file:///no/such.png"}, True, tmp_path, 0) == S.UNREADABLE
    assert S.message_for(0, uri, False, tmp_path / "unused", 0) == "Screenshot taken"
    assert not (tmp_path / "unused").exists()  # Save false writes nothing
    blocked = tmp_path / "file"
    blocked.write_text("x")
    assert "not writable" in S.message_for(0, uri, True, blocked / "sub", 0)


# -- the module -----------------------------------------------------------------------------------


class Tick:
    def __init__(self, fn: Any) -> None:
        self.fn, self.live = fn, True

    def cancel(self) -> None:
        self.live = False


class StubBus:
    def __init__(self, answer: tuple[int, dict[str, Any]] | None) -> None:
        self.answer = answer  # None: the portal never answers
        self.requests: list[dict[str, Any]] = []
        self.closed: list[str] = []
        self.proxies: list[str] = []

    def proxy(self, name: str, path: str, interface: str | None = None, **_: Any) -> None:
        self.proxies.append(name)

    async def request(self, *args: Any, token: str, **kw: Any) -> tuple[int, dict[str, Any]]:
        self.requests.append({"args": args, "token": token})
        if self.answer is None:
            await asyncio.sleep(3600)
        assert self.answer is not None
        return self.answer

    async def close_request(self, name: str, token: str) -> None:
        self.closed.append(token)

    def run(self, coro: Any) -> concurrent.futures.Future[Any]:
        future: concurrent.futures.Future[Any] = concurrent.futures.Future()
        if self.answer is None and coro.__name__ == "portal":
            coro.close()  # it would wait for ever; the test settles it by hand
            self.waiting = future
            return future
        try:
            future.set_result(asyncio.run(coro))
        except Exception as exc:
            future.set_exception(exc)
        return future


class Ctx:
    def __init__(self, bus: StubBus, params: dict[str, Any]) -> None:
        self.bus = bus
        self.use = SimpleNamespace(key="Screenshot@1", params=params)
        self.uses = {"Screenshot@1": self.use}
        self.sent: dict[str, Any] = {}
        self.ticks: list[Tick] = []
        self.said: list[tuple[str, str]] = []
        self.logged: list[str] = []
        self.log = SimpleNamespace(warning=self.logged.append)
        self.dbus = SimpleNamespace(session=lambda: bus)

    def send(self, key: str, value: Any, use: Any = None) -> None:
        self.sent[key] = value

    def on_tick(self, unit: str, fn: Any) -> Tick:
        tick = Tick(fn)
        self.ticks.append(tick)
        return tick

    def call_soon(self, fn: Any) -> None:
        fn()

    def announce(self, text: str, *, politeness: str = "polite", use: Any = None) -> None:
        self.said.append((politeness, text))

    def tick(self) -> None:
        for t in [t for t in self.ticks if t.live]:
            t.fn()


def module(bus: StubBus, **params: Any) -> tuple[S.ScreenshotMixin, Ctx, Any]:
    ctx = Ctx(bus, params)
    m = S.ScreenshotMixin()
    m.ctx = ctx
    m.start()
    return m, ctx, SimpleNamespace(use="Screenshot@1")


def test_with_no_delay_one_press_makes_one_request_and_saves(tmp_path: Path) -> None:
    source = png(tmp_path)
    bus = StubBus((0, {"uri": source.as_uri()}))
    m, ctx, event = module(bus, Folder=str(tmp_path / "out"))
    m.do_capture(event)
    assert len(bus.requests) == 1 and bus.requests[0]["args"][4] == [""]
    assert ctx.sent["state"] == S.IDLE and ctx.sent["message"].startswith("Saved Screenshot_")
    assert ctx.logged == ["Copy_To_Clipboard is ignored: the engine's clipboard takes text only"]
    assert bus.proxies == [S.PORTAL]  # the portal is watched from the start


def test_a_delay_counts_down_and_calls_the_portal_once_at_zero(tmp_path: Path) -> None:
    bus = StubBus((0, {"uri": png(tmp_path).as_uri()}))
    m, ctx, event = module(bus, Delay=3, Folder=str(tmp_path / "out"))
    m.do_capture(event)
    assert (ctx.sent["state"], ctx.sent["text"], bus.requests) == (S.COUNTING, "3", [])
    ctx.tick()
    assert ctx.sent["text"] == "2" and not bus.requests
    ctx.tick()
    assert ctx.sent["text"] == "1" and not bus.requests
    ctx.tick()
    assert len(bus.requests) == 1 and ctx.sent["state"] == S.IDLE
    assert not any(t.live for t in ctx.ticks)  # idle: no tick runs


def test_a_press_while_counting_cancels_with_no_portal_call() -> None:
    bus = StubBus((0, {}))
    m, ctx, event = module(bus, Delay=5)
    m.do_capture(event)
    assert ctx.sent["tooltip"] == "Cancel screenshot"
    m.do_capture(event)  # the same press cancels
    assert (ctx.sent["state"], bus.requests) == (S.IDLE, []) and not any(t.live for t in ctx.ticks)


def test_cancel_while_waiting_closes_the_request_once_and_a_cancel_response_shows_no_message() -> (
    None
):
    bus = StubBus(None)
    m, ctx, event = module(bus)
    m.do_capture(event)
    assert ctx.sent["state"] == S.WAITING
    m.do_capture(event)  # a second press while waiting cancels
    assert bus.closed == [m.token]
    bus.waiting.set_result("")  # the portal answers code 1: the message is empty
    assert ctx.sent["state"] == S.IDLE and ctx.sent["has_message"] is False


def test_a_second_use_is_ignored_while_one_capture_runs() -> None:
    bus = StubBus(None)
    m, ctx, event = module(bus)
    other = SimpleNamespace(key="Screenshot@2", params={})
    ctx.uses["Screenshot@2"] = other
    m.do_capture(event)
    m.do_capture(SimpleNamespace(use="Screenshot@2"))
    assert m.using == "Screenshot@1" and m.state == S.WAITING


def test_both_copy_and_save_false_saves_and_warns(tmp_path: Path) -> None:
    bus = StubBus((0, {"uri": png(tmp_path).as_uri()}))
    out = tmp_path / "out"
    m, ctx, event = module(bus, Folder=str(out), Save=False, Copy_To_Clipboard=False)
    m.do_capture(event)
    assert any("both false" in line for line in ctx.logged) and len(list(out.iterdir())) == 1
