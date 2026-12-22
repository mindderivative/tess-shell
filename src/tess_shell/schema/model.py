"""What the shell schema produces from a shell file: monitors, Bars and typed block trees."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Literal, Protocol

import tess_dl

from tess_shell.binder.model import (
    ForNode,
    Handler,
    IfNode,
    Node,
    Origin,
    Shadows,
    Text,
    UseNode,
    Value,
)


@dataclass(frozen=True, slots=True)
class BarDef:
    name: str
    origin: Origin
    edge: str  # TOP, BOTTOM, LEFT, RIGHT
    width: Value
    height: Value
    layer: str = "TOP"
    alignment: str | None = None
    offset: float | None = None
    gap: float = 0
    reserve: bool = True
    min_width: float | None = None
    min_height: float | None = None
    max_width: float | None = None
    max_height: float | None = None
    keyboard: str = "NONE"  # NONE or ON_DEMAND: a click gives the Bar the keyboard
    keyboard_written: bool = False  # the file says ``Keyboard:`` (NONE then is a choice)
    density: str | None = None  # ``Density:`` of the surface, lower case; None: the shell's level
    shortcut_mode: Origin | None = None  # where ``Shortcut_Mode: true`` is written; None: false
    visible: bool = True  # ``Visible: false`` starts it hidden (UX TSH-051)
    padding: tuple[float, float, float, float] | None = (
        None  # ``Padding``: left, top, right, bottom
    )
    auto_hide: bool = False  # slides out when the pointer has left it for ``auto_hide_delay``
    auto_hide_delay: float = 1000.0  # ms
    animation: str = "SLIDE"  # SLIDE, FADE or NONE: how an Auto_Hide Bar goes out and comes back
    duration: float = 200.0  # milliseconds of that animation
    style: Mapping[str, Value] = None  # type: ignore[assignment]
    children: tuple[Node | UseNode | IfNode | ForNode, ...] = ()


@dataclass(frozen=True, slots=True)
class PeekDef:
    """A ``Peek { Size, Enter_Delay, Exit_Delay }`` (Frame > Strip: Expand, Contract, Peek): a
    melded Panel or a strip that rests as a sliver and comes out when the pointer stays on it.
    ``size`` is the pixels that show at rest, the delays are milliseconds."""

    size: float = 24
    enter_delay: float = 150
    exit_delay: float = 300
    origin: Origin | None = None
    trigger: str = "HOVER"  # HOVER, CLICK or DRAG: what opens it
    handle: str = "AUTO"  # AUTO, NONE, DOTS, BAR or CHEVRON: the icon on the tab
    slide_from: str | None = None  # a corner Panel only: TOP, RIGHT, BOTTOM or LEFT; None is Attach
    handle_opacity: float = 0.6  # 0 to 1: how bright the handle is at rest (hover raises it)


@dataclass(frozen=True, slots=True)
class PanelDef:
    """A ``Panel { }`` (Panel > Configuration): placed by ``Layer``, ``Anchor``, ``Inset``,
    ``Width`` and ``Height``. It has the fields of :class:`BarDef` the surface manager reads
    (``name``, ``origin``, ``layer``, ``style``, ``children``) plus its own."""

    name: str
    origin: Origin
    layer: str = "TOP"
    anchor: tuple[str, ...] = ()  # TOP, BOTTOM, LEFT, RIGHT; empty is floating (centerd)
    inset: tuple[float, float, float, float] = (0, 0, 0, 0)  # left, top, right, bottom
    width: Value = None  # type: ignore[assignment]
    height: Value = None  # type: ignore[assignment]
    max_width: float | None = None  # pixels; clamps an ``AUTO`` Width (M7i)
    max_height: float | None = None  # pixels; clamps an ``AUTO`` Height (M7i)
    keyboard: str = "NONE"
    keyboard_written: bool = False  # the file says ``Keyboard:``: NONE is then a choice
    density: str | None = None  # ``Density:`` of the surface, lower case; None: the shell's level
    input: str = "WHOLE"  # WHOLE, NONE or AUTO (Input_Region)
    visible: bool = True
    hide_after: float | None = None  # milliseconds
    padding: tuple[float, float, float, float] | None = (
        None  # ``Padding``: left, top, right, bottom
    )
    style: Mapping[str, Value] = None  # type: ignore[assignment]
    children: tuple[Node | UseNode | IfNode | ForNode, ...] = ()
    # attached to a target by name (Panel > Attachment Geometry); Anchor and Inset then give way
    attach_to: str | None = None
    meld: bool = False  # drawn inside the Frame it is attached to (hosted melding)
    depth: Value = None  # type: ignore[assignment]  # melded: the extent away from the Frame's edge
    length: Value = None  # type: ignore[assignment]  # melded: the extent along the Frame's edge
    attach: str | None = None  # LEFT, RIGHT, TOP, BOTTOM: the target's edge the Panel meets
    gap: float = 0  # pixels between the Panel and the target
    alignment: str = "CENTER"  # START, CENTER, END along the shared edge
    movable: bool = False  # the pointer can move it; the position is saved (Panel > Position)
    animation: str = "NONE"  # SLIDE, FADE or NONE: how it appears and disappears
    peek: PeekDef | None = None  # melded only: rests as a tab of ``Size`` pixels (see PeekDef)
    content_fade: bool = True  # melded: the content's opacity follows the slide's progress
    shortcut_mode: Origin | None = None  # where ``Shortcut_Mode: true`` is written; None: false
    duration: float = 200  # milliseconds of the animation
    handlers: Mapping[str, Handler] = field(default_factory=dict)  # ``On_Open`` -> handler
    shortcut: Text | None = None  # ``Shortcut``: the canonical key string, where it is written


@dataclass(frozen=True, slots=True)
class PopupDef:
    """A ``Popup { }`` (Popup > Configuration), or the inline popup of a ``Tooltip { }``
    (``name`` empty). ``Tooltip: true`` has already set the defaults it implies: the schema
    stores what each key means after that."""

    name: str
    origin: Origin
    attach: str = "BOTTOM"  # the anchor's edge the popup meets: TOP, BOTTOM, LEFT, RIGHT
    alignment: str = "START"  # START, CENTER, END along that edge
    gap: float = 0  # pixels between the anchor and the popup's body
    adjust: tuple[str, ...] = ("flip_y", "slide_x")  # tre's constraint adjustments
    width: Value = None  # type: ignore[assignment]  # a Length or Auto
    height: Value = None  # type: ignore[assignment]
    max_width: float = 300
    max_height: float = 400
    # ``Max_Height: 60%``: a share of the output's height, which replaces ``max_height`` when the
    # Popup opens (the output is known only then)
    max_height_percent: float | None = None
    focus: bool = True  # tre's grab: the popup takes the keyboard and pointer
    tooltip: bool = False
    open_on_enter: bool = False
    enter_delay: float = 500  # milliseconds
    close_on_exit: bool = False
    exit_delay: float = 150
    animation: str = "NONE"  # FADE or NONE: how it opens and closes
    duration: float = 200.0  # milliseconds of that animation
    density: str | None = None  # ``Density:`` of the popup, lower case; None: the shell's level
    style: Mapping[str, Value] = None  # type: ignore[assignment]
    children: tuple[Node | UseNode | IfNode | ForNode, ...] = ()


@dataclass(frozen=True, slots=True)
class FrameBorder:
    """An ``Inner_Border { Width, Color }`` or ``Outer_Border``. ``color`` is a color or a token
    reference (resolved with the look); ``None`` takes the Frame's background."""

    width: float
    color: Value | None = None


