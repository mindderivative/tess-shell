"""Measured layout for the preview model (``tess_shell.preview``, ``measure=``).

The preview normally gives the sizes a file declares. This module builds a surface's blocks, with
the shell's own binder, in a headless tre window (no compositor, no module running) and reads back
the laid-out rectangle of every block: the width of a bar item, the height of a block that sizes
itself (``AUTO``), the size of a Popup's card. The rectangles are in logical pixels, origin at the
top left corner of the surface's body (the surface without its transparent margin).

What a module's Python would put in its blocks (the clock's text) is not known here: an empty
``Text`` of a module is measured with a sample text, and the block says so (``placeholder``)."""

from __future__ import annotations

import dataclasses
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from loguru import logger

from tess_shell.appearance import Appearance  # noqa: F401  (the Look carries it)
from tess_shell.binder import model as m
from tess_shell.binder.build import Entry, build
from tess_shell.model.expand import expand
from tess_shell.model.live import SAMPLED_HIDDEN, LiveTree
from tess_shell.model.look import Look, apply_rules
from tess_shell.model.store import ValueStore
from tess_shell.schema.model import ModuleDef

#: What a module whose text comes from its Python shows in a mockup, by module name; any other
#: module with an empty text shows its own name.
SAMPLES = {
    "Clock": "12:34",
    "Battery": "100%",
    "Network": "Network",
    "Audio": "50%",
    "Workspaces": "1",
    "Media": "Artist - Title",
    "Tasks": "Task",
}

Box = tuple[float, float, float, float]  # x, y, width, height


@dataclass(frozen=True, slots=True)
class Measured:
    """One tree, built and laid out: ``body`` is the body's rectangle in the window, ``entries``
    the built blocks (their ``tre`` nodes say where they are) and ``uses`` the module calls."""

    body: Box
    entries: tuple[Entry, ...]
    window: Any
    uses: Mapping[str, Any]
    placeholders: frozenset[int]  # ids of the Text nodes that got a sample text


def rect_of(measured: Measured, entry: Entry) -> Box | None:
    """The rectangle of ``entry`` in the body's coordinates (``None`` for a block with no node)."""
    node = entry.tre
    if node is None:
        return None
    bx, by, _, _ = measured.body
    try:
        x, y, w, h = (
            float(node.get(k)) for k in ("layout_x", "layout_y", "layout_width", "layout_height")
        )
    except ValueError, TypeError:
        return None
    return (x - bx, y - by, w, h)


def union(boxes: Sequence[Box]) -> Box | None:
    if not boxes:
        return None
    x0 = min(b[0] for b in boxes)
    y0 = min(b[1] for b in boxes)
    x1 = max(b[0] + b[2] for b in boxes)
    y1 = max(b[1] + b[3] for b in boxes)
    return (x0, y0, x1 - x0, y1 - y0)


