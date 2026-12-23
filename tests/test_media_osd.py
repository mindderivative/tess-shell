"""The shipped Media_OSD module: a click-through Panel that shows for a moment when the chosen
MPRIS player starts, pauses, stops or changes track. It runs on fake MPRIS players on a private
session bus (``tests/fake_mpris.py``), in the headless shell of ``tests/widgets_live.py``. No real
player, session bus or compositor is involved."""

from __future__ import annotations

import re
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest

from tess_shell.files.icons import IconSets
from tess_shell.modules import mpris
from tests.fake_dbus import HAVE_DAEMON, wait_for
from tests.fake_mpris import Fake
from tests.modules_rig import Desk, desk
from tests.osd_rig import Card, extra_for, shell_text, shipped_module
from tests.widgets_live import SHIPPED, running

M = shipped_module("Media_OSD")
NAME = "Media_OSD"
needs_daemon = pytest.mark.skipif(not HAVE_DAEMON, reason="dbus-daemon is not installed")
SOURCE = (SHIPPED / NAME / f"{NAME}_Module.py").read_text()
CARD = {
    "event": "PAUSE",
    "status": "PAUSED",
    "title": "Song",
    "artist": "Artist",
    "player": "Fake Player",
    "art": "/tmp/cover.png",
}


# -- the pure parts ------------------------------------------------------------------------------


def test_every_icon_the_python_can_send_is_in_the_shipped_mdi_set() -> None:
    sets = IconSets([SHIPPED / "Icons"])
    assert M.ICONS == {"play", "pause", "stop"}
    assert [n for n in M.ICONS if sets.lookup(f"mdi:{n}") is None] == []
    assert set(M.STATE_ICONS.values()) == M.ICONS


def test_the_values_are_the_state_word_then_the_title_and_never_a_direction() -> None:
    v = M.values(CARD, True, False)
    assert v == {
        "event": "PAUSE",
        "status": "PAUSED",
        "title": "Song",
        "artist": "Artist",
        "player": "Fake Player",
        "art": "",
        "readout": "Paused, Song",
        "icon": "pause",
        "label": "Media, Paused, Song, Artist, Fake Player",
    }
    track = M.values({**CARD, "event": "TRACK", "status": "PLAYING"}, True, True)
    assert track["readout"] == "Playing, Song" and track["art"] == "/tmp/cover.png"
    assert track["icon"] == "play" and "next" not in track["readout"].lower()
    assert M.values({**CARD, "status": "STOPPED"}, True, False)["icon"] == "stop"


def test_show_track_off_leaves_the_title_and_the_artist_out_of_every_value() -> None:
    v = M.values(CARD, False, False)
    assert v["title"] == "" and v["artist"] == "" and v["readout"] == "Paused"
    assert v["label"] == "Media, Paused, Fake Player"
    assert "Song" not in "".join(str(x) for x in v.values())


def test_a_track_is_told_by_its_id_or_else_its_title_and_no_track_has_no_key() -> None:
    assert M.track_key("/track/1", "A") == "id:/track/1"
    assert M.track_key(None, "A") == "title:A" and M.track_key("", "A") == "title:A"
    assert M.track_key(M.NO_TRACK, "") == "" and M.track_key(None, "") == ""
    assert M.track_key(5, "") == ""


def test_the_artist_and_the_cover_are_read_defensively(tmp_path: Path) -> None:
    assert M.artist_of(["A", "B"]) == "A, B" and M.artist_of("A") == "A"
    assert M.artist_of(None) == "" and M.artist_of([1]) == "" and M.artist_of(3) == ""
    cover = tmp_path / "c.png"
    cover.write_bytes(b"x")
    assert M.art_of(f"file://{cover}") == str(cover)
    assert M.art_of(f"file://{tmp_path}/none.png") == ""
    assert M.art_of("https://example.org/c.png") == "" and M.art_of(None) == ""


