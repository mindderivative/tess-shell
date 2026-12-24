"""The Popup surface and tooltips (Popup; Module Context > Calling a popup).

A Popup exists only while it is open: each open measures the content in a headless window,
creates a tre ``PopupWindow`` of that size beside the caller's rectangle, builds the content in it
with the binder, and each close destroys the window. One Popup is open at a time. A tooltip is a
Popup that opens when the pointer has stayed on its block for ``Enter_Delay`` and closes
``Exit_Delay`` after the pointer left the block and the popup.

Pure helpers (:func:`placement`, :func:`measure`) are separate from the controller
(:class:`Popups`), which the :class:`~tess_shell.surfaces.manager.SurfaceManager` owns and talks to.
"""

from __future__ import annotations

import difflib
import math
import time
from collections import deque
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING, Any

from loguru import logger

from tess_shell.binder import convert
from tess_shell.binder import model as m
from tess_shell.binder.build import View, Wire, build
from tess_shell.binder.controls import plain
from tess_shell.binder.convert import CONVERTERS, is_blank
from tess_shell.binder.model import BindError, BindFailed, Handler
from tess_shell.binder.shadow import DEFAULT_MAX, style_bleed, style_shadows
from tess_shell.binder.tables import BLOCKS
from tess_shell.model.expand import Expanded, ExpandedTooltip, expand
from tess_shell.model.live import LiveTree
from tess_shell.model.look import Look, apply_rules, resolve_style, scrollbar_style
from tess_shell.model.uses import Use
from tess_shell.plain import copy_plain
from tess_shell.schema.default_popups import default_popups
from tess_shell.schema.model import ModuleDef, PopupDef, ShellDef
from tess_shell.surfaces.bar import Rect, surface_rect
from tess_shell.surfaces.manager import free_window
from tess_shell.surfaces.popup_measure import measure_menu
from tess_shell.surfaces.selection_copy import copy_selection

if TYPE_CHECKING:
    from tess_re import Node as TreNode
    from tess_re import Output, PopupWindow, Window

    from tess_shell.surfaces.manager import Planned, Surface, SurfaceManager

Bleed = tuple[int, int, int, int]  # top, right, bottom, left: tre's margin order

# Events and Actions > Menu and submenus: how long the pointer rests on an item before its submenu
# opens, and on another item before the open submenu closes
OPEN_REST_MS = 250
CLOSE_REST_MS = 300

# Popup > Placement: (Attach, Alignment) -> (tre anchor, tre gravity)
ANCHORS: dict[tuple[str, str], tuple[str, str]] = {
    ("BOTTOM", "START"): ("bottom_left", "bottom_right"),
    ("BOTTOM", "CENTER"): ("bottom", "bottom"),
    ("BOTTOM", "END"): ("bottom_right", "bottom_left"),
    ("TOP", "START"): ("top_left", "top_right"),
    ("TOP", "CENTER"): ("top", "top"),
    ("TOP", "END"): ("top_right", "top_left"),
    ("RIGHT", "START"): ("top_right", "bottom_right"),
    ("RIGHT", "CENTER"): ("right", "right"),
    ("RIGHT", "END"): ("bottom_right", "top_right"),
    ("LEFT", "START"): ("top_left", "bottom_left"),
    ("LEFT", "CENTER"): ("left", "left"),
    ("LEFT", "END"): ("bottom_left", "top_left"),
}

PROBE = 4096  # the side of the headless window the content is measured in
GRAB_DENIED_MS = 150  # a focused popup dismissed this soon after it opened lost its grab
SWALLOW_MS = 1000  # how long the click that closed a popup is still its own


_CONTENT_KINDS = frozenset({"SVG", "Image"})  # blocks that say something with no text


def tooltip_is_blank(nodes: Sequence[Any]) -> bool:
    """A tooltip that has a ``Text`` and says nothing: every ``Text`` is empty or only blank, and
    no SVG or Image is there to say it instead. Owner rule: such a tooltip is not shown at all (a
    module's unset param, a field with no label, a value not read yet leave one). A tooltip with
    no ``Text`` at all (a picture, a named Popup of any content) is not judged."""
    found_text = False

    def walk(node: Any) -> bool:
        nonlocal found_text
        if not isinstance(node, m.Node):
            return False  # a use of a module, an If or a For: content this cannot judge
        if node.kind in _CONTENT_KINDS:
            return False
        if node.kind == "Text":
            found_text = True
            value = node.props.get("Text")
            if not isinstance(value, m.Text) or not is_blank(value.value):
                return False
        return all(walk(c) for c in node.children)

    return all(walk(n) for n in nodes) and found_text


def placement(attach: str, alignment: str, gap: float) -> tuple[str, str, tuple[int, int]]:
    """tre's ``anchor``, ``gravity`` and ``offset`` for a popup whose body must meet the anchor
    rectangle's ``attach`` edge ``gap`` pixels away, aligned along it by ``alignment``. The
    compositor places the body (the popup's ``geometry``), so a shadow margin needs no allowance.
    """
    anchor, gravity = ANCHORS[(attach, alignment)]
    ox, oy = {"BOTTOM": (0, gap), "TOP": (0, -gap), "RIGHT": (gap, 0), "LEFT": (-gap, 0)}[attach]
    return anchor, gravity, (round(ox), round(oy))


OPPOSITE = {"BOTTOM": "TOP", "TOP": "BOTTOM", "LEFT": "RIGHT", "RIGHT": "LEFT"}


def choose_attach(
    attach: str,
    adjust: Sequence[str],
    anchor: Rect,
    size: tuple[int, int],
    gap: float,
    output: tuple[int, int],
) -> str:
    """The side of the anchor to open on: ``attach``, or its opposite when the popup would leave
    the output on that axis and fits on the other side (Popup > Placement: under a bottom Bar a
    menu opens upward with no setting).

    The compositor would flip it too (``flip_y`` or ``flip_x`` in ``adjust``), but it flips the
    anchor and the gravity and not the offset (measured on sway), so a gap that the offset puts
    right on one side lands wrong on the other. Choosing the side here makes
    the offset right for the side the popup opens on; the compositor still has ``adjust`` as a
    safety net. ``anchor`` is in the output's coordinates, ``size`` is the body.
    """
    axis_flip = "flip_y" if attach in ("BOTTOM", "TOP") else "flip_x"
    if axis_flip not in adjust:
        return attach
    width, height = size
    if attach in ("BOTTOM", "TOP"):
        low, extent, high, length = anchor.y, output[1], anchor.bottom, height
    else:
        low, extent, high, length = anchor.x, output[0], anchor.right, width

    def fits(side: str) -> bool:
        if side in ("BOTTOM", "RIGHT"):  # after the anchor's far edge
            start = high + gap
        else:  # before the anchor's near edge
            start = low - gap - length
        return start >= 0 and start + length <= extent

    if fits(attach) or not fits(OPPOSITE[attach]):
        return attach
    return OPPOSITE[attach]


FADE_IN = (0.0, 0.0, 0.2, 1.0)  # the easing of a popup coming in
FADE_OUT = (0.4, 0.0, 1.0, 1.0)  # ... and going out
EDGE_MARGIN = 8  # px between a popup's body and the screen edge when it is flipped or slid


