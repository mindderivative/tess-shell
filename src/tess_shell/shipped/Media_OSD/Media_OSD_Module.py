"""The Media_OSD: the media player on-screen display (More OSD Modules > Media OSD). It follows
what the player does, not the key that asked for it: when the chosen MPRIS player starts, pauses,
stops or moves to another track, it shows the Panel that holds it for ``duration`` milliseconds
(``ctx.surface.show``; the Panel's own ``Hide_After`` is replaced by it for that show).

The source is the layer's own event stream and nothing is polled: the players are found by name
prefix (``watch_prefix``: the layer keeps one ``ListNames`` and one ``NameOwnerChanged`` rule for a
prefix, however many modules follow it, so this module adds no subscription of its own to the
bus's names) and each player's ``PropertiesChanged`` gives ``PlaybackStatus`` and ``Metadata``. The
player is chosen by the Media module's rule (``tess_shell.modules.mpris.choose``).

Signals that arrive together are one card: the first signal arms one single-shot timer of 150 ms;
when it fires, the chosen player is compared with the baseline once. Nothing is armed while nothing
happens, and with no player there is no wake-up.

Silent: the first reading, a player that appears, vanishes or comes back, a change of the chosen
player (the new one is the baseline), position (never read), a metadata change with the same track
id (a cover arriving late), a status that did not change, and a stop that is the player exiting.
A track is told by ``mpris:trackid`` (or the title, for a player that gives no id); metadata that
names no track at all (a player clearing it as it stops) is not a new track.

A title is what the user is watching or hearing: it lives only in the values the Panel reads for
``duration``; titles and artists are never logged. ``show_track`` false sends no title or artist.

Keys sent: ``event`` (``PLAY``, ``PAUSE``, ``STOP``, ``TRACK``), ``status`` (``PLAYING``,
``PAUSED``, ``STOPPED``), ``title``, ``artist``, ``player`` (the player's own name), ``art`` (a
file path from a ``file://`` ``mpris:artUrl`` that exists, only with ``show_art``), ``readout``
(the state word, then ``, title`` when it is shown: ``Paused, Song``; never a direction), ``icon``
and ``label`` (the accessible name of the group).
"""

from __future__ import annotations

import os
import threading
from collections.abc import Mapping
from functools import partial
from typing import TYPE_CHECKING, Any

from tess_shell import Module
from tess_shell.modules.mpris import (
    PATH,
    PLAYER,
    PREFIX,
    ROOT,
    choose,
    file_path,
    status_of,
)
from tess_shell.modules.osd import OsdMixin

if TYPE_CHECKING:
    from tess_shell.modules.context import UseRecord
    from tess_shell.services.api import Bus, Subscription

COALESCE = 0.15  # seconds: signals inside this time are one card
NO_TRACK = "/org/mpris/MediaPlayer2/TrackList/NoTrack"  # the specification's "no track" id

# every icon the module can send; a test checks each against the shipped ``mdi`` set
ICONS = frozenset({"play", "pause", "stop"})
WORDS = {"PLAYING": "Playing", "PAUSED": "Paused", "STOPPED": "Stopped"}
STATE_ICONS = {"PLAYING": "play", "PAUSED": "pause", "STOPPED": "stop"}
STATE_EVENTS = {"PLAYING": "PLAY", "PAUSED": "PAUSE", "STOPPED": "STOP"}


def text_of(value: object) -> str:
    return value if isinstance(value, str) else ""


def artist_of(value: object) -> str:
    """The artist: the specification says a list of text, some players send text; anything else
    is no artist."""
    if isinstance(value, str):
        return value
    if isinstance(value, list) and all(isinstance(a, str) for a in value):
        return ", ".join(a for a in value if a)
    return ""


def art_of(value: object) -> str:
    """The local file of the cover: a ``file://`` address whose file exists; a web address is
    never fetched."""
    if not isinstance(value, str):
        return ""
    path = file_path(value)
    return path if path is not None and os.path.isfile(path) else ""


def track_key(trackid: object, title: str) -> str:
    """What tells one track from another: its id, else its title; empty when it names none."""
    if isinstance(trackid, str) and trackid and trackid != NO_TRACK:
        return "id:" + trackid
    return "title:" + title if title else ""


def values(card: Mapping[str, Any], show_track: bool, show_art: bool) -> dict[str, Any]:
    """What the card shows for one use, from the event's raw facts."""
    status = card["status"]
    word = WORDS[status]
    title = card["title"] if show_track else ""
    artist = card["artist"] if show_track else ""
    readout = f"{word}, {title}" if title else word
    label = ", ".join(x for x in ("Media", readout, artist, card["player"]) if x)
    return {
        "event": card["event"],
        "status": status,
        "title": title,
        "artist": artist,
        "player": card["player"],
        "art": card["art"] if show_art else "",
        "readout": readout,
        "icon": STATE_ICONS[status],
        "label": label,
    }


class Voice:
    """One player on the bus: what it said last."""

    def __init__(self, name: str) -> None:
        self.name = name
        self.identity = ""
        self.status = "STOPPED"
        self.trackid: object = None
        self.title = ""
        self.artist = ""
        self.art = ""
        self.seen = False  # its player properties were read
        self.since = 0  # a counter of the last time it began to play
        self.changed = 0  # a counter of the last change of status or metadata
        self.subs: list[Subscription] = []

    @property
    def key(self) -> str:
        return track_key(self.trackid, self.title)

    @property
    def shown_name(self) -> str:
        """The player's own name; its bus name (without the prefix) until it has said one."""
        return self.identity or self.name.removeprefix(PREFIX)


