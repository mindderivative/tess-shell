"""The mixer part of the sound service (Audio Mixer Module) against the in-process fake PulseAudio:
the streams and inputs as a state, the events followed only while a mixer subscription exists, the
setters that send only ids the state listed, and nothing of the streams kept afterwards."""

from __future__ import annotations

import os
import threading
import time
from collections.abc import Iterator
from typing import Any

import pytest

from tess_shell.services import audio as audio_module
from tess_shell.services.api import AudioError, MixerState
from tess_shell.services.audio import AudioService
from tess_shell.services.bus import ServiceThread
from tess_shell.services.pulse_native import NORM, PulseClient, parse_streams
from tests.fake_dbus import wait_for
from tests.fake_pulse import FakePulse


class Seen:
    def __init__(self) -> None:
        self.states: list[MixerState | None] = []
        self.lock = threading.Lock()

    def __call__(self, state: MixerState | None) -> None:
        with self.lock:
            self.states.append(state)

    @property
    def last(self) -> Any:
        with self.lock:
            return self.states[-1] if self.states else "none-yet"


class Rig:
    def __init__(self, fake: FakePulse) -> None:
        self.fake = fake
        self.thread = ServiceThread()
        self.thread.start()
        self.audio = AudioService(self.thread, fake.socket, env={})
        self.helper = self.audio.for_module("Mixer")
        self.seen = Seen()
        self.sub = self.helper.on_mixer_changed(self.seen)

    def until(self, predicate: Any, timeout: float = 3.0) -> bool:
        return wait_for(
            lambda: isinstance(self.seen.last, MixerState) and predicate(self.seen.last), timeout
        )

    def close(self) -> None:
        self.helper.close()
        self.thread.stop()