def test_the_player_choice_is_the_media_modules_own() -> None:
    from tests.test_media import M as media

    assert media.choose is mpris.choose and M.choose is mpris.choose
    assert media.PREFIX == M.PREFIX == mpris.PREFIX


def test_nothing_polls_logs_a_title_or_has_an_interval() -> None:
    assert "on_tick" not in SOURCE and "interval" not in SOURCE.lower()
    logged = [line for line in SOURCE.splitlines() if "log." in line]
    assert [x for x in logged if re.search(r"title|artist", x)] == []
    tdl = (SHIPPED / NAME / f"{NAME}_Module.tdl").read_text()
    params = tdl[tdl.index("Params {") : tdl.index("# what this module sends")]
    assert re.findall(r"^\s+(\w+) \{ Type", params, re.M) == ["duration", "show_track", "show_art"]


# -- in a shell ----------------------------------------------------------------------------------


@contextmanager
def osd(d: Desk, params: str = "") -> Iterator[Card]:
    with running(
        "", body=shell_text(NAME, params=params, height=96), home="Media_Panel", dbus=d.layer,
        **extra_for(NAME),
    ) as w:  # fmt: skip
        try:
            yield Card(w, NAME, d.pump.drain)
        finally:
            w.host.stop_all()


def player(d: Desk, suffix: str = "fake", **kwargs: object) -> Fake:
    kwargs.setdefault("status", "Playing")
    fake = d.player(suffix, **kwargs)
    fake.up()
    return fake


def idle(c: Card, seconds: float = 0.5) -> None:
    """Long enough for the 150 ms window to have fired, and the Panel to have been shown."""
    c.quiet(seconds)
    c.run(50)


def covers(c: Card) -> list[str]:
    """The nodes of the cover Image (it is on the card only with ``show_art``)."""
    return [k for k in c.w.view.nodes if k.startswith("Image@") and ".Art/" in k]


def timers() -> list[threading.Timer]:
    """The coalescing timers of this module that are alive (other code in the process, the log's
    file swap for one, has timers of its own)."""
    return [
        t
        for t in threading.enumerate()
        if isinstance(t, threading.Timer)
        and getattr(getattr(t.function, "__self__", None), "NAME", "") == NAME
    ]


@needs_daemon
def test_nothing_is_shown_for_the_first_reading_and_no_timer_runs_while_nothing_happens() -> None:
    with desk() as d:
        player(d)
        with osd(d) as c:
            idle(c)
            assert c.shown is False and c.shows == 0 and c.w.warnings() == []
            assert c.values()["event"] == "" and timers() == []
            c.quiet(0.4)
            assert timers() == [] and c.shows == 0


@needs_daemon
def test_a_pause_shows_the_click_through_panel_with_the_state_the_title_and_the_player() -> None:
    with desk() as d:
        fake = player(d, identity="Fake Player", meta=None)
        with osd(d) as c:
            idle(c)
            fake.status("Paused")
            assert c.settle(lambda: c.shown and c.values()["event"] == "PAUSE"), c.w.log()
            assert c.window.get("input_region") == [] and c.window.get("keyboard") == "none"
            assert c.panel.planned.bar.layer == "OVERLAY"
            v = c.values()
            assert (v["status"], v["title"], v["player"]) == ("PAUSED", "Song", "Fake Player")
            assert v["readout"] == "Paused, Song" and v["icon"] == "pause"
            assert c.node("Value").get("text") == "Paused, Song"
            assert c.node("Player").get("text") == "Fake Player"
            assert c.node("Root").get("label") == v["label"]
            assert c.w.warnings() == []
            fake.status("Playing")
            assert c.settle(lambda: c.values()["event"] == "PLAY" and c.values()["icon"] == "play")
            fake.status("Stopped")
            assert c.settle(lambda: c.values()["event"] == "STOP"), c.w.log()
            assert c.values()["readout"] == "Stopped, Song" and c.values()["icon"] == "stop"


