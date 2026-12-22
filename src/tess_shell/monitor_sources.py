"""``tesserae-shell check`` lists where the Monitor modules read from.

A source is written in a file, never made at run time; the check says each one (as an ``info``
finding, which never fails a check) so that a configuration that reads a URL says so.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Iterator, Mapping
from typing import Any

from tess_shell.binder.model import UseNode
from tess_shell.schema.findings import Finding

DEFAULT_INTERVAL = 10


def walk_uses(node: Any) -> Iterator[UseNode]:
    if isinstance(node, UseNode):
        yield node
    if dataclasses.is_dataclass(node) and not isinstance(node, type):
        for f in dataclasses.fields(node):
            yield from walk_uses(getattr(node, f.name))
    elif isinstance(node, Mapping):
        for item in node.values():
            yield from walk_uses(item)
    elif isinstance(node, tuple | list):
        for item in node:
            yield from walk_uses(item)


def _literal(value: Any) -> str | None:
    text = getattr(value, "value", None)
    return text if isinstance(text, str) else None


def monitor_notes(shells: Mapping[Any, Any]) -> list[Finding]:
    """One ``info`` finding for each Monitor call with a literal ``Source`` (a ``<| |>`` slot is
    not a source a file wrote)."""
    found: list[Finding] = []
    seen: set[tuple[str, int, int]] = set()
    for shell in shells.values():
        for use in walk_uses(shell):
            if use.module != "Monitor":
                continue
            source = _literal(use.params.get("Source"))
            key = (use.origin.file, use.origin.line, use.origin.column)
            if not source or key in seen:
                continue
            seen.add(key)
            interval = use.params.get("Interval")
            every = getattr(interval, "value", DEFAULT_INTERVAL)
            kind = (
                "reads the URL" if source.startswith(("http://", "https://")) else "reads the file"
            )
            found.append(
                Finding(
                    use.origin.file,
                    use.origin.line,
                    use.origin.column,
                    "info",
                    "monitor-source",
                    f"Monitor {kind} {source} every {every:g} s",
                    "a source is written in the file; nothing else can set it",
                )
            )
    return found