@pytest.fixture(autouse=True)
def quick(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(audio_module, "SHORT_SESSION", 0.0)


@pytest.fixture
def rig(fake_pulse: FakePulse) -> Iterator[Rig]:
    fake_pulse.add_sink("pci", "Mainboard", percent=45, default=True)
    fake_pulse.add_sink("usb", "Razer", percent=80)
    fake_pulse.add_source("mic", "Microphone")
    fake_pulse.add_source("cam", "Webcam", muted=True)
    fake_pulse.add_stream(
        "Firefox", "pci", media="A private page title", icon="firefox", percent=60
    )
    fake_pulse.add_stream("mpv", "usb", percent=100)
    fake_pulse.start()
    r = Rig(fake_pulse)
    assert r.until(lambda s: len(s.streams) == 2)
    yield r
    r.close()


def test_the_state_lists_streams_in_index_order_with_the_inputs_and_outputs(rig: Rig) -> None:
    state = rig.seen.last
    assert [(s.name, s.volume, s.muted, s.output) for s in state.streams] == [
        ("Firefox", 60, False, "pci"),
        ("mpv", 100, False, "usb"),
    ]
    assert state.streams[0].media == "A private page title" and state.streams[0].icon == "firefox"
    assert [(i.name, i.volume, i.muted, i.default) for i in state.inputs] == [
        ("Microphone", 100, False, True),
        ("Webcam", 100, True, False),
    ]  # the sinks' monitors are not inputs
    assert [o.name for o in state.outputs] == ["pci", "usb"] and state.default_output == "pci"


def test_the_shells_own_streams_are_left_out_and_a_nameless_one_is_unnamed(rig: Rig) -> None:
    rig.fake.add_stream("tesserae-shell", "pci", pid=os.getpid())
    stream = rig.fake.add_stream("", "pci")
    stream.props.pop("application.name")
    assert rig.until(lambda s: len(s.streams) == 3)
    assert [s.name for s in rig.seen.last.streams][-1] == "Unnamed stream"
    assert "tesserae-shell" not in [s.name for s in rig.seen.last.streams]


def test_events_of_streams_update_the_state_and_a_removed_stream_goes(rig: Rig) -> None:
    first = rig.seen.last.streams[0].id
    rig.fake.set_stream_volume(first, 30)
    assert rig.until(lambda s: s.streams[0].volume == 30)
    new = rig.fake.add_stream("Spotify", "pci")
    assert rig.until(lambda s: [x.name for x in s.streams][-1] == "Spotify")
    rig.fake.remove_stream(new.index)
    assert rig.until(lambda s: len(s.streams) == 2)


def test_the_setters_send_what_the_state_listed_and_the_state_follows_the_event(rig: Rig) -> None:
    stream = rig.seen.last.streams[0]
    mic = rig.seen.last.inputs[0]
    rig.helper.set_stream_volume(stream.id, 25).result(3)
    assert rig.until(lambda s: s.streams[0].volume == 25)
    assert rig.fake.commands[-1] == ("set_stream_volume", (stream.id, [round(0.25 * NORM)] * 2))
    rig.helper.set_stream_muted(stream.id, True).result(3)
    assert rig.until(lambda s: s.streams[0].muted)
    rig.helper.move_stream(stream.id, "usb").result(3)
    assert rig.until(lambda s: s.streams[0].output == "usb")
    assert rig.fake.default_sink == "pci"  # a move does not change the default output
    rig.helper.set_input_volume(mic.id, 40).result(3)
    assert rig.until(lambda s: s.inputs[0].volume == 40)
    rig.helper.set_input_muted(mic.id, True).result(3)
    assert rig.until(lambda s: s.inputs[0].muted)
    webcam = rig.seen.last.inputs[1]
    rig.helper.set_default_input(webcam.id).result(3)
    assert rig.until(lambda s: s.inputs[1].default and not s.inputs[0].default)


def test_an_id_the_state_did_not_list_is_never_sent(rig: Rig) -> None:
    monitor = next(s.index for s in rig.fake.sources if s.name.endswith(".monitor"))
    sent = len(rig.fake.commands)
    for call in (
        lambda: rig.helper.set_stream_volume(99999, 10),
        lambda: rig.helper.set_stream_muted(99999, True),
        lambda: rig.helper.move_stream(99999, "usb"),
        lambda: rig.helper.move_stream(rig.seen.last.streams[0].id, "nowhere"),
        lambda: rig.helper.set_input_volume(monitor, 10),  # a monitor is not an input
        lambda: rig.helper.set_default_input(99999),
    ):
        with pytest.raises(AudioError):
            call().result(3)
    assert len(rig.fake.commands) == sent


def test_a_stream_whose_volume_is_not_writable_is_refused(rig: Rig) -> None:
    locked = rig.fake.add_stream("locked", "pci", writable=False)
    assert rig.until(lambda s: len(s.streams) == 3)
    with pytest.raises(AudioError, match="cannot be changed"):
        rig.helper.set_stream_volume(locked.index, 10).result(3)


def test_stream_events_are_followed_only_while_a_mixer_subscription_exists(
    fake_pulse: FakePulse,
) -> None:
    fake_pulse.add_sink("pci", "Mainboard", default=True)
    fake_pulse.add_stream("Firefox", "pci")
    fake_pulse.start()
    thread = ServiceThread()
    thread.start()
    try:
        audio = AudioService(thread, fake_pulse.socket, env={})
        helper = audio.for_module("Plain")
        helper.on_changed(lambda state: None)
        assert wait_for(lambda: audio.available)
        reads = audio.reads
        fake_pulse.add_stream("Other", "pci")  # nobody follows streams: no read
        time.sleep(0.3)
        assert audio.reads == reads
        seen = Seen()
        sub = helper.on_mixer_changed(seen)
        assert wait_for(lambda: isinstance(seen.last, MixerState) and len(seen.last.streams) == 2)
        sub.cancel()
        assert wait_for(lambda: not audio._mixer_subs and audio._streams == [])
        reads = audio.reads
        fake_pulse.add_stream("Third", "pci")  # the subscription is back to sinks and sources
        time.sleep(0.3)
        assert audio.reads == reads
        helper.close()
    finally:
        thread.stop()


def test_the_stream_list_parses_in_every_protocol_version(tmp_path: Any) -> None:
    for version in (13, 19, 20, 21, 35):
        fake = FakePulse(tmp_path / str(version), version=version)
        try:
            fake.add_sink("pci", "Main", default=True)
            fake.add_stream("App", "pci", media="m", percent=70)
            fake.start()

            async def read(socket: Any = fake.socket) -> Any:
                client = PulseClient(socket)
                await client.connect()
                try:
                    return await client.streams()
                finally:
                    client.close()

            import asyncio

            (stream,) = asyncio.run(read())
            assert stream.props["application.name"] == "App" and stream.percent == 70
            assert stream.sink == fake.sinks[0].index
        finally:
            fake.close()


def test_a_short_stream_answer_is_an_error_not_a_crash() -> None:
    from tess_shell.services.pulse_native import PulseError, Reader

    with pytest.raises(PulseError):
        parse_streams(Reader(b"L\x00\x00\x00\x01"), 35)