def measure(
    children: tuple[Any, ...],
    modules: Mapping[str, ModuleDef],
    look: Look,
    *,
    size: tuple[float, float],
    content: tuple[bool, bool],
    path: str,
    output: str,
    in_popup: bool = False,
    margin: tuple[float, float, float, float] = (0, 0, 0, 0),
    level: str | None = None,
    body_props: Mapping[str, Any] | None = None,
) -> Measured:
    """Build ``children`` in a headless window of ``size`` (the surface's whole size) and lay them
    out. An axis in ``content`` is sized by what is inside: the body does not grow along it.
    ``margin`` is the body's transparent margin (top, right, bottom, left) and ``body_props`` what
    the surface gives its body besides (its padding and border). Raises what the binder
    raises (``BindFailed``) when a value is wrong: the caller turns it into a finding."""
    from tess_re import Window

    if level is not None:
        look = look.at_density(level)
    rules = look.rules
    with_rules = (
        {
            n: dataclasses.replace(d, children=apply_rules(d.children, rules, n))
            for n, d in modules.items()
        }
        if rules
        else modules
    )
    expanded = expand(
        apply_rules(children, rules) if rules else children,
        path,
        with_rules,
        lambda key: key,
        output,
        rules,
        frozenset(),
        False,
        in_popup,
    )
    store = ValueStore()
    for use in expanded.uses:
        store.add_use(use.module, use.key)
    uses = {u.key: u for u in expanded.uses}
    logger.disable("tess_shell")  # a module that is not running leaves its slots unanswered
    try:
        live = LiveTree(store, uses, look=look, sample_states=True)
        nodes = live.resolve(expanded)
        samples: set[int] = set()
        nodes = list(_one_shown(tuple(_sample(n, uses, samples) for n in nodes)))
        width, height = size
        window = Window(width=max(int(width), 1), height=max(int(height), 1))
        window.root.set(padding_top=0, padding_right=0, padding_bottom=0, padding_left=0)
        top, right, bottom, left = margin
        grow: dict[str, Any] = {"flex_grow": 1, "align_self": "stretch"}
        if content[0]:  # the width is the content's: the body does not stretch along the row
            grow = {**grow, "flex_grow": 0}
        if content[1]:
            grow = {**grow, "align_self": "flex_start"}
        body = window.create(
            "box",
            margin_top=top,
            margin_right=right,
            margin_bottom=bottom,
            margin_left=left,
            **grow,
            **(body_props or {}),
        )
        window.root.add_child(body)
        view = build(nodes, window, body)
        for _ in range(4):
            window.advance(16)
    finally:
        logger.enable("tess_shell")
    box = tuple(
        float(body.get(k)) for k in ("layout_x", "layout_y", "layout_width", "layout_height")
    )
    return Measured(box, tuple(view.entries), window, uses, frozenset(samples))  # type: ignore[arg-type]


SAMPLE_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">'
    '<circle cx="12" cy="12" r="9"/></svg>'
)


def _one_shown(children: tuple[Any, ...]) -> tuple[Any, ...]:
    """A module that is not running has its states worked out with every value it would send
    false (``not low``: the usual state shows, the others hide). When that hides every block of
    a module at one level (``Visible: <| available |>`` on its root), the first is shown anyway:
    the preview draws what the module looks like, not that it has nothing to say yet."""
    hidden = [
        i
        for i, c in enumerate(children)
        if isinstance(c, m.Node)
        and getattr(c.props.get("Visible"), "origin", None) == SAMPLED_HIDDEN
    ]
    if not hidden:
        return children
    out = list(children)
    owners = {(c.owner or "") for c in children if isinstance(c, m.Node)}
    for owner in owners:
        mine = [c for c in children if isinstance(c, m.Node) and (c.owner or "") == owner]
        marked = [i for i in hidden if (children[i].owner or "") == owner]
        if marked and len(marked) == len(mine):  # every block of this module here is hidden
            c = children[marked[0]]
            out[marked[0]] = dataclasses.replace(
                c, props={k: v for k, v in c.props.items() if k != "Visible"}
            )
    return tuple(out)


def _filled(props: Mapping[str, Any], key: str) -> bool:
    """The block has ``key`` and it is not an empty text (an unanswered slot is one)."""
    value = props.get(key)
    return value is not None and not (isinstance(value, m.Text) and value.value == "")


def _sample(node: Any, uses: Mapping[str, Any], samples: set[int]) -> Any:
    """``node`` with a sample text in each empty ``Text`` that belongs to a module (``samples``
    gets the ids of the blocks that were changed)."""
    if not isinstance(node, m.Node):
        return node
    props = node.props
    sampled = False
    owner = uses.get(node.owner or "")
    if node.kind == "Text" and owner is not None:
        text = props.get("Text")
        if text is None or (isinstance(text, m.Text) and text.value == ""):
            # the text comes from the module's Python, which is not running: a sample
            origin = text.origin if text is not None else node.origin
            props = {
                **props,
                "Text": m.Text(SAMPLES.get(owner.module, owner.module), origin=origin),
            }
            sampled = True
    if (
        node.kind == "SVG"
        and owner is not None
        and not (_filled(props, "Source") or _filled(props, "Icon"))
    ):
        # the icon comes from the module's Python (an SVG it sends): a sample, as for the text
        props = {k: v for k, v in props.items() if k not in ("Source", "Icon")}
        props["Source"] = m.Text(SAMPLE_SVG, origin=node.origin)
        sampled = True
    children = _one_shown(tuple(_sample(c, uses, samples) for c in node.children))
    new = dataclasses.replace(node, props=props, children=children)
    if sampled:
        samples.add(id(new))
    return new
