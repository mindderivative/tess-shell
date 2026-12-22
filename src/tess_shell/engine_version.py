"""The installed ``tesserae-engine`` version, read without importing ``importlib.metadata``.

``importlib.metadata`` is about 6 ms of import (it pulls in ``zipfile``) and ``run`` needs the
version only to compare it. The distribution's ``.dist-info`` folder name carries it
(``tesserae_engine-<version>.dist-info``); anything else (no folder, two folders in one directory,
an egg-info) falls back to ``importlib.metadata``, which gives the same answer.
"""

from __future__ import annotations

import os
import sys

_DIST = "tesserae_engine"
_PREFIX = _DIST + "-"
_SUFFIX = ".dist-info"


def _from_path() -> str | None:
    for entry in sys.path:
        try:
            with os.scandir(entry or ".") as names:
                found = [
                    n.name[len(_PREFIX) : -len(_SUFFIX)]
                    for n in names
                    if n.name.startswith(_PREFIX) and n.name.endswith(_SUFFIX)
                ]
        except OSError:
            continue
        if found:
            return found[0] if len(found) == 1 else None
    return None


def engine_version() -> str:
    """The version of the installed engine (``importlib.metadata.version("tesserae-engine")``)."""
    found = _from_path()
    if found is not None:
        return found
    from importlib.metadata import version

    return version("tesserae-engine")
