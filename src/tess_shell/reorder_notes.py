"""``tesserae-shell check`` says where a file writes a reorder key the engine cannot use.

``Reorderable`` and its keys need tesserae-engine 0.6.18 (development channel only). On an engine
without it the shell accepts the keys and leaves them out, so a file that uses them still loads and
nothing can be dragged; the check says so, once for each block, as a warning (``--strict`` fails
it). The keyboard and menu paths of a module do not need the engine's feature and are not
mentioned.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Iterator, Mapping
from typing import Any

from tess_shell.binder import reorder
from tess_shell.binder.model import Node
from tess_shell.binder.tables import BLOCKS
from tess_shell.schema.findings import Finding

KEYS = frozenset(
    key
    for row in BLOCKS.values()
    for key, key_row in row.keys.items()
    if set(key_row.tre) & reorder.KEY_PROPS
)


def walk_nodes(node: Any) -> Iterator[Node]:
    if isinstance(node, Node):
        yield node
    if dataclasses.is_dataclass(node) and not isinstance(node, type):
        for f in dataclasses.fields(node):
            yield from walk_nodes(getattr(node, f.name))
    elif isinstance(node, Mapping):
        for item in node.values():
            yield from walk_nodes(item)
    elif isinstance(node, tuple | list):
        for item in node:
            yield from walk_nodes(item)


def reorder_notes(shells: Mapping[Any, Any], *, supported: bool | None = None) -> list[Finding]:
    """One warning for each block of a shell file that writes a reorder key or ``On_Reorder`` while
    the engine has no ``Reorderable`` (``supported``: what the engine says, unless given)."""
    if reorder.supported() if supported is None else supported:
        return []
    found: list[Finding] = []
    seen: set[tuple[str, int, int]] = set()
    for shell in shells.values():
        for node in walk_nodes(shell):
            used = sorted(KEYS & node.props.keys())
            if reorder.EVENT in node.handlers:
                used.append(reorder.EVENT)
            at = (node.origin.file, node.origin.line, node.origin.column)
            if not used or at in seen:
                continue
            seen.add(at)
            found.append(
                Finding(
                    *at,
                    "warning",
                    "reorder-no-effect",
                    f"{', '.join(used)} have no effect on this engine: it has no Reorderable",
                    "needs tesserae-engine 0.6.18 (development channel); the keys are ignored",
                )
            )
    return found