@dataclass(frozen=True, slots=True)
class EdgeDef:
    """One entry of a Frame's ``Edges { }``: a side with its own ``Thickness`` (``None`` keeps
    the Frame's) and, when ``children`` is not empty, a strip that holds them. ``padding`` is the
    strip's (``None`` takes the Frame's)."""

    side: str  # left, top, right, bottom
    origin: Origin
    thickness: float | None = None
    padding: tuple[float, float, float, float] | None = None
    children: tuple[Node | UseNode | IfNode | ForNode, ...] = ()
    name: str | None = None  # the target of Show, Hide and Toggle (a strip with ``Peek`` only)
    peek: PeekDef | None = None  # the strip rests as a ``Size`` sliver; ``thickness`` is its full
    content_fade: bool = True  # the strip's children fade with the strip's slide
    shortcut_mode: Origin | None = None  # where ``Shortcut_Mode: true`` is written; None: false


@dataclass(frozen=True, slots=True)
class FrameDef:
    """A ``Frame { }`` (Frame > Configuration): a ring around the output. Lengths are logical
    pixels; sides are left, top, right, bottom and corners top-left, top-right, bottom-right,
    bottom-left. ``style`` holds the inline ``Style`` (``Background``, ``Opacity``)."""

    name: str
    origin: Origin
    thickness: tuple[float, float, float, float]
    margin: tuple[float, float, float, float] = (0, 0, 0, 0)
    outer_radius: tuple[float, float, float, float] = (0, 0, 0, 0)  # ``Corner_Radius``
    inner_radius: tuple[float, float, float, float] = (0, 0, 0, 0)
    inner_border: FrameBorder | None = None
    outer_border: FrameBorder | None = None
    visible: bool = True
    style: Mapping[str, Value] = None  # type: ignore[assignment]
    keyboard: str = "NONE"  # the painter's keyboard mode: NONE or ON_DEMAND
    keyboard_written: bool = False  # the file says ``Keyboard:`` (NONE then is a choice)
    padding: tuple[float, float, float, float] = (0, 0, 0, 0)  # of every strip (left, top, ...)
    edges: Mapping[str, EdgeDef] = field(default_factory=dict)  # ``left``, ``top``, ... -> strip
    melds: tuple[PanelDef, ...] = ()  # Panels with ``Meld: true`` attached to this Frame
    shortcut_mode: Origin | None = None  # where ``Shortcut_Mode: true`` is written; None: false
    shortcut: Text | None = None  # ``Shortcut``: the canonical key string, where it is written


