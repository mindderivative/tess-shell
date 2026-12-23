"""What the modules that follow MPRIS players share (Media Module, More OSD Modules > Media OSD):
the bus names, the way a status word is read, a ``file://`` address, and the one rule that picks
the player to show. The ``Media`` and ``Media_OSD`` modules both choose a player with
:func:`choose`, so the card and the bar widget always speak of the same player.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Protocol
from urllib.parse import unquote, urlparse

PREFIX = "org.mpris.MediaPlayer2."
PATH = "/org/mpris/MediaPlayer2"
ROOT = "org.mpris.MediaPlayer2"
PLAYER = "org.mpris.MediaPlayer2.Player"
# a player whose name has this suffix is the browser's own integration; when another browser
# player is there too, the pair is one browser and only the integration is shown
INTEGRATION = "plasma-browser-integration"
BROWSERS = ("chromium", "firefox")


def status_of(value: object) -> str:
    """``PLAYING``, ``PAUSED`` or ``STOPPED`` from a ``PlaybackStatus`` (anything else: stopped)."""
    words = {"Playing": "PLAYING", "Paused": "PAUSED"}
    return words.get(value, "STOPPED") if isinstance(value, str) else "STOPPED"


def file_path(url: str) -> str | None:
    """The local path of a ``file://`` URL, or ``None`` for any other kind of URL."""
    parts = urlparse(url)
    if parts.scheme != "file" or parts.netloc not in ("", "localhost"):
        return None
    return unquote(parts.path) or None


def is_duplicate(name: str, names: Sequence[str]) -> bool:
    """A browser player that the integration player of the same browser stands for."""
    short = name.removeprefix(PREFIX)
    if short.startswith(INTEGRATION):
        return False
    return any(n.removeprefix(PREFIX).startswith(INTEGRATION) for n in names) and any(
        b in short for b in BROWSERS
    )


class Candidate(Protocol):
    """What :func:`choose` reads of a player."""

    @property
    def name(self) -> str: ...

    @property
    def status(self) -> str: ...

    @property
    def title(self) -> str: ...

    @property
    def seen(self) -> bool: ...

    @property
    def since(self) -> int: ...

    @property
    def changed(self) -> int: ...


def choose[P: Candidate](players: Mapping[str, P], last: str | None) -> str | None:
    """The player to show (Media Module > Choosing the Active Player): the one playing since
    last; else the one shown before while it is not stopped; else the paused one that changed
    last; else none. A stopped player with no title is never chosen."""
    names = list(players)
    found = [
        p
        for p in players.values()
        if p.seen and not is_duplicate(p.name, names) and (p.status != "STOPPED" or p.title)
    ]
    playing = [p for p in found if p.status == "PLAYING"]
    if playing:
        return max(playing, key=lambda p: p.since).name
    before = players.get(last) if last is not None else None
    if before is not None and before in found and before.status != "STOPPED":
        return before.name
    paused = [p for p in found if p.status == "PAUSED"]
    if paused:
        return max(paused, key=lambda p: p.changed).name
    return None