class Media_OSD(OsdMixin, Module):
    NAME = "Media_OSD"

    def __init__(self) -> None:
        super().__init__()
        self.players: dict[str, Voice] = {}
        self.counter = 0
        self.last: str | None = None  # the player chosen before, as the Media module keeps it
        # (player, status, track key) as of the last comparison; None before the first one
        self.baseline: tuple[str, str, str] | None = None
        self.card: dict[str, Any] | None = None  # the facts of the last event shown
        self.lock = threading.Lock()  # the players and the timer: bus thread, timer, loop thread
        self.timer: threading.Timer | None = None
        self.stopped = False
        self.bus: Bus | None = None
        self.watch: Subscription | None = None

    def start(self) -> None:
        self.stopped = False
        # defaults, so a layout reading any key has a value before a player has answered
        for key, value in {
            "event": "",
            "status": "STOPPED",
            "title": "",
            "artist": "",
            "player": "",
            "art": "",
            "readout": "Media",
            "icon": "play",
            "label": "Media",
        }.items():
            self.ctx.send(key, value)
        self.bus = self.ctx.dbus.session()
        self.watch = self.bus.watch_prefix(PREFIX, self.added, self.removed)

    def stop(self) -> None:
        with self.lock:
            self.stopped = True
            if self.timer is not None:
                self.timer.cancel()
                self.timer = None
            players, self.players = list(self.players.values()), {}
        for voice in players:
            for sub in voice.subs:
                sub.cancel()
        if self.watch is not None:
            self.watch.cancel()
            self.watch = None

    def use_added(self, use: UseRecord) -> None:
        super().use_added(use)
        self.publish([use])

    # -- players come and go (bus thread) ---------------------------------------------------------

    def added(self, name: str) -> None:
        assert self.bus is not None
        with self.lock:
            if self.stopped or name in self.players:
                return
            voice = self.players[name] = Voice(name)
        root = self.bus.proxy(name, PATH, ROOT, optional=True)
        main = self.bus.proxy(name, PATH, PLAYER, optional=True)
        voice.subs = [
            root.on_property_changed(partial(self.root_changed, name)),
            main.on_property_changed(partial(self.player_changed, name)),
        ]

    def removed(self, name: str) -> None:
        with self.lock:
            voice = self.players.pop(name, None)
        if voice is None:
            return
        for sub in voice.subs:
            sub.cancel()
        if self.bus is not None:
            self.bus.forget(name)
        self.arm()

    def root_changed(self, name: str, changed: Mapping[str, Any]) -> None:
        identity = changed.get("Identity")
        with self.lock:
            voice = self.players.get(name)
            if voice is None or not isinstance(identity, str):
                return
            voice.identity = identity

    def player_changed(self, name: str, changed: Mapping[str, Any]) -> None:
        with self.lock:
            voice = self.players.get(name)
            if voice is None:
                return
            if "PlaybackStatus" in changed:
                status = status_of(changed["PlaybackStatus"])
                if status != voice.status or not voice.seen:
                    if status == "PLAYING":
                        self.counter += 1
                        voice.since = self.counter
                    self.counter += 1
                    voice.changed = self.counter
                voice.status = status
            if "Metadata" in changed:
                meta = changed["Metadata"] if isinstance(changed["Metadata"], dict) else {}
                voice.trackid = meta.get("mpris:trackid")
                voice.title = text_of(meta.get("xesam:title"))
                voice.artist = artist_of(meta.get("xesam:artist"))
                voice.art = art_of(meta.get("mpris:artUrl"))
                self.counter += 1
                voice.changed = self.counter
            voice.seen = True
        self.arm()

    def arm(self) -> None:
        """The first signal sets one single-shot timer; the signals that follow join it."""
        with self.lock:
            if self.stopped or self.timer is not None:
                return
            timer = self.timer = threading.Timer(COALESCE, self.fired)
            timer.daemon = True
            timer.start()

    def fired(self) -> None:
        with self.lock:
            self.timer = None
            if self.stopped:
                return
        self.ctx.call_soon(self.settle)

    # -- the comparison (loop thread) -------------------------------------------------------------

    def settle(self) -> None:
        with self.lock:
            if self.stopped:
                return
            chosen = choose(self.players, self.last)
            if chosen is not None:
                self.last = chosen
            # a stopped player with no title is never chosen, yet its stop is still a change of the
            # player the baseline follows: it stays the subject while it is on the bus
            follow = chosen
            if follow is None and self.baseline is not None and self.baseline[0] in self.players:
                follow = self.baseline[0]
            voice = self.players.get(follow) if follow is not None else None
            if voice is None or not voice.seen:
                self.baseline = None  # nothing to follow (or it left): the next one is a first
                return
            before = self.baseline
            key = voice.key or (before[2] if before is not None and before[0] == voice.name else "")
            self.baseline = (voice.name, voice.status, key)
            if before is None or before[0] != voice.name:
                return  # a first reading, or another player: the new baseline, nothing shown
            if key != before[2]:
                event = "TRACK"
            elif voice.status != before[1]:
                event = STATE_EVENTS[voice.status]
            else:
                return
            self.card = {
                "event": event,
                "status": voice.status,
                "title": voice.title,
                "artist": voice.artist,
                "player": voice.shown_name,
                "art": voice.art,
            }
        self.publish()  # the values first, then the Panel
        self.reveal()

    def publish(self, uses: list[UseRecord] | None = None) -> None:
        card = self.card
        if card is None:
            return
        for use in list(self.ctx.uses.values()) if uses is None else uses:
            params = use.params
            for key, value in values(
                card, bool(params.get("show_track", True)), bool(params.get("show_art", False))
            ).items():
                self.ctx.send(key, value, use)