@dataclass(frozen=True, slots=True)
class MonitorDef:
    name: str
    origin: Origin
    index: int | str | None  # a position, "default", or None
    connector: str | None
    description: str | None
    surfaces: tuple[BarDef | PanelDef, ...] = ()
    popups: tuple[PopupDef, ...] = ()
    frames: tuple[FrameDef, ...] = ()  # at most one


@dataclass(frozen=True, slots=True)
class ShellDef:
    file: str
    name: str
    monitors: tuple[MonitorDef, ...]
    surfaces_only: bool = False  # a file of surfaces made to be imported: it has no monitors
    # the surfaces of such a file as one Monitor block on any output (for a preview; the shell
    # itself never runs it: only the Monitor that imports the file opens them)
    loose: MonitorDef | None = None
    # ``Focus_Order: [Name, ...]``: the surfaces that go first in the order focus moves between
    # them (Focus and Keyboard > Tab Order); the rest follow in the order of the file
    focus_order: tuple[str, ...] = ()


# ``path`` is the path of a file, written relative to the file that names it and kept absolute;
# ``icon`` is an icon name or the path of an icon file, read when the call is (an SVG document, or
# the absolute path of a bitmap)
PARAM_TYPES = ("string", "number", "boolean", "path", "icon")


@dataclass(frozen=True, slots=True)
class ParamDecl:
    """A param a module accepts (Module File > Params): ``string``, ``number``, ``boolean``, or
    ``path`` and ``icon`` (strings the shell reads from the file system: see ``PARAM_TYPES``)."""

    name: str
    type: str
    default: Value | None
    origin: Origin


@dataclass(frozen=True, slots=True)
class ValueDecl:
    """One value a module sends (``Values { percent { Type: number } }``): what a slot of its
    layout may read by that name. ``fields`` names the keys of a ``list`` of mappings or of a
    ``map`` (``entries`` of notifications: ``summary``, ``body``...), one level."""

    type: str
    doc: str = ""
    fields: Mapping[str, tuple[str, str]] = field(default_factory=dict)


VALUE_TYPES = ("string", "number", "boolean", "list", "map")


@dataclass(frozen=True, slots=True)
class Manifest:
    """``Manifest { Needs { }, Capabilities { } }`` (Module Manifest): what a module says it needs
    and does. Declared, never enforced."""

    commands: tuple[str, ...] = ()  # programs it starts: looked up on the path
    services: tuple[str, ...] = ()  # D-Bus names, ``session:`` (default) or ``system:`` prefixed
    compositor: str = "ANY"  # ANY or KWIN
    network: bool = False
    process: bool = False
    files: tuple[str, ...] = ()  # paths outside its own folder it reads or writes

    def capabilities(self) -> list[str]:
        """The declared capabilities by name, as ``status`` lists them."""
        return [
            *(["Network"] if self.network else []),
            *(["Process"] if self.process else []),
            *(["Files"] if self.files else []),
        ]


