"""A reload that drops a module also drops the uses the entries of a ``For`` made for it. Before,
those stayed: the surfaces' rebuild then reported the entries gone and the host warned
``module X is called in a For but is not loaded``, and a module of the same name that came back
was given the old entries as uses."""

from __future__ import annotations

from pathlib import Path

from loguru import logger

from tests.test_module_host import Rig, use

ITEM = """
from tess_shell import Module

class Item(Module):
    pass
"""


def test_a_module_dropped_by_a_reload_leaves_no_uses_of_its_entries_behind(
    tmp_path: Path,
) -> None:
    rig = Rig(tmp_path)
    rig.load("Item", ITEM, uses=0)
    rig.host.start_all()
    entry = use("Item", 5)
    rig.host.dynamic([entry], [])
    assert entry.key in rig.host.loaded["Item"].ctx.uses

    rig.host.sync({}, {}, set())  # the new shell calls no Item and no For that makes one
    assert "Item" not in rig.host.loaded
    assert rig.host._with_dynamic("Item", []) == []

    lines: list[str] = []
    sink = logger.add(lambda m: lines.append(str(m)), level="WARNING")
    try:
        found = rig.host.dynamic([], [entry.key])  # the rebuild: the entries of the For went
    finally:
        logger.remove(sink)
    assert found == [] and not any("not loaded" in line for line in lines), lines
