"""Drag and keyboard reorder of a block's children (``Reorderable``; Reorderable Adoption).

The engine has it from tesserae-engine 0.6.18 (development channel only; the stable floor of the
shell is 0.6.14): a box, container or scroll view with ``reorderable`` lets the pointer drag a row
(with a ghost, a drop line and autoscroll) and Alt and an arrow move it, and says where the row
goes with a ``reorder`` event. The engine never changes the tree: the module that holds the list
moves the entry (it sends the list again in the new order) and the binder moves the node.

The shell reads the engine's capability once, by building a throwaway node on a headless window:
a property the engine does not know raises ``ValueError``. Without it the reorder properties are
left out of every node, the ``On_Reorder`` handler is never wired, and the keyboard and menu paths
of the module are the only ones (the rule of the note: never needed, always better).
"""

from __future__ import annotations

import functools
from typing import Any

# the tre properties the TDL keys of a list give; a list property is an error on a node that is not
# a box, container or scroll view
LIST_PROPS = frozenset(
    {
        "reorderable",
        "reorder_axis",
        "reorder_items",
        "reorder_line_color",
        "reorder_line_thickness",
        "reorder_ghost",
        "reorder_ghost_opacity",
        "reorder_announce",
    }
)
# the properties of a row (any node): which children are rows, which keep a press of their own and
# which part of a row starts the drag
ROW_PROPS = frozenset({"reorder_row", "reorder_exempt", "reorder_handle"})
KEY_PROPS = LIST_PROPS | ROW_PROPS
EVENT = "On_Reorder"
# what a key means when it is absent, by TDL key (the engine's own, except the announcement: see
# ``prepare``); the schema export states them, since an engine without the feature cannot be read
KEY_DEFAULTS: dict[str, object] = {
    "Reorderable": False,
    "Reorder_Axis": "AUTO",
    "Reorder_Items": "ALL",
    "Reorder_Line_Thickness": 2,
    "Reorder_Ghost": True,
    "Reorder_Ghost_Opacity": 0.92,
    "Reorder_Row": False,
    "Reorder_Exempt": False,
    "Reorder_Handle": False,
}


@functools.cache
def supported() -> bool:
    """Whether the engine has ``Reorderable``: read once, on a throwaway headless node."""
    try:
        from tess_re import Window

        window = Window(8, 8)
        window.build({"kind": "box", "props": {"reorderable": True}})[0].destroy()
    except Exception:  # a ValueError for an unknown property; anything else: not usable either
        return False
    return True


def prepare(props: dict[str, object]) -> None:
    """The properties of one node as they go to the engine. Without the capability the reorder
    properties are dropped. With it, a list that does not say its own announcement says nothing:
    the module that moves the entry announces "name, position N of M" itself, and the engine's
    generic text would be a second announcement."""
    if not KEY_PROPS & props.keys():
        return
    if not supported():
        for name in KEY_PROPS & props.keys():
            del props[name]
    elif props.get("reorderable") and "reorder_announce" not in props:
        props["reorder_announce"] = ""


ARROWS = ("arrow_left", "arrow_right", "arrow_up", "arrow_down")


def takes_key(node: Any, event: Any) -> bool:
    """Whether the engine itself moves a row for this key, so that the block's ``On_Key_Down`` must
    not also hear it (a module that moved the entry on the key and again on ``On_Reorder`` would
    move it twice): Alt and an arrow, with no other modifier, on a row of a list that is
    ``reorderable`` on an engine that has the feature. A row is the node itself or the nearest
    ancestor that is a child of the list (a list with ``Reorder_Items: MARKED`` has only the
    children marked with ``Reorder_Row``)."""
    if getattr(event, "key", None) not in ARROWS or not getattr(event, "alt", False):
        return False
    if any(getattr(event, mod, False) for mod in ("ctrl", "shift", "meta")) or not supported():
        return False
    try:
        row = node
        while (parent := row.parent()) is not None:
            if parent.get("reorderable"):
                return bool(parent.get("reorder_items") != "marked" or row.get("reorder_row"))
            row = parent
    except ValueError:  # a node that is gone
        return False
    return False