@dataclass(frozen=True, slots=True)
class ModuleDef:
    """A parsed ``<Name>_Module.tdl``: its call name, params and layout."""

    name: str
    file: str
    origin: Origin
    params: Mapping[str, ParamDecl]
    children: tuple[Node | UseNode | IfNode | ForNode, ...]
    style_file: str = ""  # the style file the layout names (the files it depends on)
    parts: tuple[str, ...] = ()  # the ``Part:`` names the layout declares, in order
    # ``Receives { On_Changed: Field }``: the event of a call -> the Name of the block of the layout
    # that raises it (and where it was written); an event not named goes to the root block
    receives: Mapping[str, tuple[str, Origin]] = field(default_factory=dict)
    # ``Events { Finished { Description: "..." } }``: the events the module may raise with
    # ``ctx.emit``, by name (``Finished``; a call binds it as ``On_Finished``) -> its description
    events: Mapping[str, str] = field(default_factory=dict)
    # ``Values { }``: the values the module sends, which its slots read by name
    values: Mapping[str, ValueDecl] = field(default_factory=dict)
    manifest: Manifest | None = None  # ``Manifest { }``; None: nothing declared


@dataclass(frozen=True, slots=True)
class ClassDef:
    """``Classes { text_style { Kind: Text, ... } }``: values for the blocks of one type."""

    kind: str
    values: Mapping[str, Value]
    origin: Origin


@dataclass(frozen=True, slots=True)
class StyleDef:
    """A style file or a module's inline ``Style { }``: defaults per block type, and classes."""

    file: str
    defaults: Mapping[str, Mapping[str, Value]]
    classes: Mapping[str, ClassDef]


@dataclass(frozen=True, slots=True)
class Token:
    """One theme token: the written value (read by the key that refers to it) or, for
    ``Elevation.Max``, the shadow list."""

    value: tess_dl.Value | Shadows
    origin: Origin


MODES = ("light", "dark", "high_contrast", "reduced_motion", "compact", "dense")


@dataclass(frozen=True, slots=True)
class ThemeDef:
    """A ``<Name>_Theme.tdl``: tokens by lower-case dotted path (``color.on_surface``,
    ``type.body.font_size``), and the modes that override some of them."""

    name: str
    file: str
    tokens: Mapping[str, Token]
    modes: Mapping[str, Mapping[str, Token]]


@dataclass(frozen=True, slots=True)
class Rule:
    """One ``Rule { Selector: "...", <style values> }`` of a stylesheet."""

    kind: Literal["type", "module", "class", "name"]
    target: str  # the block word, the module's call name, the class name or the unique ``Name``
    values: Mapping[str, Value]
    origin: Origin
    state: str = ""  # ``hovered``, ``pressed`` or ``disabled`` for ``"Button:hovered"``; else empty
    # ``"Slider::track"``: the module's part the rule styles (kind ``module`` only); empty is the
    # block itself
    part: str = ""

    @property
    def specificity(self) -> int:
        """A name beats a class beats a module beats a type. A part rule (``Slider::track``)
        names one block of the module, so it beats a class or a type rule on that block, and a
        ``#name`` rule on it still beats the part rule."""
        if self.part:
            return 20
        return {"type": 1, "module": 5, "class": 10, "name": 100}[self.kind]


@dataclass(frozen=True, slots=True)
class StylesheetDef:
    name: str
    file: str
    rules: tuple[Rule, ...]


class IconSource(Protocol):
    """Where an icon name becomes an SVG document (``files.icons.IconSets``)."""

    def lookup(self, name: str) -> str | None: ...

    def nearest(self, name: str) -> list[str]: ...


def use_names(children: Sequence[Any]) -> list[str]:
    """The ``Name`` of every module use among ``children``, at any depth."""
    found: list[str] = []
    for child in children:
        if isinstance(child, UseNode) and child.name:
            found.append(child.name)
        found.extend(use_names(getattr(child, "children", ()) or ()))
        found.extend(use_names(getattr(child, "body", ()) or ()))
        found.extend(use_names(getattr(child, "else_body", ()) or ()))
    return found


def surface_names(monitors: Sequence[MonitorDef]) -> list[str]:
    """The ``Name`` of every surface in the order of the file: the Bars and Panels of each
    Monitor, its Frames, and a Frame's strip as ``<Frame>.<side>`` when it holds children (a strip
    has a place of its own only then). A name a Monitor block repeats for several outputs counts
    once."""
    names: list[str] = []
    for monitor in monitors:
        for surface in monitor.surfaces:
            names.append(surface.name)
        for frame in monitor.frames:
            names.append(frame.name)
            for side, edge in frame.edges.items():
                if edge.children:
                    names.append(f"{frame.name}.{side}")
    return list(dict.fromkeys(names))