@needs_daemon
def test_a_status_and_a_metadata_change_together_are_one_card_for_the_new_track() -> None:
    with desk() as d:
        fake = player(d)
        with osd(d) as c:
            idle(c)
            fake.status("Paused")
            assert c.settle(lambda: c.shows == 1 and c.values()["event"] == "PAUSE")
            c.run(2000)  # the card goes away; a show now is counted again
            fake.track(title="Other", artist=["Band"], track="/track/2")
            fake.status("Playing")  # a track change arrives as both, in one burst
            assert c.settle(lambda: c.values()["event"] == "TRACK"), c.w.log()
            idle(c)
            v = c.values()
            assert (v["title"], v["artist"], v["status"]) == ("Other", "Band", "PLAYING")
            assert v["readout"] == "Playing, Other"
            assert c.node("Artist").get("text") == "Band"
            assert c.shows == 2  # one card for the pause, one for the burst


@needs_daemon
def test_the_same_track_id_a_late_cover_and_a_repeated_status_show_nothing() -> None:
    with desk() as d:
        fake = player(d)
        with osd(d) as c:
            idle(c)
            fake.track(title="Song (rewritten)", artist=["Artist"], art="file:///x.png")
            fake.status("Playing")  # the status it already had
            idle(c)
            assert c.shown is False and c.shows == 0
            fake.track(title="Another", track="/track/9")
            assert c.settle(lambda: c.shown and c.values()["event"] == "TRACK")
            assert c.values()["title"] == "Another"


@needs_daemon
def test_a_player_that_clears_its_metadata_as_it_stops_shows_a_stop_not_a_track() -> None:
    with desk() as d:
        fake = player(d)
        with osd(d) as c:
            idle(c)
            fake.player.set("Metadata", {})
            fake.status("Stopped")
            assert c.settle(lambda: c.values()["event"] == "STOP"), c.w.log()
            idle(c)
            assert c.shows == 1
            fake.track(title="Song", track="/track/1")  # the same track again: still no track card
            fake.status("Playing")
            assert c.settle(lambda: c.values()["event"] == "PLAY"), c.w.log()


@needs_daemon
def test_a_track_without_an_id_is_told_by_its_title() -> None:
    with desk() as d:
        fake = player(d, meta={})
        with osd(d) as c:
            idle(c)
            fake.track(title="One", track=None)
            assert c.settle(lambda: c.values()["event"] == "TRACK"), c.w.log()  # none, then One
            c.run(2000)
            fake.track(title="One", track=None, album="Else")
            idle(c)
            assert c.shows == 1
            fake.track(title="Two", track=None)
            assert c.settle(lambda: c.values()["title"] == "Two" and c.shows == 2), c.w.log()


@needs_daemon
def test_show_track_false_shows_the_state_and_the_players_name_only() -> None:
    with desk() as d:
        fake = player(d, identity="Fake Player")
        with osd(d, "show_track: false") as c:
            idle(c)
            fake.status("Paused")
            assert c.settle(lambda: c.shown and c.values()["event"] == "PAUSE"), c.w.log()
            v = c.values()
            assert (v["title"], v["artist"], v["readout"]) == ("", "", "Paused")
            assert c.node("Value").get("text") == "Paused" and "Song" not in v["label"]


@needs_daemon
def test_another_player_a_player_going_away_and_the_bus_name_coming_back_show_nothing() -> None:
    with desk() as d:
        a = player(d, "a", identity="A")
        with osd(d) as c:
            idle(c)
            b = player(d, "b", identity="B", status="Paused")  # appears: not the chosen one
            idle(c)
            assert c.shows == 0
            b.status("Playing")  # it plays since last: the chosen player changes, new baseline
            idle(c)
            assert c.shows == 0
            a.down()  # a player that is not the chosen one exits
            idle(c)
            assert c.shows == 0
            b.status("Paused")  # and from there the chosen one's changes show
            assert c.settle(lambda: c.shown and c.values()["player"] == "B"), c.w.log()
            c.run(5000)
            b.down()  # the chosen one exits: a stop that is not the player's doing
            idle(c)
            assert c.shows == 1 and c.shown is False
            b.up()  # and back: a first reading
            idle(c)
            assert c.shows == 1


