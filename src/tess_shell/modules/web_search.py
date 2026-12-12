"""The launcher's web search provider (Launcher Extras): ``keyword text`` becomes a URL.

The shell makes no request. It builds an address from an engine the user wrote in ``web_engines``
(``keyword=https://example.org/?q={q}``, comma separated) and hands it to ``xdg-open`` only when
the user presses Enter on the row. The typed text is percent-encoded into ``{q}``; the scheme must
be ``https``; nothing is kept."""

from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import quote, urlsplit

MAX_TEXT = 200  # characters of the search text
MAX_ENGINES = 20
KEYWORD = re.compile(r"[A-Za-z0-9_.-]{1,16}")
URL_FORM = re.compile(r"https://[!-~]+")  # case-sensitive, printable ASCII, no space


@dataclass(frozen=True, slots=True)
class Engine:
    keyword: str
    template: str  # an https URL with one ``{q}``
    host: str  # the engine's name as shown


def parse_engines(text: object) -> dict[str, Engine]:
    """The ``web_engines`` param as engines by keyword. ``ValueError`` names the bad pair: no
    ``=``, a keyword of other characters than letters, digits and ``_ . -``, a repeated keyword,
    no ``{q}`` (or more than one), a scheme other than ``https``, a URL with no host or with a
    user name or password in it."""
    out: dict[str, Engine] = {}
    for pair in str(text or "").split(","):
        pair = pair.strip()
        if not pair:
            continue
        keyword, sep, template = pair.partition("=")
        keyword, template = keyword.strip(), template.strip()
        if not sep or not KEYWORD.fullmatch(keyword):
            raise ValueError(f"the engine {pair!r} is not keyword=URL (a short keyword)")
        if keyword in out:
            raise ValueError(f"the keyword {keyword!r} is used twice")
        if template.count("{q}") != 1:
            raise ValueError(f"the URL of {keyword!r} needs {{q}} exactly once")
        # the raw text is checked, not a copy: https (lower case), printable ASCII only, no
        # space, control character or backslash, and nothing is allowed to change the host
        if not URL_FORM.fullmatch(template) or "\\" in template:
            raise ValueError(f"the URL of {keyword!r} is not https (printable ASCII, no spaces)")
        authority = re.split(r"[/?#]", template[len("https://") :], maxsplit=1)[0]
        if "{q}" in authority:
            raise ValueError(f"the URL of {keyword!r} has {{q}} in the host, port or user part")
        parts = urlsplit(template.replace("{q}", "x"))
        if not parts.hostname or parts.username or parts.password or "@" in authority:
            raise ValueError(f"the URL of {keyword!r} has no host, or has a user name in it")
        out[keyword] = Engine(keyword, template, parts.hostname)
        if len(out) > MAX_ENGINES:
            raise ValueError(f"more than {MAX_ENGINES} engines")
    return out


def match(query: str, engines: dict[str, Engine]) -> tuple[Engine, str] | None:
    """``(engine, text)`` for ``"g cats"`` when ``g`` is an engine's keyword and some text follows;
    ``None`` otherwise (also for text that is too long or holds a control character)."""
    keyword, sep, rest = query.partition(" ")
    text = rest.strip()
    engine = engines.get(keyword)
    if engine is None or not sep or not text or len(text) > MAX_TEXT:
        return None
    if any(ord(c) < 32 or ord(c) == 127 for c in text):
        return None
    return engine, text


def url_of(engine: Engine, text: str) -> str:
    """The address: ``text`` percent-encoded into the engine's ``{q}`` (every character that is
    not unreserved is encoded, so it cannot change the URL's shape)."""
    return engine.template.replace("{q}", quote(text, safe="", errors="replace"))
