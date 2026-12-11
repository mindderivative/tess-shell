"""The Audio Mixer module (Audio Mixer Module) on a stub context over the real mixer layer of the
sound service and the in-process fake PulseAudio server (the real sound server is never touched)."""

from __future__ import annotations

import threading
import time
from collections.abc import Iterator
from types import SimpleNamespace
from typing import Any

import pytest

from tess_shell.module import Event
from tess_shell.modules import audio_mixer as M
from tess_shell.services import audio as audio_module
from tess_shell.services.audio import AudioService
from tess_shell.services.bus import ServiceThread
from tests.fake_dbus import wait_for
from tests.fake_pulse import FakePulse


def test_step_is_checked() -> None:
    M.check_params({"Step": 5})
    for bad in ({"Step": 0}, {"Step": 26}, {"Step": True}):
        with pytest.raises(ValueError):
            M.check_params(bad)


class Ctx:
    def __init__(self, audio: Any, params: dict[str, Any]) -> None:
        self.audio = audio
        self.use = SimpleNamespace(key="Mixer@1", params=params)
        self.uses = {"Mixer@1": self.use}
        self.sent: dict[str, Any] = {}
        self.said: list[tuple[str, str]] = []
        self.logged: list[str] = []
        self.popup_open = False
        self.popup_data: dict[str, Any] = {}
        self.log = SimpleNamespace(
            debug=self.logged.append, warning=self.logged.append, error=self.logged.append
        )
        self.queue: list[Any] = []
        self.lock = threading.Lock()

    def send(self, key: str, value: Any, use: Any = None) -> None:
        self.sent[key] = value

    def call_soon(self, fn: Any) -> None:
        with self.lock:
            self.queue.append(fn)

    def drain(self) -> None:
        with self.lock:
            todo, self.queue = self.queue, []
        for fn in todo:
            fn()

    def is_popup_open(self, name: str) -> bool:
        return self.popup_open

    def popup(self, name: str, data: Any = None, use: Any = None) -> None:
        self.popup_open = not self.popup_open
        self.popup_data = dict(data or {})

    def update_popup(self, name: str, data: Any) -> bool:
        self.popup_data = dict(data)
        return True

    def announce(self, text: str, *, politeness: str = "polite", use: Any = None) -> None:
        self.said.append((text, politeness))


class Mixer(M.AudioMixerMixin):
    pass


class World:
    def __init__(self, fake: FakePulse, **params: Any) -> None:
        self.fake = fake
        self.thread = ServiceThread()
        self.thread.start()
        self.audio = AudioService(self.thread, fake.socket, env={})
        self.helper = self.audio.for_module("Mixer")
        self.ctx = Ctx(self.helper, params)
        self.m = Mixer()
        self.m.ctx = self.ctx
        self.event = Event("click", "Mixer@1")
        self.m.start()

    def until(self, predicate: Any, timeout: float = 4.0) -> bool:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            self.ctx.drain()
            if predicate():
                return True
            time.sleep(0.02)
        return False

    def close(self) -> None:
        self.m.stop()
        self.helper.close()
        self.thread.stop()