@needs_daemon
def test_a_second_change_inside_the_time_restarts_it() -> None:
    with desk() as d:
        fake = player(d)
        with osd(d, "duration: 1000") as c:
            idle(c)
            fake.status("Paused")
            assert c.settle(lambda: c.shown and c.values()["event"] == "PAUSE")
            c.run(700)
            fake.status("Playing")
            assert c.settle(lambda: c.values()["event"] == "PLAY")
            c.run(700)
            assert c.shown is True  # 700 ms after the second change
            c.run(400)
            assert c.shown is False


@needs_daemon
def test_show_art_gives_the_cover_file_and_a_web_address_gives_none(tmp_path: Path) -> None:
    cover = tmp_path / "cover.png"
    cover.write_bytes(b"x")
    with desk() as d:
        fake = player(d)
        with osd(d, "show_art: true") as c:
            idle(c)
            fake.track(title="Other", track="/track/2", art=f"file://{cover}")
            assert c.settle(lambda: c.values()["event"] == "TRACK")
            assert c.values()["art"] == str(cover)
            assert covers(c) != []  # the cover is on the card with show_art
            fake.track(title="Web", track="/track/3", art="https://example.org/c.png")
            assert c.settle(lambda: c.values()["title"] == "Web"), c.w.log()
            assert c.values()["art"] == ""
    with desk() as d:
        fake = player(d)
        with osd(d) as c:  # show_art is off by default: no cover on the card at all
            idle(c)
            assert [
                k for k in c.w.view.nodes if k.startswith(f"{NAME}@") and k.endswith("/Art")
            ] == []
            fake.track(title="Other", track="/track/2", art=f"file://{cover}")
            assert c.settle(lambda: c.values()["event"] == "TRACK")
            assert c.values()["art"] == ""


@needs_daemon
def test_a_player_with_bad_data_shows_the_state_word_alone() -> None:
    with desk() as d:
        fake = player(d)
        with osd(d) as c:
            idle(c)
            fake.player.set("Metadata", {})
            fake.status("Paused")
            assert c.settle(lambda: c.values()["event"] == "PAUSE"), c.w.log()
            assert c.values()["readout"] == "Paused" and c.values()["artist"] == ""
            assert c.w.warnings() == []


@needs_daemon
def test_no_player_and_no_session_bus_name_never_show_and_never_error() -> None:
    with desk() as d:
        with osd(d) as c:
            idle(c)
            assert c.shown is False and c.shows == 0 and c.w.warnings() == []
            assert timers() == []
            wait_for(lambda: False, timeout=0.2)


@pytest.mark.parametrize("duration", ["0", "-5", "61000"])
def test_a_bad_duration_is_reported_at_load(duration: str) -> None:
    with desk() as d:
        with osd(d, f"duration: {duration}") as c:
            assert [f.message for f in c.w.problems if "duration" in f.message], c.w.problems


@needs_daemon
def test_a_use_on_no_panel_warns_once_and_shows_nothing() -> None:
    bar = "Bar { Name: Top_Bar, Edge: TOP, Width: EXPAND, Height: 32, Children { Media_OSD { } } }"
    text = f"Shell {{ Monitor {{ Name: Main, Index: 0, Children {{ {bar} }} }} }}"
    with desk() as d:
        fake = player(d)
        with running("", body=text, dbus=d.layer, **extra_for(NAME)) as w:
            c = Card(w, NAME, d.pump.drain, on_panel=False)
            try:
                c.quiet(0.5)
                fake.status("Paused")
                assert c.settle(lambda: c.values()["event"] == "PAUSE")
                fake.status("Playing")
                assert c.settle(lambda: c.values()["event"] == "PLAY")
                c.quiet(0.2)
                warned = [x for x in w.warnings() if "put Media_OSD in a Panel" in x]
                assert len(warned) == 1, w.warnings()
            finally:
                w.host.stop_all()
