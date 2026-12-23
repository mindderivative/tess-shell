"""The Launcher's Categories provider (Launcher Extras > Files, Categories and Grid): the
``Categories`` field of the desktop entries already in the application index, folded into the
freedesktop main categories. No new file read, no thread, no timer. Standard library only; the
module imports this file only when ``Categories`` is one of its providers."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence

OTHER = "Other"
# (the shown name, the freedesktop names that fall under it); the order is not the shown order
SET: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("Audio and Video", ("AudioVideo", "Audio", "Video")),
    ("Development", ("Development",)),
    ("Education", ("Education",)),
    ("Games", ("Game",)),
    ("Graphics", ("Graphics",)),
    ("Internet", ("Network",)),
    ("Office", ("Office",)),
    ("Science", ("Science",)),
    ("Settings", ("Settings",)),
    ("System", ("System",)),
    ("Utilities", ("Utility",)),
)
NAMES = sorted([name for name, _ in SET] + [OTHER])
_OF = {raw: name for name, raws in SET for raw in raws}


def slug(name: str) -> str:
    """The word typed after ``#`` for a category: its name in lower case without spaces."""
    return name.replace(" ", "").casefold()


SLUGS = {slug(n): n for n in NAMES}


def of_entry(raw: Iterable[str]) -> list[str]:
    """The shown categories of one entry (each once, in the fixed order), or ``["Other"]``. A name
    outside the set (``X-`` ones and sub-categories) is ignored."""
    found = {_OF[c] for c in raw if c in _OF}
    return sorted(found) if found else [OTHER]


def group[T](apps: Sequence[T], raw_of: Callable[[T], Iterable[str]]) -> dict[str, list[T]]:
    """``apps`` by shown category, keeping their order; ``raw_of(app)`` gives an app's raw names."""
    out: dict[str, list[T]] = {}
    for app in apps:
        for name in of_entry(raw_of(app)):
            out.setdefault(name, []).append(app)
    return out


def parse(query: str) -> tuple[str, str | None, str] | None:
    """Read a ``#`` query: ``(kind, category, rest)``. ``None`` when the query is not one.
    ``("rows", None, text)`` lists category rows narrowed by ``text`` (``#`` and ``#gam``);
    ``("apps", name, rest)`` lists that category's applications narrowed by ``rest``
    (``#games `` and ``#games chess``)."""
    if not query.startswith("#"):
        return None
    body = query[1:]
    first, space, rest = body.partition(" ")
    name = SLUGS.get(first.casefold())
    if space and name is not None:
        return "apps", name, rest.strip()
    return "rows", None, body.strip()


def narrowed(counts: dict[str, int], text: str) -> list[str]:
    """The category names with applications that ``text`` narrows (the start of the name or of a
    word of it, or the typed slug's start), alphabetical."""
    word = text.casefold().replace(" ", "")
    out = []
    for name in NAMES:
        if not counts.get(name):
            continue
        folded = name.casefold()
        if (
            not word
            or slug(name).startswith(word)
            or any(w.startswith(text.casefold()) for w in folded.split())
        ):
            out.append(name)
    return out
