"""The launcher's Emoji provider (Launcher Extras > Emoji): ``:smile`` lists up to eight emoji by
name, and Enter copies the emoji as text.

The table is shipped data (``data/emoji.tsv``: the Unicode CLDR English short names and keywords),
read once on first use. No network and no other source. What was chosen is kept only as the
recents the launcher's user asked for (``modules.recents``), never here."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass
from functools import cache
from pathlib import Path

TABLE = Path(__file__).resolve().parents[1] / "data" / "emoji.tsv"
LIMIT = 8  # rows
MAX_QUERY = 40  # characters after the colon
QUERY = re.compile(r"[A-Za-z0-9][A-Za-z0-9 \-']*")


@dataclass(frozen=True, slots=True)
class Emoji:
    char: str
    name: str
    folded_name: str
    folded_keywords: tuple[str, ...]


def fold(text: str) -> str:
    plain = unicodedata.normalize("NFKD", text)
    return "".join(c for c in plain if not unicodedata.combining(c)).casefold()


@cache
def table() -> tuple[Emoji, ...]:
    """Every emoji of the table: ``char``, its name and the folded text the search reads."""
    out: list[Emoji] = []
    for line in TABLE.read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        char, name, keywords = (line.split("\t") + ["", ""])[:3]
        out.append(Emoji(char, name, fold(name), tuple(fold(k) for k in keywords.split("|") if k)))
    return tuple(out)


def query_of(query: str) -> str | None:
    """The words after the colon of a ``:smile`` query, or ``None`` when it is not one (no colon,
    a colon alone, a first character that is not a letter or digit, another character, too long)."""
    if not query.startswith(":") or len(query) > MAX_QUERY + 1:
        return None
    rest = query[1:]
    return rest.strip() if QUERY.fullmatch(rest) else None


def _starts_word(text: str, word: str) -> bool:
    at = text.find(word)
    while at >= 0:
        if at == 0 or not text[at - 1].isalnum():
            return True
        at = text.find(word, at + 1)
    return False


def rank(item: Emoji, word: str) -> int:
    """1 (best) to 5, 0 for no match: the start of the name, the start of a word of it, anywhere
    in it, the start of a keyword's word, anywhere in a keyword (as the Applications search)."""
    if item.folded_name.startswith(word):
        return 1
    if _starts_word(item.folded_name, word):
        return 2
    if word in item.folded_name:
        return 3
    if any(_starts_word(k, word) for k in item.folded_keywords):
        return 4
    return 5 if any(word in k for k in item.folded_keywords) else 0


def search(text: str, limit: int = LIMIT, prefer: Sequence[str] = ()) -> list[Emoji]:
    """The emoji for the words of ``text`` (every word must match), best first, then by name. Among
    equal ranks the characters of ``prefer`` (the recent ones, newest first) come first."""
    words = fold(text).split()
    if not words:
        return []
    found: list[tuple[int, int, str, Emoji]] = []
    later = {char: at for at, char in enumerate(prefer)}
    for item in table():
        worst = 0
        for word in words:
            got = rank(item, word)
            if got == 0:
                break
            worst = max(worst, got)
        else:
            found.append((worst, later.get(item.char, len(later)), item.name, item))
    found.sort(key=lambda r: r[:3])
    return [r[3] for r in found[:limit]]


@cache
def by_char() -> dict[str, Emoji]:
    """The table by character (built once)."""
    return {e.char: e for e in table()}
