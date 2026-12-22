"""The shipped Mic_OSD module (SH-12): a click-through Panel that shows for a moment when the
default input's mute changes. It runs on the real sound service over the in-process fake
PulseAudio server (``tests/fake_pulse.py``), in the headless shell of ``tests/widgets_live.py``. No
real sound server, session or compositor is involved."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

import pytest

from tess_shell.files.icons import IconSets
from tess_shell.services import audio as audio_service
from tess_shell.services.api import AudioState
from tess_shell.services.audio import AudioService
from tess_shell.services.bus import ServiceThread
from tests.fake_pulse import FakePulse
from tests.launcher_rig import Loop
from tests.osd_rig import Card, extra_for, shell_text, shipped_module
from tests.widgets_live import SHIPPED, running

M = shipped_module("Mic_OSD")
NAME = "Mic_OSD"


def test_every_icon_the_python_can_send_is_in_the_shipped_mdi_set() -> None:
    sets = IconSets([SHIPPED / "Icons"])
    assert [n for n in M.ICONS if sets.lookup(f"mdi:{n}") is None] == []
    assert {M.values(m)["icon"] for m in (True, False)} == set(M.ICONS)


def test_the_values_say_the_state_in_words() -> None:
    assert M.values(True) == {
        "muted": True,
        "readout": "Microphone muted",
        "icon": "microphone-off",
        "label": "Microphone muted",
    }
    assert M.values(False)["readout"] == "Microphone on"


@pytest.fixture(autouse=True)
def quick(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(audio_service, "SHORT_SESSION", 0.0)


def desktop(fake: FakePulse, *, mic: bool = True) -> None:
    fake.add_sink("razer", "Razer", bus="usb", percent=45, default=True)
    if mic:
        fake.add_source("mic", "Microphone")
    fake.start()


class Seen(Card):
    def __init__(self, *args: Any) -> None:
        super().__init__(*args)
        self.states: list[AudioState | None] = []

    def heard(self, predicate: Any) -> bool:
        return self.settle(lambda: any(predicate(s) for s in list(self.states)))


@contextmanager
def osd(fake: FakePulse, params: str = "") -> Iterator[Seen]:
    thread = ServiceThread()
    thread.start()
    audio = AudioService(thread, fake.socket, env={})
    loop = Loop()
    try:
        with running(
            "",
            body=shell_text(NAME, params=params),
            home="Mic_Panel",
            audio=audio,
            call_soon=loop.call_soon,
            **extra_for(NAME),
        ) as w:
            card = Seen(w, NAME, loop.drain)
            sub = w.host.loaded[NAME].ctx.audio.on_changed(card.states.append)
            try:
                yield card
            finally:
                sub.cancel()
                w.host.stop_all()
    finally:
        thread.stop()


def test_nothing_is_shown_at_start_and_the_first_reading_is_the_baseline(
    fake_pulse: FakePulse,
) -> None:
    desktop(fake_pulse)
    with osd(fake_pulse) as c:
        assert c.heard(lambda s: s is not None and s.has_mic), c.w.log()
        assert c.settle(lambda: c.values()["readout"] == "Microphone on")
        c.run(5000)
        assert c.shown is False and c.shows == 0 and c.w.warnings() == []


def test_a_mute_change_shows_the_click_through_panel_with_the_words_and_so_does_unmuting(
    fake_pulse: FakePulse,
) -> None:
    desktop(fake_pulse)
    with osd(fake_pulse) as c:
        assert c.heard(lambda s: s is not None and s.has_mic)
        fake_pulse.set_source_mute("mic", True)
        assert c.settle(lambda: c.shown and c.node("Value").get("text") == "Microphone muted")
        assert c.window.get("input_region") == [] and c.window.get("keyboard") == "none"
        assert c.panel.planned.bar.layer == "OVERLAY"
        assert c.values()["icon"] == "microphone-off"  # the shape, besides the words
        assert c.node("Root").get("label") == "Microphone muted"
        c.run(1500)
        assert c.shown is False
        fake_pulse.set_source_mute("mic", False)
        assert c.settle(lambda: c.shown and c.node("Value").get("text") == "Microphone on")
        assert c.values()["icon"] == "microphone" and c.w.warnings() == []


def test_a_change_inside_the_time_starts_it_again_and_duration_replaces_hide_after(
    fake_pulse: FakePulse,
) -> None:
    desktop(fake_pulse)
    with osd(fake_pulse, "duration: 1000") as c:
        assert c.heard(lambda s: s is not None and s.has_mic)
        fake_pulse.set_source_mute("mic", True)
        assert c.settle(lambda: c.shown and c.values()["muted"] is True)
        c.run(700)
        fake_pulse.set_source_mute("mic", False)
        assert c.settle(lambda: c.values()["muted"] is False)
        c.run(700)
        assert c.shown is True  # 700 ms after the second change
        c.run(400)
        assert c.shown is False


@pytest.mark.parametrize("duration", ["0", "-5", "61000"])
def test_a_bad_duration_is_reported_at_load(fake_pulse: FakePulse, duration: str) -> None:
    desktop(fake_pulse)
    with osd(fake_pulse, f"duration: {duration}") as c:
        assert [f.message for f in c.w.problems if "duration" in f.message], c.w.problems


def test_the_output_changing_or_a_microphone_that_appears_shows_nothing(
    fake_pulse: FakePulse,
) -> None:
    desktop(fake_pulse, mic=False)  # no microphone at all at start
    with osd(fake_pulse) as c:
        fake_pulse.set_volume("razer", 80)  # the output: Volume_OSD's, not this card's
        assert c.heard(lambda s: s is not None and s.volume == 80)
        fake_pulse.add_source("mic", "Microphone")  # appears: its mute is the baseline
        assert c.heard(lambda s: s is not None and s.has_mic)
        assert c.settle(lambda: c.values()["readout"] == "Microphone on")
        c.run(100)
        assert c.shown is False and c.shows == 0
        fake_pulse.set_source_mute("mic", True)  # and from there its changes show
        assert c.settle(lambda: c.shown)


def test_when_the_server_goes_and_comes_back_the_first_reading_shows_nothing(
    fake_pulse: FakePulse,
) -> None:
    desktop(fake_pulse)
    with osd(fake_pulse) as c:
        assert c.heard(lambda s: s is not None and s.has_mic)
        fake_pulse.stop()
        assert c.heard(lambda s: s is None)
        fake_pulse.set_source_mute("mic", True)  # while the server was away
        fake_pulse.start()
        assert c.settle(lambda: c.values()["muted"] is True), c.w.log()
        c.run(100)
        assert c.shown is False and c.shows == 0


def test_a_use_on_no_panel_warns_once_and_shows_nothing(fake_pulse: FakePulse) -> None:
    desktop(fake_pulse)
    bar = "Bar { Name: Top_Bar, Edge: TOP, Width: EXPAND, Height: 32, Children { Mic_OSD { } } }"
    text = f"Shell {{ Monitor {{ Name: Main, Index: 0, Children {{ {bar} }} }} }}"
    thread = ServiceThread()
    thread.start()
    loop = Loop()
    try:
        audio = AudioService(thread, fake_pulse.socket, env={})
        with running("", body=text, audio=audio, call_soon=loop.call_soon, **extra_for(NAME)) as w:
            c = Card(w, NAME, loop.drain, on_panel=False)
            sub = w.host.loaded[NAME].ctx.audio.on_changed(lambda s: None)
            try:
                c.quiet()
                fake_pulse.set_source_mute("mic", True)
                assert c.settle(lambda: c.values()["muted"] is True)
                fake_pulse.set_source_mute("mic", False)
                assert c.settle(lambda: c.values()["muted"] is False)
                c.quiet(0.2)
                warned = [x for x in w.warnings() if "put Mic_OSD in a Panel" in x]
                assert len(warned) == 1, w.warnings()
            finally:
                sub.cancel()
                w.host.stop_all()
    finally:
        thread.stop()
