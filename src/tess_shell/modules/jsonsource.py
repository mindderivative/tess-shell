"""What the Monitor module reads and how it shows it: a JSON source (a URL or a file), a JSON
pointer into it, the text of a value, the age text, and the status of a field.

Pure functions and one fetch that does the I/O; no thread and no state. The words and the rules
are the UX spec "Monitor Field": a field is ``OK``, ``STALE`` (the last successful read is older
than ``Stale_After_Ms``) or ``OFFLINE`` (the source cannot be read); a stale field keeps its last
value and says how old it is; an offline field shows an en dash; neither is ever an alert.
"""

from __future__ import annotations

import json
import math
import os
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

DASH = "\u2013"
OK, STALE, OFFLINE = "OK", "STALE", "OFFLINE"
MAX_BYTES = 1_000_000  # a source bigger than this is refused (a status document is small)
TIMEOUT = 5.0  # seconds for one request
FORMATS = ("AUTO", "AGE", "DURATION")


class SourceError(Exception):
    """A source that could not be read; the text says why (never the content)."""


# -- reading -------------------------------------------------------------------------------------


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """A redirect is an error: the source named in the file is the one that is read, not whatever
    an answer points to (a different host, a file URL)."""

    def redirect_request(self, *args: Any, **kwargs: Any) -> None:
        return None


def is_url(source: str) -> bool:
    return urllib.parse.urlsplit(source).scheme.lower() in ("http", "https")


def fetch(source: str, timeout: float = TIMEOUT, max_bytes: int = MAX_BYTES) -> Any:
    """The JSON document of ``source``: ``http`` or ``https`` (GET, no redirect, no cookies, a size
    limit) or the path of a file. Raises :class:`SourceError`."""
    try:
        if is_url(source):
            opener = urllib.request.build_opener(_NoRedirect)
            request = urllib.request.Request(source, headers={"Accept": "application/json"})
            with opener.open(request, timeout=timeout) as answer:
                raw = answer.read(max_bytes + 1)
        else:
            with open(os.path.expanduser(source), "rb") as handle:
                raw = handle.read(max_bytes + 1)
    except urllib.error.HTTPError as exc:
        raise SourceError(f"HTTP {exc.code}") from exc
    except (urllib.error.URLError, OSError, TimeoutError, ValueError) as exc:
        raise SourceError(str(getattr(exc, "reason", exc))) from exc
    if len(raw) > max_bytes:
        raise SourceError(f"more than {max_bytes} bytes")
    try:
        return json.loads(raw)
    except ValueError as exc:
        raise SourceError("not JSON") from exc


_MISSING = object()


def pointer(document: Any, path: str) -> Any:
    """The value at the JSON pointer ``path`` (RFC 6901: ``/cpu/per_core_percent/0``; an empty path
    is the document); a missing value when there is none. ``~1`` is ``/`` and ``~0`` is ``~``."""
    if path == "":
        return document
    if not path.startswith("/"):
        return _MISSING
    here = document
    for part in path[1:].split("/"):
        key = part.replace("~1", "/").replace("~0", "~")
        if isinstance(here, Mapping):
            if key not in here:
                return _MISSING
            here = here[key]
        elif isinstance(here, list) and key.isdigit() and int(key) < len(here):
            here = here[int(key)]
        else:
            return _MISSING
    return here


def missing(value: Any) -> bool:
    return value is _MISSING or value is None


# -- showing -------------------------------------------------------------------------------------


def age_text(seconds: float) -> str:
    """``12 min ago`` (rounded down): ``{n} s ago`` for a multiple of 10 below a minute, then
    minutes, hours (below a day) and days."""
    seconds = max(seconds, 0.0)
    if seconds < 60:
        return f"{int(seconds // 10) * 10} s ago"
    if seconds < 3600:
        return f"{int(seconds // 60)} min ago"
    if seconds < 86400:
        return f"{int(seconds // 3600)} h ago"
    return f"{int(seconds // 86400)} d ago"


def duration_text(seconds: float) -> str:
    """``3 d 4 h``, ``2 h 5 min``, ``45 s``: the biggest units of a length of time."""
    total = int(max(seconds, 0))
    days, rest = divmod(total, 86400)
    hours, rest = divmod(rest, 3600)
    minutes, secs = divmod(rest, 60)
    if days:
        return f"{days} d {hours} h"
    if hours:
        return f"{hours} h {minutes} min"
    if minutes:
        return f"{minutes} min"
    return f"{secs} s"


def number_text(value: float, decimals: int) -> str:
    """A number with ``decimals`` places, or, for ``-1``, whole when it is whole and one place
    otherwise (``62``, ``62.4``)."""
    if decimals >= 0:
        return f"{value:.{decimals}f}"
    if float(value).is_integer():
        return str(int(value))
    return f"{value:.1f}"


@dataclass(frozen=True, slots=True)
class Shown:
    """What one value looks like: ``text`` is the value run; ``present`` is false for no value."""

    text: str
    present: bool