@dataclass(frozen=True, slots=True)
class Measured:
    """The body a popup needs: its size (clamped to ``Max_Width`` and ``Max_Height``), and
    whether the content is taller than the height it was clamped to (it scrolls)."""

    width: float
    height: float
    scrolls: bool = False
    estimated: bool = field(default=False, compare=False)  # from the cheap measure of a menu


def measure(
    meter: Window,
    nodes: Sequence[Any],
    popup: PopupDef,
    border: Mapping[str, Any] | None = None,
    output_height: float | None = None,
    estimate: bool = True,
) -> Measured:
    """Lay ``nodes`` out in the headless ``meter`` window and read the body's size.

    Popup > Size: build the content, run a layout pass and read the laid-out size. ``Width`` and
    ``Height`` that are pixels are used as they are; ``AUTO`` reads the content's size, clamped
    to ``Max_Width`` / ``Max_Height``. Raises :class:`BindFailed` when the content does not bind.

    A menu (a column of uniform rows) is measured without building all its rows, from one built
    row of each kind (``popup_measure``); ``estimate=False`` forces the full pass (the tests that
    pin the two to the same numbers), and any other content takes it anyway.
    """
    # ``Max_Height: 60%`` is a share of the output's height
    max_height = popup.max_height
    if popup.max_height_percent is not None and output_height:
        max_height = output_height * popup.max_height_percent / 100
    fixed_w = popup.width.px if isinstance(popup.width, m.Length) else None
    fixed_h = popup.height.px if isinstance(popup.height, m.Length) else None
    if estimate and fixed_w is None and fixed_h is None:
        size = measure_menu(meter, nodes, popup.max_width, border)
        if size is not None:
            return Measured(size[0], min(size[1], max_height), size[1] > max_height + 0.5, True)
    props: dict[str, Any] = {"align_self": "start", **(border or {})}
    if fixed_w is not None:
        props["width"] = fixed_w
    else:
        props["max_width"] = popup.max_width
    if fixed_h is not None:
        props["height"] = fixed_h
    body = meter.create("box", **props)
    meter.root.add_child(body)
    view: View | None = None
    try:
        view = build(list(nodes), meter, body)
        for _ in range(3):  # a text lays out one pass after the box around it
            meter.advance(16)
        width = float(body.get("layout_width"))
        height = float(body.get("layout_height"))
    finally:
        if view is not None:
            view.dispose()
        body.destroy()
    if fixed_w is not None:
        width = fixed_w
    if fixed_h is not None:
        return Measured(width, fixed_h)
    scrolls = height > max_height + 0.5
    return Measured(width, min(height, max_height), scrolls)


def _border_props(style: Mapping[str, m.Value]) -> dict[str, Any]:
    """The tre properties of a Popup body's border and corners: they take part in its size."""
    out: dict[str, Any] = {}
    for key, (name, kind) in {
        "Corner_Radius": ("corner_radius", "radius"),
        "Border_Width": ("stroke_width", "number"),
        "Border_Color": ("stroke_color", "color"),
    }.items():
        value = style.get(key)
        if value is not None:
            out.update(convert.CONVERTERS[kind](value, (name,), ()))
    return out


@dataclass(frozen=True, slots=True)
class BodyLook:
    """What a Popup's own ``Style`` makes of its body: the transparent margin for the shadow,
    the fill, the shadows, and the corner and border properties."""

    bleed: Bleed
    fill: tuple[int, int, int, int] | None
    shadows: list[tuple[Any, ...]]
    border: dict[str, Any]
    errors: tuple[BindError, ...] = ()

    def props(self) -> dict[str, Any]:
        top, right, bottom, left = self.bleed
        props: dict[str, Any] = {
            "margin_top": top,
            "margin_right": right,
            "margin_bottom": bottom,
            "margin_left": left,
            "shadows": self.shadows,
            **self.border,
        }
        if self.fill is not None:
            props["fill"] = self.fill
        return props


def body_look(popup: PopupDef, look: Look | None) -> BodyLook:
    errors: list[BindError] = []
    style = resolve_style(popup.style or {}, look, errors)
    shadows = style_shadows(style, (look.max_shadows if look else None) or DEFAULT_MAX)
    fill = style.get("Fill") or style.get("Background")
    bleed = style_bleed(style, shadows)
    return BodyLook(
        bleed,
        convert.color(fill, ("fill",))["fill"] if isinstance(fill, m.Color) else None,
        convert.shadows(shadows, ("shadows",))["shadows"],
        _border_props(style),
        tuple(errors),
    )


@dataclass(slots=True)
class PopupPlan:
    """One Popup of a Monitor on one output, expanded."""

    key: str  # the dotted path, with the output when the Monitor opens on several
    popup: PopupDef
    output: Output
    group: str  # "<Monitor>@<output>": a Popup opens only for a caller of its own group
    expanded: Expanded


@dataclass(frozen=True, slots=True)
class Caller:
    """What called a Popup (Module Context > Calling a popup): the module, the use, the surface
    that holds it, the anchor rectangle in that surface's coordinates and the ``data`` passed (a
    plain copy: it does not follow later changes). ``block`` is the id of the block the Popup
    opens beside."""

    module: str
    use: str
    surface: str
    rect: Rect
    data: Mapping[str, Any] | None = None
    block: str = ""

    def record(self, use: Use | None) -> dict[str, Any]:
        """What a slot in the Popup's content reads as ``caller`` (Popup > What the Popup Knows,
        Events and Actions > caller.data): the module, the use (its key, uid, name, monitor and
        params), the anchor rectangle, ``data`` (an empty mapping when none was passed) and
        ``source``, the opening block's id."""
        r = self.rect
        return {
            "module": self.module,
            "use": {
                "key": self.use,
                "uid": self.use.split("@", 1)[1] if "@" in self.use else "",
                "name": use.name if use is not None else "",
                "monitor": use.monitor if use is not None else "",
                "params": dict(use.params) if use is not None else {},
            },
            "rect": {"x": r.x, "y": r.y, "width": r.width, "height": r.height},
            "data": dict(self.data or {}),
            "source": self.block,
        }


@dataclass(slots=True)
class OpenPopup:
    plan: PopupPlan
    window: PopupWindow
    view: View | None
    live: LiveTree
    parent: Surface
    caller: Caller
    where: str
    opened: float
    body: TreNode | None = None
    closing: bool = False
    timer: Any = None  # the pending Exit_Delay timer of a tooltip
    size: tuple[int, int] = (0, 0)
    placed: tuple[int, int] | None = None
    attach: str = ""  # the side of the anchor it was asked to open on
    block: str | None = None  # the block of a tooltip's surface the pointer must be on
    record: Mapping[str, Any] | None = None  # the ``caller`` its content's slots read
    # a submenu: the Popup it hangs off and the block of that Popup it opened from; ``sub`` is the
    # one submenu this Popup has open (one at a time: opening another closes it)
    parent_op: OpenPopup | None = None
    item: str = ""
    sub: OpenPopup | None = None
    rest: Any = None  # the pending hover timer of a menu item (opens a submenu, closes one)
    # the block that had keyboard focus when the Popup opened from it, with whether its ring was
    # showing, and the view it is in: focus goes back to it when the Popup closes (Accessibility,
    # rule 12)
    opener: tuple[TreNode, bool, View] | None = None
    # the density level it was opened at (Popup own Density, else its opener's, else the surface's);
    # None is the app density. A submenu's opener is a block of this Popup
    level: str | None = None

    @property
    def popup(self) -> PopupDef:
        return self.plan.popup