@pytest.fixture(autouse=True)
def quick(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(audio_module, "SHORT_SESSION", 0.0)


def make(fake_pulse: FakePulse, **params: Any) -> World:
    fake_pulse.add_sink("pci", "Mainboard", percent=45, default=True)
    fake_pulse.add_sink("usb", "Razer", percent=80)
    fake_pulse.add_source("mic", "Microphone")
    fake_pulse.add_stream("Firefox", "pci", media="Secret page title", percent=60)
    fake_pulse.add_stream("mpv", "usb")
    fake_pulse.start()
    w = World(fake_pulse, **params)
    assert w.until(lambda: w.ctx.sent.get("ready") is True)
    return w


@pytest.fixture
def world(fake_pulse: FakePulse) -> Iterator[World]:
    w = make(fake_pulse)
    yield w
    w.close()


def open_mixer(w: World) -> None:
    w.m.do_open(w.event)
    assert w.until(lambda: len(w.ctx.popup_data.get("streams", [])) == 2 and w.m.mixer is not None)
    w.ctx.drain()


def test_nothing_is_followed_until_the_popup_opens_and_the_button_shows_the_output(
    world: World,
) -> None:
    assert world.m.mixer_sub is None and world.m.mixer is None
    open_mixer(world)
    assert world.m.mixer_sub is not None
    data = world.ctx.popup_data
    assert data["header"] == "Mainboard" and data["output_volume"] == 45
    assert [(s["name"], s["volume"]) for s in data["streams"]] == [("Firefox", 60), ("mpv", 100)]
    assert data["inputs"][0]["name"] == "Microphone" and data["inputs"][0]["default"] is True


def test_a_stream_title_is_shown_only_with_show_media_and_never_logged(
    fake_pulse: FakePulse,
) -> None:
    w = make(fake_pulse)
    try:
        open_mixer(w)
        assert [s["media"] for s in w.ctx.popup_data["streams"]] == ["", ""]
        assert "Secret page title" not in "\n".join(w.ctx.logged)
    finally:
        w.close()


def test_show_media_adds_the_title(fake_pulse: FakePulse) -> None:
    w = make(fake_pulse, Show_Media=True)
    try:
        open_mixer(w)
        assert w.ctx.popup_data["streams"][0]["media"] == "Secret page title"
        assert w.ctx.popup_data["streams"][0]["has_media"] is True
    finally:
        w.close()


def test_a_slider_sets_the_stream_and_the_row_follows_the_servers_event(world: World) -> None:
    open_mixer(world)
    stream = world.ctx.popup_data["streams"][0]["id"]
    world.m.do_set_stream_volume(world.event, stream, 25, True)
    assert world.until(lambda: world.ctx.popup_data["streams"][0]["volume"] == 25)
    world.m.do_toggle_stream_mute(world.event, stream)
    assert world.until(lambda: world.ctx.popup_data["streams"][0]["muted"] is True)
    assert world.ctx.popup_data["streams"][0]["mute_label"].startswith("Unmute")


def test_a_move_goes_to_a_listed_output_and_leaves_the_default_alone(world: World) -> None:
    open_mixer(world)
    stream = world.ctx.popup_data["streams"][0]["id"]
    world.m.do_show_move(world.event, stream)
    assert world.ctx.popup_data["streams"][0]["moving"] is True
    names = [o["name"] for o in world.ctx.popup_data["streams"][0]["outputs"]]
    assert names == ["pci", "usb"]
    world.m.do_move_stream(world.event, stream, "nowhere")  # not listed: nothing
    world.m.do_move_stream(world.event, stream, "usb")
    assert world.until(
        lambda: (
            [o["current"] for o in world.ctx.popup_data["streams"][0]["outputs"]] == [False, True]
        )
    )
    assert (
        world.fake.default_sink == "pci" and world.ctx.popup_data["streams"][0]["moving"] is False
    )


def test_only_listed_ids_and_finite_numbers_are_sent(world: World) -> None:
    open_mixer(world)
    sent = len(world.fake.commands)
    for call in (
        lambda: world.m.do_set_stream_volume(world.event, 99999, 10, True),
        lambda: world.m.do_set_stream_volume(world.event, True, 10, True),
        lambda: world.m.do_set_stream_volume(
            world.event, world.m.mixer.streams[0].id, float("nan"), True
        ),
        lambda: world.m.do_toggle_stream_mute(world.event, 99999),
        lambda: world.m.do_set_input_volume(world.event, 99999, 10, True),
        lambda: world.m.do_set_default_input(world.event, 99999),
        lambda: world.m.do_move_stream(world.event, 99999, "usb"),
    ):
        call()
    time.sleep(0.3)
    assert len(world.fake.commands) == sent


def test_a_drag_sets_at_most_every_50_ms_and_the_release_always(world: World) -> None:
    open_mixer(world)
    stream = world.m.mixer.streams[0].id
    now = [10.0]
    world.m.clock = lambda: now[0]
    for n in (50, 51, 52, 53):
        world.m.do_set_stream_volume(world.event, stream, n, False)
        now[0] += 0.01
    world.m.do_set_stream_volume(world.event, stream, 70, True)
    assert wait_for(
        lambda: len([c for c in world.fake.commands if c[0] == "set_stream_volume"]) == 2
    )


def test_inputs_volume_mute_and_default(world: World) -> None:
    open_mixer(world)
    mic = world.ctx.popup_data["inputs"][0]["id"]
    world.m.do_set_input_volume(world.event, mic, 30, True)
    assert world.until(lambda: world.ctx.popup_data["inputs"][0]["volume"] == 30)
    world.m.do_toggle_input_mute(world.event, mic)
    assert world.until(lambda: world.ctx.popup_data["inputs"][0]["muted"] is True)


def test_closing_the_popup_ends_the_stream_subscription_and_keeps_nothing(world: World) -> None:
    open_mixer(world)
    world.m.do_close(world.event)
    assert world.m.mixer_sub is None and world.m.mixer is None
    assert wait_for(lambda: not world.audio._mixer_subs and world.audio._streams == [])


def test_show_count_follows_the_streams_with_the_popup_closed(fake_pulse: FakePulse) -> None:
    w = make(fake_pulse, Show_Count=True)
    try:
        assert w.until(lambda: w.ctx.sent.get("badge") == "2")
        assert w.ctx.sent["tooltip"] == "Audio mixer, 2 playing"
        fake_pulse.add_stream("Third", "pci")
        assert w.until(lambda: w.ctx.sent.get("badge") == "3")
    finally:
        w.close()


def test_a_failed_set_is_said_assertively(world: World) -> None:
    open_mixer(world)
    stream = world.m.mixer.streams[0].id
    world.fake.remove_stream(stream)  # it ends just before the set
    world.m.do_set_stream_volume(world.event, stream, 10, True)
    assert world.until(lambda: ("Could not change the sound", "assertive") in world.ctx.said)


def test_a_late_event_after_the_subscription_ended_keeps_nothing(world: World) -> None:
    open_mixer(world)
    state = world.m.mixer
    world.m.do_close(world.event)
    assert world.m.mixer is None
    world.m.mixer_changed(state)  # an event that was already queued
    assert world.m.mixer is None and world.m.mixer_sub is None


def test_long_names_are_cut_and_the_slider_step_is_the_param(fake_pulse: FakePulse) -> None:
    fake_pulse.add_sink("pci", "Mainboard", default=True)
    fake_pulse.add_stream("A" * 500, "pci", media="T" * 500)
    fake_pulse.start()
    w = World(fake_pulse, Show_Media=True, Step=10)
    try:
        assert w.until(lambda: w.ctx.sent.get("ready") is True)
        open_mixer_one(w)
        row = w.ctx.popup_data["streams"][0]
        assert len(row["name"]) == M.MAX_TEXT and len(row["media"]) == M.MAX_TEXT
        assert w.ctx.popup_data["step"] == 10
    finally:
        w.close()


def open_mixer_one(w: World) -> None:
    w.m.do_open(w.event)
    assert w.until(lambda: len(w.ctx.popup_data.get("streams", [])) == 1)


def test_a_failed_set_logs_only_the_kind_of_failure(world: World) -> None:
    open_mixer(world)
    stream = world.m.mixer.streams[0]
    world.fake.remove_stream(stream.id)
    world.m.do_set_stream_volume(world.event, stream.id, 10, True)
    assert world.until(lambda: ("Could not change the sound", "assertive") in world.ctx.said)
    assert not any(stream.name in line for line in world.ctx.logged)
    assert any("a set failed (PulseError)" in line for line in world.ctx.logged)