def show(
    value: Any,
    fmt: str,
    now: float,
    *,
    divisor: float = 1.0,
    decimals: int = -1,
    true_text: str = "Yes",
    false_text: str = "No",
) -> Shown:
    """The text of a JSON value: a boolean is ``true_text`` or ``false_text``; a number is divided
    by ``divisor`` and written (or, for ``AGE``, the age of that Unix time; for ``DURATION``, that
    length of seconds); a string stands as it is; anything else (none, a list, an object) is no
    value."""
    if missing(value):
        return Shown(DASH, False)
    if isinstance(value, bool):
        return Shown(true_text if value else false_text, True)
    if isinstance(value, int | float):
        if not math.isfinite(value):
            return Shown(DASH, False)
        if fmt == "AGE":
            return Shown(age_text(now - value), True)
        if fmt == "DURATION":
            return Shown(duration_text(value), True)
        return Shown(number_text(value / (divisor or 1.0), decimals), True)
    if isinstance(value, str):
        return Shown(value or DASH, bool(value))
    return Shown(DASH, False)


def status_of(read_ok: bool, last_ok: float | None, now: float, stale_after_ms: float) -> str:
    """OFFLINE while the source cannot be read (and before the first read); STALE when the last
    successful read is older than ``stale_after_ms`` (0 means never); else OK."""
    if not read_ok or last_ok is None:
        return OFFLINE
    if stale_after_ms > 0 and (now - last_ok) * 1000.0 > stale_after_ms:
        return STALE
    return OK


def span_text(seconds: float) -> str:
    seconds = max(seconds, 0.0)
    if seconds < 60:
        return f"{int(seconds)} s"
    if seconds < 3600:
        return f"{int(seconds // 60)} min"
    if seconds < 86400:
        return f"{int(seconds // 3600)} h"
    return f"{int(seconds // 86400)} d"


def source_host(source: str) -> str:
    """Where a source comes from, for a tooltip: the host (and port) of a URL, the file name of a
    path. Never the path of the URL or the folders of the file, which can say too much."""
    if source.startswith(("http://", "https://")):
        return urllib.parse.urlsplit(source).netloc.rpartition("@")[2]
    return Path(source).name


def derive(
    *,
    label: str,
    source: str,
    host: str = "",
    unit: str,
    shown: Shown,
    status: str,
    last_ok: float | None,
    now: float,
) -> dict[str, Any]:
    """Every value the layout shows for one field."""
    ident = label or source
    present = shown.present and status != OFFLINE
    value = shown.text if present else DASH
    age = age_text(now - last_ok) if (status == STALE and last_ok is not None) else ""
    if status == OFFLINE:
        reason = (
            f"No data from {ident} yet"
            if last_ok is None
            else f"No data from {ident} for {span_text(now - last_ok)}"
        )
        said = f"{ident}: no value, offline"
    else:
        body = f"{ident}: {value} {unit}".strip() if present else f"{ident}: no value"
        reason = f"Last value {age}" if status == STALE else ""
        said = f"{body}, stale" if status == STALE else body
    state = {OK: "OK", STALE: "Stale", OFFLINE: "Offline"}.get(status, status)
    read = "Not read yet" if last_ok is None else f"Last read {age_text(now - last_ok)}"
    lines = [
        f"{ident}: {value} {unit}".strip() if present else f"{ident}: no value",
        f"Status: {state}",
        read,
    ]
    if host:
        lines.append(f"Source: {host}")
    return {
        "tip": "\n".join(lines),
        "label": label,
        "value": value,
        "unit": unit if present else "",
        "status": status,
        "ok": status == OK,
        "stale": status == STALE,
        "offline": status == OFFLINE,
        "age": age,
        "name": said,
        "reason": reason,
        "has_label": bool(label),
        "has_unit": bool(unit) and present,
    }


# -- announcing ----------------------------------------------------------------------------------

RATE_SECONDS = 60.0


class Announcer:
    """When a field says it went offline or came back: ``Monitor {label} offline`` on entry to
    OFFLINE (also from STALE) and ``Monitor {label} back`` on the return to OK, each at most once
    every 60 s, a ``back`` only after an ``offline`` that was said, and nothing for a field that
    never showed a value. A suppressed text is not said later."""

    def __init__(self) -> None:
        self._last: dict[str, float] = {}
        self._said_offline = False
        self._had_value = False
        self._status: str | None = None

    def update(self, status: str, has_value: bool, label: str, now: float) -> str | None:
        before, self._status = self._status, status
        if status == OK and has_value:
            self._had_value = True
        if before is None or before == status:
            return None
        if status == OFFLINE and self._had_value:
            return self._speak("offline", f"Monitor {label} offline", now)
        if status == OK and before == OFFLINE and self._said_offline:
            return self._speak("back", f"Monitor {label} back", now)
        return None

    def _speak(self, kind: str, text: str, now: float) -> str | None:
        last = self._last.get(kind)
        if last is not None and now - last < RATE_SECONDS:
            if kind == "offline":
                self._said_offline = False  # its "back" is not said either
            return None
        self._last[kind] = now
        self._said_offline = kind == "offline"
        return text