class _Hover:
    """A pointer hook on a block that has a tooltip. It is identified by the surface and block so
    that a rebuilt tree is hooked once."""

    __slots__ = ("block", "popups", "surface")

    def __init__(self, popups: Popups, surface: str, block: str) -> None:
        self.popups, self.surface, self.block = popups, surface, block

    def focus(self, visible: bool) -> None:
        """Keyboard focus (with a ring) shows the tooltip at once; losing it ends it."""
        if not visible:
            self.popups.blur(self.surface, self.block)
        self.popups.hover(self.surface, self.block, visible, immediate=True)

    def enter(self) -> None:
        self.popups.hover(self.surface, self.block, True)

    def leave(self) -> None:
        self.popups.hover(self.surface, self.block, False)


class Popups:
    """The Popups of a running shell: their plans, the one that is open and the tooltip timers."""

    def __init__(self, manager: SurfaceManager) -> None:
        self._m = manager
        self.plans: dict[tuple[str, str], PopupPlan] = {}
        self.current: OpenPopup | None = None
        # what a tooltip did and why, newest last: ``(opened, why)``, why ``hover`` or ``focus`` for
        # an open and the close's reason for a close (an observation for tests; nothing reads it)
        self.tooltip_log: deque[tuple[bool, str]] = deque(maxlen=64)
        self._open_why = "hover"
        self._suppressed: tuple[str, str] | None = (
            None  # a tooltip dismissed until the pointer leaves
        )
        self._meter: Window | None = None
        self._swallow: tuple[str, str] | None = None  # the click that closed a popup is its own
        self._swallow_timer: Any = None
        self._enter_timer: Any = None
        self._hovered: tuple[str, str] | None = None  # (surface key, block id) the pointer is on
        self._create: Callable[..., PopupWindow] | None = None

    # -- planning -----------------------------------------------------------------------------

    def plan(
        self,
        shell: ShellDef,
        modules: Mapping[str, ModuleDef],
        look: Look | None,
        outputs: Sequence[Output],
        uid_of: Callable[[str], str],
        assign: Callable[..., list[tuple[Any, list[int]]]],
        panels: set[str],
        shown: Sequence[Use] = (),
    ) -> tuple[list[PopupPlan], list[Use]]:
        """Expand each Popup of each Monitor for each output the Monitor opens on. ``modules`` are
        the module definitions with the stylesheet's rules already folded in. ``shown`` are the
        uses of the Bars, Panels and Frames: an output that shows a module with shipped Popups
        (``schema.default_popups``) gets them, unless the Monitor writes a Popup of that name."""
        from tess_shell.surfaces.manager import is_default  # it imports this module

        rules = look.rules if look else ()
        plans: list[PopupPlan] = []
        uses: list[Use] = []
        shipped, problems = default_popups(modules)
        for problem in problems:
            logger.error(problem)
        for monitor, indices in assign(shell.monitors, outputs):
            written = {p.name for p in monitor.popups}
            for i in indices:
                suffix = f"@{outputs[i].name}" if is_default(monitor) else ""
                here = {u.module for u in shown if u.monitor == outputs[i].name}
                added = [
                    p
                    for module, popups in shipped.items()
                    if module in here
                    for p in popups
                    if p.name not in written
                ]
                for popup in [*monitor.popups, *added]:
                    path = f"{shell.name}.{monitor.name}{suffix}.{popup.name}"
                    expanded = expand(
                        apply_rules(popup.children, rules),
                        path,
                        modules,
                        uid_of,
                        outputs[i].name,
                        rules,
                        mark_roots=True,  # a module inside the Popup can open a submenu beside it
                        in_popup=True,
                    )
                    _check_close_targets(expanded, panels)
                    uses.extend(expanded.uses)
                    plans.append(
                        PopupPlan(
                            path, popup, outputs[i], f"{monitor.name}@{outputs[i].name}", expanded
                        )
                    )
        return plans, uses

    def set_plans(self, plans: Sequence[PopupPlan]) -> None:
        """The plans of the running shell. An open Popup is closed: it was built from the old."""
        self.close_current("reloaded")
        self.plans = {(p.group, p.popup.name): p for p in plans}

    def merge_plans(self, plans: Sequence[PopupPlan]) -> None:
        """The plans after a monitor came or went. An open Popup stays open: it keeps its own
        plan, and closes with its parent surface when that closes."""
        self.plans = {(p.group, p.popup.name): p for p in plans}

    def uses(self) -> dict[str, Use]:
        return {u.key: u for p in self.plans.values() for u in p.expanded.uses}

    # -- the module API -----------------------------------------------------------------------

    def call(
        self,
        module: str,
        use: str | None,
        name: str,
        data: Mapping[str, Any] | None,
        anchor: tuple[float, float, float, float] | Rect | None = None,
    ) -> None:
        """``ctx.popup(name, data)``: open the Popup beside the calling use, or beside ``anchor``
        (a rectangle in output coordinates: the ``Event.rect`` of the click on one block of the
        use's own ``For`` entries), or close it when it is the open one (a toggle). A use inside
        an open Popup opens a submenu of that Popup.
        Errors are logged, never raised into the module."""
        found = self._holder(use) if use else None
        if found is None or use is None:
            logger.error(
                f"{module}: ctx.popup({name!r}): the use {use} is on no open surface, so the "
                "Popup has no parent"
            )
            return
        surface, node_id, parent = found
        how = f"ctx.popup({name!r})"
        if anchor is not None and not isinstance(anchor, Rect):
            anchor = Rect(*anchor)
        self.request(module, use, surface, node_id, None, name, data, "toggle", parent, how, anchor)

    def request(
        self,
        module: str,
        use: str,
        surface: Surface,
        node_id: str,
        node: TreNode | None,
        name: str,
        data: Mapping[str, Any] | None,
        mode: str,
        parent: OpenPopup | None = None,
        how: str = "",
        anchor: Rect | None = None,
    ) -> None:
        """Open the Popup ``name`` beside a block (``mode`` ``show``: only when it is not open
        from there, ``toggle``: or close it). ``node_id`` names the block, ``node`` is the block
        when it has no id. ``parent`` is the Popup the block is in: the new one is its submenu, and
        with no ``data`` of its own it inherits the parent's ``caller.data``."""
        assert surface.planned is not None
        plan = self.plans.get((surface.planned.group, name))
        if plan is None:
            names = sorted(n for g, n in self.plans if g == surface.planned.group)
            close = difflib.get_close_matches(name, names, n=3, cutoff=0.5)
            hint = (
                f"did you mean {', '.join(close)}?"
                if close
                else ("the Popups here: " + (", ".join(names) or "none"))
            )
            logger.error(
                f"{module}: {how or 'Show ' + name}: no Popup named {name} on Monitor "
                f"{surface.planned.group} ({hint})"
            )
            return
        if parent is not None and not data:
            # a submenu with no data of its own reads the ``caller.data`` of the Popup that opened
            # it (Events and Actions > caller.data); a copy, so neither can change the other
            data = parent.caller.data
        try:
            copy = copy_plain(data or {}, "data")
        except ValueError as exc:
            logger.error(f"{module}: {how or 'Show ' + name}: {exc}; the Popup was not opened")
            return
        who = use or node_id
        current = parent.sub if parent is not None else self.current
        if current is not None and current.plan is plan and current.caller.use == who:
            if mode == "toggle":
                self.close(current, "toggled")
            return
        if self._swallow == (name, who):  # the click that closed this popup was this one
            self._swallow = None
            logger.debug(f"Popup {name}: the click that closed it is not a call to open it again")
            return
        self.open(plan, surface, node_id, who, module, None, copy, parent, node, anchor)

    def close_named(self, name: str | None = None) -> None:
        """``ctx.close_popup(name)``: close the open Popup (the named one, if a name is given)."""
        cur = self.current
        if cur is not None and (name is None or cur.popup.name == name):
            self.close(cur, "closed by a call")

    def update_data(self, name: str, data: Mapping[str, Any]) -> bool:
        """``ctx.update_popup(name, data)``: the open Popup ``name`` and the submenus open from it
        read ``data`` as their ``caller.data`` from now on: the content is resolved again and
        diffed into the open window (its size stays). A bad ``data`` is logged and changes
        nothing. False when the Popup is not open."""
        chain = [op for op in self.chain() if not op.closing and op.view is not None]
        if not chain or chain[0].popup.name != name:
            return False
        try:
            copy = copy_plain(data, "data")
        except ValueError as exc:
            logger.error(f"ctx.update_popup({name!r}): {exc}; the Popup keeps its data")
            return True
        for op in chain:
            op.caller = replace(op.caller, data=copy)
            op.record = op.caller.record(self._m._all_uses.get(op.caller.use))
            op.live.caller = op.record
            assert op.view is not None
            self._rebuild(op)
        return True

    def _rebuild(self, op: OpenPopup) -> None:
        """Resolve the content again into the open window; a list row that had the focus keeps
        it."""
        assert op.view is not None
        held = op.view.row_focus()
        try:
            op.view.rebuild(op.live.resolve(op.plan.expanded))
        except BindFailed as failed:
            for error in failed.errors:
                logger.warning(f"{error.origin}: {error.message}; the Popup keeps what it shows")
        if held is not None:
            op.view.keep_row_focus(held)

    def is_open(self, name: str) -> bool:
        """Is the Popup ``name`` open now, as the outermost one or as a submenu?"""
        return any(op.popup.name == name and not op.closing for op in self.chain())

    def _holder(self, use: str) -> tuple[Surface, str, OpenPopup | None] | None:
        """The open surface (or open Popup, for a submenu) that holds ``use``, the id of the
        use's first root block, and the Popup the use is in (``None`` on a surface)."""
        for op in self.chain():
            node_id = op.plan.expanded.roots.get(use)
            if node_id is not None and op.view is not None and not op.closing:
                return op.parent, node_id, op
        for s in self._m.every_surface():
            if s.window is None or s.view is None or s.hidden:
                continue
            node_id = s.expanded.roots.get(use)
            if node_id is not None:
                return s, node_id, None
        return None

    def lives(self) -> list[LiveTree]:
        """The live trees of the open Popups: the uses their entries made are alive."""
        return [op.live for op in self.chain() if not op.closing]

    def chain(self) -> list[OpenPopup]:
        """The open Popup and its submenus, outermost first."""
        out: list[OpenPopup] = []
        op = self.current
        while op is not None:
            out.append(op)
            op = op.sub
        return out

    # -- opening ------------------------------------------------------------------------------

    def rect_of(self, surface: Surface, node_id: str) -> Rect | None:
        """Where tre laid out the block ``node_id`` of ``surface``, in the surface's window."""
        return self.rect_of_node(surface.view.nodes.get(node_id) if surface.view else None)

    @staticmethod
    def rect_of_node(node: TreNode | None) -> Rect | None:
        """Where tre laid out ``node``, in its window."""
        if node is None:
            return None
        x, y, w, h = (
            float(node.get(k)) for k in ("layout_x", "layout_y", "layout_width", "layout_height")
        )
        if w <= 0 and h <= 0:
            return None
        return Rect(x, y, w, h)

    @staticmethod
    def _level(
        popup: PopupDef,
        surface: Surface,
        holder: View | None,
        found: TreNode | None,
        parent: OpenPopup | None,
    ) -> str | None:
        """The density a Popup opens at (ADR-0029): its own ``Density``, else the effective
        density of the block it opens from (the cascade of the blocks above it), else that of the
        Popup it is a submenu of, else its surface's own, else ``None``: the app density."""
        if popup.density is not None:
            return popup.density
        if holder is not None and found is not None:
            for entry in holder._flat():
                if entry.tre == found:
                    value = entry.typed.props.get("Density")
                    if isinstance(value, m.Enum):
                        return value.name.lower()
                    break
        if parent is not None:
            return parent.level
        bar = surface.planned.bar if surface.planned is not None else None
        return getattr(bar, "density", None)

    def open(
        self,
        plan: PopupPlan,
        surface: Surface,
        node_id: str,
        use: str,
        module: str,
        expanded: Expanded | None = None,
        data: Mapping[str, Any] | None = None,
        parent: OpenPopup | None = None,
        node: TreNode | None = None,
        given: Rect | None = None,
        tooltip: bool = False,
    ) -> OpenPopup | None:
        """Open ``plan`` beside the block ``node_id`` of ``surface`` (or the block ``node``, which
        has no id). ``expanded`` is the content when it is not the plan's own (an inline tooltip).
        With a ``parent`` Popup the block is one of its blocks and the new Popup is its submenu:
        it opens to the right of the block (the compositor flips it to the left when there is no
        room) and any other submenu of the parent closes."""
        from tess_re import PopupWindow

        popup, where = plan.popup, f"{plan.popup.name or 'tooltip'} on {plan.output.name}"
        if parent is None:
            self.close_current("replaced")
        elif parent.sub is not None:
            self.close(parent.sub, "replaced")
        assert surface.window is not None and surface.planned is not None
        holder = parent.view if parent is not None else surface.view
        found = node if node is not None else (holder.nodes.get(node_id) if holder else None)
        rect = self.rect_of_node(found)
        if given is not None and parent is None:
            # a rectangle the module was given (output coordinates): in this surface's window
            home = surface_rect(
                surface.geometry, (surface.planned.output.width, surface.planned.output.height)
            )
            rect = Rect(given.x - home.x, given.y - home.y, given.width, given.height)
        if rect is None:
            logger.warning(f"Popup {where}: the caller has no laid-out rectangle yet; not opened")
            return None
        look = self._m.look
        shape = body_look(popup, look)
        for error in shape.errors:
            logger.warning(f"{error.origin}: {error.message}")
        caller = Caller(module, use, surface.key, rect, data, node_id)
        record = caller.record(self._m._all_uses.get(use))
        level = self._level(popup, surface, holder, found, parent)
        content = expanded or plan.expanded
        live = self._m.new_live(
            self._m._all_uses,
            popup,
            density=level,
            caller=record,
            entries=content.entries,
            # a tooltip written inside a module reads the params its call gave that module
            inherited_params=surface.live.dynamic_params if expanded is not None else None,
        )
        nodes = live.resolve(content)
        if tooltip and tooltip_is_blank(nodes):
            self._m.settle_dynamic()  # the uses its entries made end with it
            return None  # no card, no timer left behind: a tooltip with no text is not shown
        try:
            size = measure(
                self._meter_window(),
                nodes,
                popup,
                shape.border,
                plan.output.height,
            )
        except BindFailed as failed:
            _log_errors(failed.errors)
            logger.error(f"Popup {where} is not opened: its contents did not bind")
            self._m.settle_dynamic()  # the uses its entries made end with it
            return None
        for axis, value in (("width", size.width), ("height", size.height)):
            if value <= 0:
                logger.warning(
                    f"Popup {where}: its content is {value:g} px {axis}: a Text in a Popup with "
                    f"AUTO {axis} needs Height: AUTO (and Width: AUTO) to take its own size"
                )
        top, right, bottom, left = shape.bleed
        width = max(math.ceil(size.width), 1)
        height = max(math.ceil(size.height), 1)
        surface_size = (width + left + right, height + top + bottom)
        parent_rect = surface_rect(
            surface.geometry, (surface.planned.output.width, surface.planned.output.height)
        )
        # tre 0.6.3 takes the popup proper as ``geometry``: the compositor places, flips and slides
        # the body and ignores the transparent shadow margin around it (TRE-REQ-007), so the
        # placement is that of a popup with no margin
        if parent is None:
            attach = choose_attach(
                popup.attach,
                popup.adjust,
                Rect(parent_rect.x + rect.x, parent_rect.y + rect.y, rect.width, rect.height),
                (width, height),
                popup.gap,
                (surface.planned.output.width, surface.planned.output.height),
            )
        else:  # beside the item: the compositor flips it to the left when the right is full
            attach = "RIGHT"
        adjust = popup.adjust if parent is None else ("flip_x", "slide_y")
        anchor, gravity, offset = placement(attach, popup.alignment, popup.gap)
        factory = self._create or PopupWindow
        anchor_rect = (
            round(rect.x),
            round(rect.y),
            max(round(rect.width), 1),
            max(round(rect.height), 1),
        )
        kwargs: dict[str, Any] = {
            "size": surface_size,
            "anchor_rect": anchor_rect,
            "anchor": anchor,
            "gravity": gravity,
            "constraint_adjustment": adjust,
            "offset": offset,
            "grab": popup.focus,
        }
        if any(shape.bleed):
            kwargs["geometry"] = (left, top, width, height)
            # a click in the shadow margin reaches the window below (tre 0.6.5, TRE-REQ-014)
            kwargs["input_region"] = "geometry"
            # keep the body off the output's edge when the compositor flips or slides it; taken from
            # the shadow room around it (a design choice: 8 px, tre 0.6.12 edge_margin)
            kwargs["edge_margin"] = EDGE_MARGIN
        try:
            window = factory(parent.window if parent is not None else surface.window, **kwargs)
        except (ValueError, RuntimeError) as exc:  # a bad size, or no compositor
            logger.error(f"Popup {where} is not opened: {exc}")
            self._m.settle_dynamic()
            return None
        body = window.create("box", flex_grow=1, align_self="stretch", **shape.props())
        window.root.add_child(body)
        if self._fades(popup):  # it opens by fading in
            window.root.set(opacity=0.0)
            window.root.animate("opacity", 1.0, int(popup.duration), FADE_IN)
        op = OpenPopup(
            plan,
            window,
            None,
            live,
            surface,
            caller,
            where,
            time.monotonic(),
            body,
            size=surface_size,
            attach=attach,
            record=record,
            parent_op=parent,
            item=node_id,
            level=level,
        )
        try:
            op.view = self._build_content(window, body, nodes, size.scrolls)
        except BindFailed as failed:
            _log_errors(failed.errors)
            logger.error(f"Popup {where} is not opened: its contents did not bind")
            window.close()
            self._m.settle_dynamic()
            return None
        op.view.row_keys = popup.focus
        op.view.sink = lambda h, k, raw, op=op: self._dispatch(op, h, k, raw)
        op.view.menu_sink = lambda event, block, opens, op=op: self.menu_event(
            op, event, block, opens
        )
        self._listen(op)
        if popup.focus and holder is not None and found is not None:
            held = holder.focus_holder(found)  # the block it was opened from, if it has focus
            if held is not None:
                ring = holder.ring_shown(held)
                op.opener = (held, ring, holder)
                if ring:  # opened from the keyboard: the Popup's first Tab stop takes the focus
                    op.view.focus_first()
        # a dialog (the calendar, the note pad) takes the focus when it opens, however it was
        # opened: its keys must work at once, and a Tab starts from its first stop
        if popup.focus and any(r.get("role") == "dialog" for r in op.view.roots):
            op.view.focus_first()
        if parent is not None:
            parent.sub = op
            if parent.view is not None:
                parent.view.set_expanded(node_id, True)
        else:
            self.current = op
        self._m.add_window(window)
        logger.info(
            f"Popup {where} opened beside {module} {use}: body {width}x{height} "
            f"on {attach}"
            + (f" (no room on {popup.attach})" if attach != popup.attach else "")
            + f", anchor {anchor} gravity {gravity} offset {offset}, "
            f"{'focus' if popup.focus else 'no focus'}"
        )
        self._m.settle_dynamic()  # what the modules sent for the entries' new uses
        return op

    def _build_content(
        self, window: PopupWindow, body: TreNode, nodes: Sequence[Any], scrolls: bool
    ) -> View:
        """Bind the content under the body; under a vertical scroll view when it is taller than
        the popup may be (Popup > Size: content beyond ``Max_Height`` scrolls)."""
        if not scrolls:
            return build(list(nodes), window, body)
        view = window.create(
            "scroll_view",
            orientation="vertical",
            flex_grow=1,
            align_self="stretch",
            **self._scrollbar_props(),
        )
        content = window.create("box", flex_direction="vertical", align_self="stretch")
        view.add_child(content)
        body.add_child(view)
        return build(list(nodes), window, content)

    def _scrollbar_props(self) -> dict[str, Any]:
        """The spec's scrollbar for the popup's own scroll view: what a ``ScrollBox`` block gets
        from the look (``scrollbar_style``), as tre properties."""
        row = BLOCKS["ScrollBox"].style
        props: dict[str, Any] = {}
        for key, value in scrollbar_style(self._m.look).items():
            key_row = row[key]
            props.update(CONVERTERS[key_row.convert](value, key_row.tre, key_row.choices))
        return props

    def _meter_window(self) -> Window:
        if self._meter is None:
            import tess_re

            self._meter = tess_re.Window(PROBE, PROBE, decorations=False)
            self._meter.root.set(padding_left=0, padding_right=0, padding_top=0, padding_bottom=0)
        return self._meter

    def _listen(self, op: OpenPopup) -> None:
        w = op.window
        popup = op.popup
        w.on("configure", lambda e, op=op: self._configured(op, e))
        w.on("closed", lambda e, op=op: self._closed(op, str(getattr(e, "reason", ""))))
        if popup.focus:
            # Escape ends a focused popup; tre's grab should do it, and on KWin it did not
            w.root.on("key_down", lambda e, op=op: self._key(op, e))
        if popup.close_on_exit and op.body is not None:
            # the pointer crossing from the caller into the popup keeps a tooltip open
            op.body.on("pointer_enter", lambda _e, op=op: self._popup_enter(op))
            op.body.on("pointer_leave", lambda _e, op=op: self._popup_leave(op))

    def _key(self, op: OpenPopup, event: Any) -> None:
        key = getattr(event, "key", None)
        logger.debug(f"Popup {op.where}: key {key}")
        if copy_selection(op.window, event):  # Ctrl+C on a selected Text
            return
        if key == "escape":  # the innermost level closes: a submenu alone, the root with focus back
            self.close(op, "escape")
        elif isinstance(key, str) and plain(event) and not op.closing and op.view is not None:
            self._menu_key(op, key)

    def _menu_key(self, op: OpenPopup, key: str) -> None:
        """The keys of a menu (Standard Modules > Keyboard Operation): Up and Down move the lit
        row (round the ends), Home and End go to the first and the last, Enter and Space run the
        row (a row with a submenu opens it), Right opens the submenu of the lit row and Left
        closes this one when it is a submenu. A submenu opened from the keyboard takes the focus
        and lights its first row."""
        assert op.view is not None
        rows = op.view.menu_rows()
        if not rows:
            if key in ("arrow_up", "arrow_down"):
                op.view.move_row(1 if key == "arrow_down" else -1)
            return
        lit = op.view.marked_row()
        at = next((i for i, row in enumerate(rows) if row is lit), None)
        if key in ("arrow_down", "arrow_up", "home", "end"):
            if key == "home" or (key == "arrow_down" and at is None):
                to = 0
            elif key == "end" or (key == "arrow_up" and at is None):
                to = len(rows) - 1
            else:
                assert at is not None
                to = (at + (1 if key == "arrow_down" else -1)) % len(rows)
            op.view.mark_row(rows[to])
        elif key in ("enter", "space", "arrow_right") and lit is not None:
            ctl = op.view.controls.get(lit.tre) if lit.tre is not None else None
            opens = getattr(ctl, "opens", "")
            if key == "arrow_right":
                if opens:
                    self._open_item(op, lit.typed.name or "", opens)
                    self._enter_submenu(op)
            else:
                op.view.activate(lit)
                if opens:
                    self._enter_submenu(op)
        elif key == "arrow_left" and op.parent_op is not None:
            self.close(op, "left")

    def _enter_submenu(self, op: OpenPopup) -> None:
        """The submenu ``op`` has just opened from the keyboard takes the focus and lights its
        first row."""
        sub = op.sub
        if sub is None or sub.view is None or sub.closing:
            return
        sub.view.focus_first()
        rows = sub.view.menu_rows()
        if rows:
            sub.view.mark_row(rows[0])

    def _configured(self, op: OpenPopup, event: Any) -> None:
        x, y = int(getattr(event, "x", 0)), int(getattr(event, "y", 0))
        op.placed = (x, y)
        c = op.caller.rect
        w, h = op.size
        mid_x, mid_y = x + w / 2, y + h / 2
        flipped = (
            (op.attach == "BOTTOM" and mid_y < c.y)
            or (op.attach == "TOP" and mid_y > c.bottom)
            or (op.attach == "RIGHT" and mid_x < c.x)
            or (op.attach == "LEFT" and mid_x > c.right)
        )
        logger.info(
            f"Popup {op.where} placed at {x},{y} size {int(event.width)}x{int(event.height)}"
            + (" (the compositor flipped it)" if flipped else "")
        )

    # -- closing ------------------------------------------------------------------------------

    def close(self, op: OpenPopup, why: str) -> None:
        """Close ``op`` now: it is no longer the open popup, its window closes on the loop's next
        turn (``closed`` then arrives with the reason ``app``)."""
        if op.closing:
            return
        op.closing = True
        if op.timer is not None:
            op.timer.cancel()
            op.timer = None
        self._unlink(op, why)
        if op.block is not None and not op.popup.focus:
            self.tooltip_log.append((False, why))
        logger.info(f"Popup {op.where} closing ({why})")
        if self._fades(op.popup) and why != "dismissed":
            # it fades out and the window closes when the fade ends (tre keeps it until then)
            try:
                op.window.root.animate(
                    "opacity", 0.0, int(op.popup.duration), FADE_OUT, lambda: self._shut(op)
                )
            except Exception:  # the window may be gone already
                logger.debug(f"Popup {op.where}: the fade could not start", exc_info=True)
                self._shut(op)
        else:
            self._shut(op)
        self._free(op)

    def _fades(self, popup: PopupDef) -> bool:
        """Whether ``popup`` fades: it asks for FADE and the desktop does not ask for reduced
        motion (Motion > Reduced motion)."""
        look = self._m._look
        if popup.animation != "FADE" or popup.duration <= 0:
            return False
        return not (look is not None and look.appearance.reduced_motion)

    def _shut(self, op: OpenPopup) -> None:
        try:
            op.window.close()
        except Exception:  # the window may be gone already
            logger.debug(f"Popup {op.where}: close raised", exc_info=True)

    def _unlink(self, op: OpenPopup, why: str) -> None:
        """``op`` is closing: its submenu closes first (xdg-shell wants the innermost popup to go
        first; tre does not close a submenu with its parent), and its parent forgets it."""
        if op.rest is not None:
            op.rest.cancel()
            op.rest = None
        if op.sub is not None:
            self.close(op.sub, "its parent closed")
        if op.parent_op is not None and op.parent_op.sub is op:
            op.parent_op.sub = None
            if op.parent_op.view is not None:
                op.parent_op.view.set_expanded(op.item, False)
        if self.current is op:
            self.current = None

    def close_current(self, why: str) -> None:
        if self.current is not None:
            self.close(self.current, why)

    def _free(self, op: OpenPopup) -> None:
        if op.view is not None:
            op.view.dispose()
            op.view = None
        op.closing = True
        op.live.release()
        self._m.settle_dynamic()  # the uses made for its entries end with it
        opener, op.opener = op.opener, None
        if opener is not None:  # focus goes back to the block the Popup was opened from
            node, ring, view = opener
            view.restore_focus(node, ring)

    def _closed(self, op: OpenPopup, reason: str) -> None:
        """tre's ``closed``: the compositor dismissed it (``dismissed``), the parent was not open
        (``failed``), or this shell closed it (``app``)."""
        if op.timer is not None:
            op.timer.cancel()
            op.timer = None
        self._unlink(op, reason)
        self._free(op)
        op.closing = True
        logger.info(f"Popup {op.where} closed ({reason})")
        # tre keeps the window object for good: take the shell's listeners and nodes off it, or it
        # keeps this OpenPopup, its content tree and its LiveTree
        free_window(op.window)
        if reason == "failed":
            logger.warning(
                f"Popup {op.where}: tre closed it with reason failed: its parent "
                f"{op.parent.name} was not open; called by {op.caller.module} {op.caller.use}"
            )
        elif reason == "dismissed" and op.popup.focus:
            ms = (time.monotonic() - op.opened) * 1000
            if ms < GRAB_DENIED_MS:
                logger.warning(
                    f"Popup {op.where} was dismissed {ms:.0f} ms after it opened: the compositor "
                    "may have denied its grab (a grab needs a fresh user action: open a focused "
                    "Popup from a click or key, or write Focus: false)"
                )

    def parent_closed(self, surface: Surface) -> None:
        """A surface closed or hid: a Popup hanging off it closes with it."""
        cur = self.current
        if cur is not None and cur.parent is surface:
            self.close(cur, "its parent closed")
        if self._hovered is not None and self._hovered[0] == surface.key:
            self._hovered = None  # a tooltip waiting for its delay is not opened
            self._cancel_enter()

    # -- dismissal by a click on the shell's own surfaces --------------------------------------

    def surface_pointer_down(self) -> None:
        """A button went down on one of the shell's surfaces. tre delivers that click to the
        surface, not to the popup's grab, so a focused Popup closes here. The ``click`` that
        follows may be the call that opened the popup: it must not open it again."""
        self._swallow = None
        self.dismiss_tooltip("a press")
        cur = self.current
        if cur is None or not cur.popup.focus:
            return
        self._swallow = (cur.popup.name, cur.caller.use)
        self.close(cur, "a click on a surface")
        if self._swallow_timer is not None:
            self._swallow_timer.cancel()
        self._swallow_timer = (
            cur.parent.window.after(SWALLOW_MS, self._forget_swallow)
            if (cur.parent.window is not None)
            else None
        )

    def dismiss_tooltip(self, why: str) -> None:
        """A press, Escape or a scroll: the tooltip that is open, or waiting for its delay, goes
        and does not come back until the pointer has left its block and entered again (Tooltip >
        AC-TIP-5 to 7, ADR-0011). A focused Popup is not a tooltip and is left alone."""
        cur = self.current
        if cur is not None and not cur.popup.focus and cur.block is not None:
            self._suppressed = (cur.caller.surface, cur.block)
            self.close(cur, why)
        elif self._enter_timer is not None and self._hovered is not None:
            self._suppressed = self._hovered
            self._cancel_enter()

    def dismiss_tooltip_of_focused(self, why: str) -> None:
        """Enter or Space: the open tooltip goes when its block has keyboard focus (the key
        activates the block; the key itself is not consumed)."""
        cur = self.current
        if cur is None or cur.popup.focus or cur.block is None:
            return
        surface = next((s for s in self._m.every_surface() if s.key == cur.caller.surface), None)
        wire = surface.view.wires.get(cur.block) if surface and surface.view else None
        if wire is not None and wire.tre is not None and wire.tre.get("focused"):
            self.dismiss_tooltip(why)

    def window_focus_lost(self, name: str) -> None:
        """The surface ``name`` lost the keyboard focus: its open tooltip is removed, and it does
        not come back until the pointer has left and entered again."""
        cur = self.current
        if cur is None or cur.popup.focus or cur.block is None:
            return
        surface = next((s for s in self._m.every_surface() if s.key == cur.caller.surface), None)
        if surface is not None and surface.name == name:
            self.dismiss_tooltip("the window lost focus")

    def _forget_swallow(self) -> None:
        self._swallow = None
        self._swallow_timer = None

    # -- tooltips -----------------------------------------------------------------------------

    def watch(self, view: View, planned: Planned) -> None:
        """Hook the pointer on every block of a surface's tree that has a tooltip (once each)."""
        for block in planned.expanded.tooltips:
            wire = view.wires.get(block)
            if wire is None:
                continue
            if not any(isinstance(getattr(h, "__self__", None), _Hover) for h in _hooks(wire)):
                hover = _Hover(self, planned.key, block)
                wire.add_hook("enter", hover.enter, always=True)
                wire.add_hook("leave", hover.leave, always=True)
                wire.focus_hooks.append(hover.focus)
                if wire.tre is not None and wire.tre.get("focusable"):
                    wire.listen_focus()

    def _tooltip_plan(
        self, surface: Surface, block: str, tip: ExpandedTooltip
    ) -> tuple[PopupPlan, Expanded | None] | None:
        """The plan a tooltip opens and the content to build when it is not the plan's own."""
        assert surface.planned is not None
        group = surface.planned.group
        if tip.ref.name is not None:
            plan = self.plans.get((group, tip.ref.name))
            if plan is None:
                logger.error(
                    f"{tip.ref.origin}: Tooltip names {tip.ref.name}, which is no Popup of "
                    f"Monitor {group}"
                )
            return (plan, None) if plan is not None else None
        popup: PopupDef = tip.ref.popup
        plan = PopupPlan(
            f"{surface.key}/{block}/tooltip",
            popup,
            surface.planned.output,
            group,
            Expanded(nodes=tip.nodes, owner=surface.expanded.owner, entries=tip.entries),
        )
        return plan, plan.expanded

    def hover(self, surface_key: str, block: str, entered: bool, immediate: bool = False) -> None:
        """The pointer entered or left ``block`` of a surface that has a tooltip on it
        (``immediate``: keyboard focus came or went, which shows the tooltip with no delay)."""
        surface = next((s for s in self._m.every_surface() if s.key == surface_key), None)
        tip = surface.expanded.tooltips.get(block) if surface else None
        if surface is None or tip is None or surface.window is None:
            return
        key = (surface_key, block)
        if not entered and self._suppressed == key:
            self._suppressed = None  # it may show again when the pointer comes back
        if entered:
            self._hovered = key
            self._cancel_enter()
            if self._suppressed == key:
                return  # dismissed by a press, Escape or a scroll: not again until it left
            cur = self.current
            if cur is not None:
                if cur.caller.surface == surface_key and cur.block == block:
                    if cur.timer is not None:  # back on the block: it stays open
                        cur.timer.cancel()
                        cur.timer = None
                    return
                if cur.popup.focus or cur.block is None:
                    return  # a focused Popup is open: a tooltip never opens over it
                self.close(cur, "the pointer moved to another block")
            wire = surface.view.wires.get(block) if surface.view is not None else None
            if wire is not None and wire.tooltip_gate is not None and not wire.tooltip_gate():
                return  # the block says its tooltip has nothing to add now (a Marquee that scrolls)
            found = self._tooltip_plan(surface, block, tip)
            if found is None:
                return
            plan, content = found
            delay = 0 if immediate else plan.popup.enter_delay
            self._open_why = "focus" if immediate else "hover"
            self._enter_timer = surface.window.after(
                delay, lambda: self._open_tooltip(surface_key, block, plan, content)
            )
            return
        if self._hovered == key:
            self._hovered = None
        self._cancel_enter()
        cur = self.current
        if cur is not None and cur.block == block and cur.caller.surface == surface_key:
            self._arm_exit(cur)

    def blur(self, surface_key: str, block: str) -> None:
        """Keyboard focus left ``block``: its open tooltip is removed at once (Tooltip >
        Behavior: no grace period, the tip was the focus's)."""
        cur = self.current
        if cur is not None and cur.block == block and cur.caller.surface == surface_key:
            self._cancel_enter()
            self.close(cur, "focus left the block")

    def _cancel_enter(self) -> None:
        if self._enter_timer is not None:
            self._enter_timer.cancel()
            self._enter_timer = None

    def _open_tooltip(
        self, surface_key: str, block: str, plan: PopupPlan, content: Expanded | None
    ) -> None:
        self._enter_timer = None
        if self._hovered != (surface_key, block):
            return
        if self.current is not None:  # a focused Popup, or another tooltip, is open
            return
        surface = next((s for s in self._m.every_surface() if s.key == surface_key), None)
        if surface is None or surface.window is None or surface.hidden:
            return
        use = surface.expanded.owner.get(block, "")
        module = use.split("@", 1)[0] if use else ""
        op = self.open(plan, surface, block, use, module, content, tooltip=True)
        if op is not None:
            op.block = block
            self.tooltip_log.append((True, self._open_why))
            # the text is the trigger's accessible description, so a screen reader never needs the
            # tip itself (Tooltip > Accessibility, AC-TIP-19): hide it when the trigger carries the
            # text. A trigger with no description keeps its tip exposed: it is the only place the
            # text is
            wire = surface.view.wires.get(block) if surface.view is not None else None
            tre = wire.tre if wire is not None else None
            try:
                if tre is not None and str(tre.get("description") or ""):
                    op.window.root.set(a11y_hidden=True)
            except ValueError, RuntimeError:
                logger.debug("tooltip: the tip could not be hidden from AT", exc_info=True)

    def _arm_exit(self, op: OpenPopup) -> None:
        if not op.popup.close_on_exit or op.closing:
            return
        if op.timer is not None:
            op.timer.cancel()
        op.timer = (
            op.parent.window.after(op.popup.exit_delay, lambda: self._exit_due(op))
            if (op.parent.window is not None)
            else None
        )

    def _exit_due(self, op: OpenPopup) -> None:
        op.timer = None
        self.close(op, "the pointer left")

    def _popup_enter(self, op: OpenPopup) -> None:
        if op.timer is not None:
            op.timer.cancel()
            op.timer = None

    def _popup_leave(self, op: OpenPopup) -> None:
        if op.block != self._hovered_block():
            self._arm_exit(op)

    def _hovered_block(self) -> str | None:
        return self._hovered[1] if self._hovered else None

    # -- Show, Toggle and Hide on a Popup, and the menus -------------------------------------

    def owner_of(self, node: TreNode) -> tuple[Surface, OpenPopup | None] | None:
        """The surface that holds the block ``node`` and, when the block is in an open Popup, that
        Popup (``None`` on a surface)."""
        top = node
        while (above := top.parent()) is not None:
            top = above
        for op in self.chain():
            if op.window.root == top:
                return op.parent, op
        for s in self._m.every_surface():
            if s.window is not None and s.window.root == top:
                return s, None
        return None

    def run_named(self, handler: Handler, raw: Any) -> bool:
        """``Show``, ``Toggle`` or ``Hide`` whose Target is a Popup of the Monitor: ``Show`` and
        ``Toggle`` open it beside the block that raised the event, with the ``Data`` of the
        handler as ``caller.data`` (``Toggle`` closes it when it is open from there); ``Hide``
        closes it. Returns False when no Popup has that name (the caller reports it)."""
        name = handler.args.get("Target")
        if not any(n == name for _, n in self.plans):
            return False
        node = getattr(raw, "current", None) or getattr(raw, "target", None)
        found = self.owner_of(node) if node is not None else None
        if found is None:
            logger.warning(
                f"{handler.origin}: {handler.action} {name}: the block that raised the event is "
                "on no open surface; the Popup is not opened"
            )
            return True
        surface, parent = found
        if handler.action == "Hide":
            cur = self.current
            if cur is not None and cur.popup.name == name:
                self.close(cur, "hidden")
            return True
        data = {k[5:]: v for k, v in handler.args.items() if k.startswith("Data.")}
        use = self._m._all_uses.get(handler.use)
        self.request(
            use.module if use is not None else "",
            handler.use,
            surface,
            "",
            node,
            str(name),
            data,
            "show" if handler.action == "Show" else "toggle",
            parent,
            f"{handler.action} {name}",
        )
        return True

    def menu_event(self, op: OpenPopup, event: str, block: str, opens: str) -> None:
        """A menu item of the open Popup ``op`` (the block ``block``; ``opens`` is the Popup its
        submenu is, or empty) saw the pointer enter or leave or was clicked (Events and Actions >
        Menu and submenus): a submenu opens on a click and after the pointer rests on its item
        for ``OPEN_REST_MS``; the one that is open closes when the pointer rests on another item
        of the same menu for ``CLOSE_REST_MS``; a click on an item that opens nothing closes
        every level once its action has run."""
        if op.closing or op.view is None:
            return
        if op.rest is not None:
            op.rest.cancel()
            op.rest = None
        window = op.window
        if event == "enter":
            op.view.mark_row(None)  # the pointer is on a row: the keys' row gives way to it
            if opens:
                if op.sub is None or op.sub.item != block:
                    op.rest = window.after(OPEN_REST_MS, lambda: self._open_item(op, block, opens))
            elif op.sub is not None:
                op.rest = window.after(CLOSE_REST_MS, lambda: self._close_sub(op))
        elif event == "click":
            if opens:
                self._open_item(op, block, opens)
            else:
                root = op
                while root.parent_op is not None:
                    root = root.parent_op
                # after the item's own handler, which runs next in the same click
                window.after(1, lambda: self.close(root, "an item was chosen"))

    def _open_item(self, op: OpenPopup, block: str, opens: str) -> None:
        op.rest = None
        if op.closing or op.view is None:
            return
        # a block of an entry of a For has its prefix first (``for3.7/Row_0001/<use>/Root``): the
        # use is the part that is a use key, ``<Module>@<name>``
        parts = block.split("/")
        use = next((p for p in parts if "@" in p), parts[0])
        self.request(
            "MenuItem", use, op.parent, block, None, opens, {}, "show", op, f"submenu {opens}"
        )

    def _close_sub(self, op: OpenPopup) -> None:
        op.rest = None
        if op.sub is not None and not op.closing:
            self.close(op.sub, "the pointer rested on another item")

    # -- the content's events and values ------------------------------------------------------

    def _dispatch(self, op: OpenPopup, handler: Handler, key: str, raw: Any) -> None:
        """An event raised by a block of an open Popup: ``Close`` closes it, ``Run`` starts a
        command and closes it, ``Show``, ``Hide`` and ``Toggle`` act on a Panel, any other name is
        a module's ``@action``."""
        if handler.builtin:
            if handler.action == "Close":
                self.close(op, "closed by its content")
            elif handler.action == "Run":  # a confirmation: the command starts, the Popup is done
                self._m.run_builtin(handler, raw)
                self.close(op, "closed by the command it ran")
            elif handler.slots:  # the Data of Show: evaluated now, then the shell runs it
                self._m._dispatch(handler, key, raw, op.record)
            else:
                self._m.run_builtin(handler, raw)
            return
        self._m._dispatch(handler, key, raw, op.record)

    def on_change(self, changes: Sequence[Any]) -> None:
        """The store changed: the open Popup shows the new values (its size stays)."""
        for op in self.chain():
            if op.view is None or op.closing:
                continue
            result = op.live.apply_changes(list(changes))
            if result.rebuild:
                self._rebuild(op)
                continue
            for error in op.view.update(result.updates):
                logger.warning(f"{error.origin}: {error.message}")


def _hooks(wire: Wire) -> list[Callable[[], None]]:
    return [*wire.hooks.get("enter", ()), *wire.hooks.get("leave", ())]


def _log_errors(errors: Sequence[BindError]) -> None:
    for error in errors:
        logger.error(
            f"{error.origin}: {error.message}" + (f" ({error.hint})" if error.hint else "")
        )


def _check_close_targets(expanded: Expanded, panels: set[str]) -> None:
    """A shell action in a Popup names a Panel by ``Name``; ``Close`` names nothing."""
    from tess_shell.surfaces.manager import _handlers

    for h in _handlers(expanded.nodes):
        target = h.args.get("Target")
        if h.builtin and h.action != "Close" and target not in panels:
            expanded.errors.append(
                BindError(
                    f"{h.action}: no Panel named {target}", h.origin, "write the Name of a Panel"
                )
            )
