"""Plain data: text, numbers, true or false, and lists and mappings of them (the values a module
may send, a Popup may read and an event may carry). Standard library only: a module process
imports it."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any


def copy_plain(value: object, where: str = "data") -> Any:
    """A deep copy of plain data with tuples turned into lists, so what a Popup reads cannot be
    changed by, or follow, the caller's own objects. Raises ``ValueError`` naming the path of the
    first value that is not plain."""
    if isinstance(value, str | int | float | bool):
        return value
    if isinstance(value, list | tuple):
        return [copy_plain(v, f"{where}[{i}]") for i, v in enumerate(value)]
    if isinstance(value, Mapping):
        out: dict[str, Any] = {}
        for k, v in value.items():
            if not isinstance(k, str):
                raise ValueError(f"{where}: a key is text, found {type(k).__name__}")
            out[k] = copy_plain(v, f"{where}.{k}")
        return out
    raise ValueError(
        f"{where}: {type(value).__name__} is not plain data (text, a number, true or false, a "
        "list or a mapping of them)"
    )
