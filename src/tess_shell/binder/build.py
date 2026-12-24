"""Build a typed tree into tre nodes (Render Binder Design > Building).

All problems are collected first, each at the position of its key; if there are any, nothing is
built, so a surface never half-builds. tre's own ``ValueError`` (which names a path such as
``spec.children[2]``) is translated back to a position through an index made by planning the
failed tree again (a build that works never pays for it).
"""

from __future__ import annotations

import difflib
import re
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from functools import partial
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any

from loguru import logger

from tess_shell.binder import controls, reorder
from tess_shell.binder.convert import CONVERTERS
from tess_shell.binder.focus import default_focusable
from tess_shell.binder.marquee import MarqueeRunner
from tess_shell.binder.model import (
    DECORATIVE,
    FIELD,
    FIELD_INPUT,
    FIELD_LINE,
    FLAG_STATES,
    MARQUEE,
    MARQUEE_TEXT,
    NO_POINTER_BLOCKS,
    BindError,
    BindFailed,
    ForNode,
    Handler,
    IfNode,
    Node,
    Number,
    Origin,
    SlotValue,
    Text,
    TokenRef,
    UseNode,
    Value,
)
from tess_shell.binder.motion import Motion, motion_of
from tess_shell.binder.motion import check as check_motion
from tess_shell.binder.motion import start as start_motion
from tess_shell.binder.shapes import POSTS
from tess_shell.binder.tables import ALLOWED, BLOCKS, BlockRow, KeyRow

_POINTER_EVENTS = frozenset({"On_Click", "On_Secondary_Click", "On_Middle_Click", "On_Scroll"})

if TYPE_CHECKING:
    from tess_re import Node as TreNode
    from tess_re import Window

    from tess_shell.binder.rebuild import RebuildStats

_TRE_ERROR = re.compile(
    r"^build: (?P<path>spec(?:\.children\[\d+\])*)(?P<id>\.id)?: (?P<message>.*)$", re.DOTALL
)
# the tre properties a control takes from outside: a change of one reaches the control
CONTROL_PROPS = frozenset({"checked", "selected", "value", "value_min", "value_max", "value_step"})
# what a control reads that touches nothing else: a change of one of these needs the control's own
# ``sync`` and not a walk of the whole tree (``checked`` and ``selected`` reach the blocks below)
VALUE_KEYS = frozenset({"Value", "Value_Min", "Value_Max", "Value_Step", "Value_Text"})
FLAG_PROPS = frozenset({"checked", "selected"})
_TRE_PROP = re.compile(r"node property `(?P<prop>\w+)`")


@dataclass(slots=True)
class _Index:
    """Spec path to the node's origin, and the origin of each tre property's TDL key."""

    nodes: dict[str, Origin] = field(default_factory=dict)
    props: dict[tuple[str, str], Origin] = field(default_factory=dict)


# tre's pointer events that move a node between its style states, and what each does to the wire
_STATE_EVENTS = (
    ("pointer_enter", "enter"),
    ("pointer_leave", "leave"),
    ("pointer_down", "down"),
    ("pointer_up", "up"),
    ("pointer_cancel", "cancel"),
)


class Raised:
    """A tre pointer event as a handler's sink gets it: everything the tre event says (attribute
    access is passed on), plus the block it was raised on: ``window`` (the tre window of the view)
    and ``window_rect`` (the block's ``(x, y, width, height)`` in that window). The surface
    manager adds ``rect``, the same in output coordinates, for a block on a Bar, Panel or Frame
    surface (``Event.rect``); it stays ``None`` for a block in a Popup."""

    __slots__ = ("event", "rect", "window", "window_rect")

    def __init__(self, event: Any, window: Any, window_rect: tuple[float, ...] | None) -> None:
        self.event = event
        self.window = window
        self.window_rect = window_rect
        self.rect: tuple[float, float, float, float] | None = None

    def __getattr__(self, name: str) -> Any:
        return getattr(self.event, name)


def layout_rect(node: Any) -> tuple[float, float, float, float] | None:
    """Where tre laid ``node`` out in its window, or ``None`` before it has been."""
    try:
        x, y, w, h = (
            float(node.get(k)) for k in ("layout_x", "layout_y", "layout_width", "layout_height")
        )
    except TypeError, ValueError:
        return None
    return (x, y, w, h) if w > 0 or h > 0 else None


@dataclass(slots=True)
class Wire:
    """What a built node's listeners read: the current handlers (a reload replaces them without
    touching the listeners), the tre events that already have a listener and the node's style
    states.

    ``states`` holds the converted tre properties of each state (``hovered``, ``pressed``,
    ``disabled``). While the pointer is over the node ``hovered`` shows; while a button is down on
    it ``pressed`` shows on top; while the block is disabled ``disabled`` shows over both.
    ``saved`` remembers the value each forced property had before a state took it, so the end of
    the state puts it back exactly. A state listener never stops an event.

    A disabled block (``Enabled: false``, ``disabled``) and every block under one is *blocked*:
    tre only sets the accessibility state, so the shell stops the pointer itself (Block Reference
    > State). A blocked node takes no ``hovered`` or ``pressed`` state, runs none of its hooks
    (so no tooltip opens over it) and swallows the ``click`` that reaches it: its ``On_Click``
    does not run and no block behind or above it hears that click. The ``pointer_down`` and
    ``pointer_up`` still bubble (a Popup is dismissed by a press anywhere on the surface).
    """

    handlers: Mapping[str, Handler]
    wired: set[str] = field(default_factory=set)
    states: Mapping[str, Mapping[str, Any]] = field(default_factory=dict)
    tre: TreNode | None = None
    window: Window | None = None
    hovered: bool = False
    pressed: bool = False
    shown: dict[str, Any] = field(default_factory=dict)  # the properties a state forces now
    saved: dict[str, Any] = field(default_factory=dict)  # their values before it did
    hooks: dict[str, list[Callable[[], None]]] = field(default_factory=dict)
    disabled: bool = False  # the block's own ``Enabled: false``
    inherited: bool = False  # a block above it is disabled
    part: bool = False  # the node is a module's named part (``Part: track``)
    # the flag states (``:checked``, ``:selected``): the block's own, which a control owns (or,
    # for a block with no control, the ``Checked`` and ``Selected`` it was built with), and those
    # of the module root above it that a part shows too
    checked: bool = False
    selected: bool = False
    invalid: bool = False  # a field the module marks ``Invalid``: its ``:invalid`` look holds
    owned: bool = False  # a control sets ``checked`` and ``selected``, not the block's props
    in_checked: bool = False
    in_selected: bool = False
    motion: Motion | None = None  # what eases when a state takes or gives back a property
    event: Any = None  # the tre event that moved the node into its latest pointer state
    # a TextField's text input: told when the field becomes blocked or free (it must stop taking
    # keys, not only clicks)
    on_block: Callable[[bool], None] | None = None
    # a TextField's box: the text input that takes the focus when the box is pressed, and the
    # wire that shows the box's hover and press (the text input's style states follow the box)
    focus_target: TreNode | None = None
    mirror: Wire | None = None
    # keyboard focus (``:focused``): whether the node has it and the keyboard moved it there (a
    # click gives focus and no ring); ``override`` makes the next focus event show the ring or not
    # whatever tre says (the focus given back to a block: tre calls a programmatic focus a keyboard
    # one or a pointer one by the last input); a text input tells its box too
    focused: bool = False
    override: bool | None = None
    ring_suspended: bool = False  # the window lost the keyboard: the ring is hidden, not lost
    window_inactive: bool = False  # its window does not have the keyboard now
    label: str = ""  # the block's id, for the log line of a focus change
    focus_to: Wire | None = None
    # the keyboard's share of the states: ``active`` is a menu row the arrow keys are on (it shows
    # what the pointer's ``hovered`` shows), ``held`` is the Enter or Space held down on a Button
    # (it shows ``pressed``); ``announced`` is whether tre's accessibility ``pressed`` says so
    active: bool = False
    held: str | None = None
    announced: bool = False
    # a Marquee's box: whether its tooltip may open now (it shows the whole text that is cut)
    tooltip_gate: Callable[[], bool] | None = None
    # ``Tooltip_When_Disabled: true`` (any block), or a Marquee's box (always): the pointer hooks
    # added with ``always`` (the tooltip's) also run while the block is blocked; nothing else about
    # the block changes. A Marquee's tooltip, though, opens only while its text is cut with an
    # ellipsis (``tooltip_gate``: the whole text is what it adds): the automatic exception to "no
    # tooltip over a disabled block" (M4 Brief, question 24).
    tip_key: bool = False  # the block wrote ``Tooltip_When_Disabled: true``
    tip_auto: bool = False  # a Marquee's box: its cut text's tooltip always opens

    @property
    def tip_blocked(self) -> bool:
        """The tooltip's hooks run although the block is blocked."""
        return self.tip_key or self.tip_auto

    always: dict[str, list[Callable[[], None]]] = field(default_factory=dict)
    # told when the node gains keyboard focus with a ring (``True``) or loses focus (``False``): a
    # tooltip opens at once on a keyboard focus (Tooltip > AC-TIP-10, ADR-0011)
    focus_hooks: list[Callable[[bool], None]] = field(default_factory=list)
    # a block's ``On_Key_Down``: given the key event that reaches the block (not a text input's
    # own, which ``_ensure_field_events`` wires)
    key_hook: Callable[[Any], None] | None = None
    # a text input: its text as of the last ``change`` its user made or the last set by the shell,
    # which a commit that changed nothing (``Max_Length`` refused it) equals
    field_text: str | None = None

    @property
    def blocked(self) -> bool:
        """The pointer does nothing here: the block, or one above it, is disabled."""
        return self.disabled or self.inherited

    def listen(self) -> None:
        """Listen for what moves the node between its states, once. These listeners only read the
        pointer: none stops the event, so a click still bubbles and reaches ``On_Click``."""
        if self.tre is None:
            return
        for event, action in _STATE_EVENTS:
            key = f"state:{event}"
            if key not in self.wired:
                self.wired.add(key)
                self.tre.on(event, self._listener(action))

    def _listener(self, action: str) -> Callable[[Any], None]:
        do: Callable[[], None] = getattr(self, action)

        def listener(event: Any) -> None:
            self.event = event  # a hook reads where the pointer was
            do()

        return listener

    def add_hook(self, event: str, fn: Callable[[], None], always: bool = False) -> None:
        """Call ``fn`` after the node's ``enter``, ``leave``, ``down`` or ``up`` (``cancel`` calls
        the ``up`` hooks). A node takes one tre listener per event, so anything that needs the
        pointer on a built node goes through here."""
        if event not in ("enter", "leave", "down", "up"):
            raise ValueError(f"no hook for {event}")
        self.hooks.setdefault(event, []).append(fn)
        if always:
            self.always.setdefault(event, []).append(fn)
        self.listen()

    def _run(self, event: str) -> None:
        for fn in self.hooks.get(event, ()):
            fn()

    def _run_blocked(self, event: str) -> None:
        """A blocked block that opted in to its tooltip (or a Marquee) runs only the tooltip's
        hooks; a Marquee's ``enter`` only while its text is cut. A ``leave`` always runs, to cancel
        a tooltip that is pending or open."""
        if not self.tip_blocked:
            return
        if event == "enter":
            if self.tooltip_gate is not None:
                if not self.tooltip_gate():
                    return
            elif not self.tip_key:
                return  # a Marquee not measured yet: nothing says its text is cut
        for fn in self.always.get(event, ()):
            fn()

    def enter(self) -> None:
        if self.blocked:
            self._run_blocked("enter")
            return
        self.hovered = True
        self.refresh()
        self._run("enter")

    def leave(self) -> None:
        if self.blocked:  # a node that became blocked was already cleared and told
            self._run_blocked("leave")
            return
        self.hovered = self.pressed = False
        self.refresh()
        self._run("leave")

    def down(self) -> None:
        if self.blocked:
            return
        self.hovered = self.pressed = True  # a press is over the node, whatever enter said
        self.refresh()
        self._run("down")

    def up(self) -> None:
        if self.blocked:
            return
        self.pressed = False
        self.refresh()
        self._run("up")

    def sync(
        self,
        disabled: bool,
        inherited: bool,
        part: bool,
        in_checked: bool = False,
        in_selected: bool = False,
    ) -> None:
        """The node's ``Enabled`` and that of the blocks above it, as they are now. A node that
        becomes blocked while the pointer is on it is cleared at once (its stored pre-state values
        come back) and its ``leave`` and ``up`` hooks run, so a pending tooltip is canceled.
        Becoming enabled again changes nothing but the look: the state is taken up again with the
        next pointer event (tre sends no event for a pointer that is already there)."""
        was = self.blocked
        was_hovered, was_pressed = self.hovered, self.pressed
        self.disabled, self.inherited, self.part = disabled, inherited, part
        self.in_checked, self.in_selected = in_checked, in_selected
        newly = self.blocked and not was
        if newly:
            self.hovered = self.pressed = self.active = False
            self.held = None
        self.refresh()
        if newly:
            if was_pressed:
                self._run("up")
            if was_hovered:
                self._run("leave")
        if self.on_block is not None and self.blocked != was:
            self.on_block(self.blocked)

    def cancel(self) -> None:
        """The press became a move or resize of the window: no up or click follows."""
        self.up()

    def set_active(self, on: bool) -> None:
        """A menu row the arrow keys are on (or have left): it shows the ``hovered`` look."""
        if on != self.active:
            self.active = on and not self.blocked
            self.refresh()

    def listen_keys(self) -> None:
        """A block with the role BUTTON, once: Enter or Space held down on it shows ``pressed``
        (the style state and tre's accessibility ``pressed``) until the key goes up or the focus
        goes. tre clicks the focused block itself for both keys, after the ``key_down``, so the
        handler runs while it is held. The listener is the block's one ``key_down``: tre then
        gives the block every key, and the arrow keys no longer scroll a scroll view around it."""
        tre = self.tre
        if tre is None or "keys" in self.wired:
            return
        self.wired.add("keys")

        def down(event: Any) -> None:
            key = getattr(event, "key", None)
            if key in ("enter", "space") and event.target == tre and not self.blocked:
                if tre.get("role") == "button":
                    self.press_key(key)
            if self.key_hook is not None and event.target == tre and not self.blocked:
                self.key_hook(event)

        def up(event: Any) -> None:
            if getattr(event, "key", None) == self.held:
                self.press_key(None)

        tre.on("key_down", down)
        tre.on("key_up", up)

    def press_key(self, key: str | None) -> None:
        """Enter or Space went down (``key``) on the block, or the held one went up (``None``)."""
        if key != self.held:
            self.held = key
            self.refresh()

    def focus_field(self) -> None:
        """A press on a TextField's box (its padding, or its border) gives the text input the
        focus, as a press on the text itself does."""
        target = self.focus_target
        if target is not None and not target.get("focused"):
            target.focus()

    def follow(self, event: str) -> None:
        """The state of the wire that follows this one (a TextField's text input)."""
        if self.mirror is not None:
            getattr(self.mirror, event)()

    def listen_focus(self) -> None:
        """Listen for the node's keyboard focus, once: tre's ``focus`` says by ``focus_visible``
        whether the keyboard moved focus here (a ring) or a pointer press did (none); ``unfocus``
        ends it. ``focus`` and ``unfocus`` bubble, so one that began in a node below is not this
        node's."""
        tre = self.tre
        if tre is None or "focus" in self.wired:
            return
        self.wired.add("focus")

        def gained(event: Any) -> None:
            if event.target != tre:
                return
            visible = bool(getattr(event, "focus_visible", False))
            if self.override is not None:
                visible = self.override
            if visible and self.window_inactive:
                # focus given while the window has no keyboard (tre's Tab traversal ran in the
                # surface the keyboard was leaving; a surface the mode moves to before the
                # compositor hands it over): the ring comes with the keyboard, not before
                self.set_focused(False)
                self.ring_suspended = True
                return
            logger.debug(
                f"focus: {self.label} {tre.get('label') or ''!r} "
                f"({'ring' if visible else 'no ring'})"
            )
            self.set_focused(visible)

        def lost(event: Any) -> None:
            if event.target == tre:
                logger.debug(f"focus: {self.label} {tre.get('label') or ''!r} lost")
                self.set_focused(False)
                if self.held is not None:  # the key went up where nobody hears it
                    self.press_key(None)

        tre.on("focus", gained)
        tre.on("unfocus", lost)

    def window_active(self, active: bool) -> None:
        """The window of the node lost the keyboard or has it again. tre keeps the node focused
        while its window is inactive, so a ring the keyboard moved there would stay drawn on every
        surface that ever had the keyboard; it is hidden while the window is inactive and comes
        back with it (a focus that moved or a click in between ends the pending return)."""
        self.window_inactive = not active
        if not active and self.focused:
            self.set_focused(False)
            self.ring_suspended = True
        elif active and self.ring_suspended:
            self.set_focused(True)

    def set_focused(self, visible: bool) -> None:
        """The node has keyboard focus (``visible``: with a ring) or has lost it. A text input
        passes it on to its box, which draws the ring."""
        self.ring_suspended = False
        if visible != self.focused:
            self.focused = visible
            self.refresh()
            for hook in self.focus_hooks:
                hook(visible)
        if self.focus_to is not None:
            self.focus_to.set_focused(visible)

    def wanted(self) -> dict[str, Any]:
        """The properties the current state forces: hovered's, with pressed's on top, then the
        focus ring's and, when the block is disabled, disabled's over all of them. A part of a
        module takes ``disabled`` when the module is disabled, not only when the part itself is
        (Style Schema > Stylesheet Selectors, ``Slider::handle:disabled``)."""
        out: dict[str, Any] = {}
        if self.checked or (self.part and self.in_checked):
            out.update(self.states.get("checked", {}))
        if self.selected or (self.part and self.in_selected):
            out.update(self.states.get("selected", {}))
        if self.hovered or self.pressed or self.active or self.held is not None:
            out.update(self.states.get("hovered", {}))
        if self.pressed or self.held is not None:
            out.update(self.states.get("pressed", {}))
        if self.focused and not self.blocked:  # a disabled block shows no ring
            out.update(self.states.get("focused", {}))
        if self.invalid:  # over hovered and focused: an invalid field stays in the error color
            out.update(self.states.get("invalid", {}))
        if self.disabled or (self.part and self.inherited):
            out.update(self.states.get("disabled", {}))
        return out

    def refresh(self) -> None:
        """Make the node show what the current state asks and nothing it no longer asks."""
        tre, window = self.tre, self.window
        if tre is None or window is None:
            return
        press = self.pressed or self.held is not None
        if press != self.announced:  # a Button says it is pressed while it is held
            self.announced = press
            if tre.get("role") == "button":
                tre.set(pressed=True if press else None)
        wanted = self.wanted()
        changes: dict[str, Any] = {n: self.saved.pop(n) for n in self.shown if n not in wanted}
        for name, value in wanted.items():
            if name not in self.saved:
                self.saved[name] = tre.get(name)
            if name not in self.shown or self.shown[name] != value:
                changes[name] = value
        self.shown = wanted
        if changes:
            eased: dict[str, Any] = {}
            if self.motion is not None:  # a state change eases what the block lists in Transition
                eased = {n: v for n, v in changes.items() if n in self.motion.props}
            if eased:
                changes = {n: v for n, v in changes.items() if n not in eased}
            if changes:
                window.apply([(tre, changes)])
            if eased and self.motion is not None:
                left = start_motion(tre, eased, self.motion)
                if left:
                    window.apply([(tre, left)])

    def set_flags(self, checked: bool | None = None, selected: bool | None = None) -> None:
        """A control gave the block a new ``checked`` or ``selected``."""
        if checked is not None:
            self.checked = checked
        if selected is not None:
            self.selected = selected
        self.refresh()

    def restate(self, states: Mapping[str, Mapping[str, Any]], base: Mapping[str, Any]) -> None:
        """A reload changed the state styles (``states``) and, for some properties a state holds,
        the base value (``base``): keep the node in the state it is in, with the new look."""
        self.saved.update({n: v for n, v in base.items() if n in self.saved})
        self.states = states
        self.refresh()


def _shown(node: TreNode) -> bool:
    """Whether neither ``node`` nor a node above it is hidden (``visible`` false): tre's Tab skips
    a hidden block and everything under it."""
    cur: TreNode | None = node
    while cur is not None:
        if not cur.get("visible"):
            return False
        cur = cur.parent()
    return True


@dataclass(slots=True)
class Entry:
    """One built node: its typed source, the tre node, the tre props it was given, and its
    children. The tree of entries is what ``View.rebuild`` compares a new typed tree with."""

    typed: Node
    tre: TreNode | None
    props: dict[str, Any]
    children: Sequence[Entry] = ()  # a leaf shares the one empty tuple
    wire: Wire | None = None
    states: dict[str, dict[str, Any]] = field(default_factory=dict)  # tre props per style state
    motion: Motion | None = None  # what eases when a value of the node changes


TEXT_FONT = ("font_size", "font_family", "font_weight", "font_style", "letter_spacing")
CUT_FIT = 0.5  # pixels of text over its width that still count as fitting

# the kinds whose nodes always listen for something, and the keys of a block that make it a control
# or give it a ``Tooltip_When_Disabled``
_WIRED_KINDS = frozenset({FIELD, FIELD_INPUT, MARQUEE, MARQUEE_TEXT})
_WIRING_KEYS = frozenset(
    {"Toggles", "Selection_Mode", "Slides", "Menu_Item", "Reveals", "Tooltip_When_Disabled"}
)


def _pointer_parts(root: Entry) -> list[Entry]:
    """The parts of the module whose root block is ``root`` (blocks of the same module use that
    declare a ``Part``) that have a ``:hovered`` or ``:pressed`` style."""
    found: list[Entry] = []

    def walk(entries: Sequence[Entry]) -> None:
        for e in entries:
            if (
                e.typed.owner == root.typed.owner
                and e.typed.part
                and ("hovered" in e.states or "pressed" in e.states)
            ):
                found.append(e)
            walk(e.children)

    walk(root.children)
    return found


def _inert(entry: Entry) -> bool:
    """Whether a built node needs no wire: it listens for nothing, is nobody's control, has no
    name for a tooltip or a slot to find it by, is not disabled, focusable or checked, and no
    state style or transition touches it. Such a node never changes what the user sees or what
    a handler hears, so it gets no wire (a large tree is mostly such nodes); a reload that gives
    it one of those things gives it a wire then."""
    typed = entry.typed
    if (
        typed.name is not None
        or typed.handlers
        or typed.tooltip is not None
        or typed.part is not None
        or entry.states
        or entry.motion is not None
        or typed.kind in _WIRED_KINDS
    ):
        return False
    props = entry.props
    if (
        props.get("disabled")
        or props.get("focusable")
        or props.get("checked")
        or props.get("selected")
        or props.get("role") == "button"
    ):
        return False
    return _WIRING_KEYS.isdisjoint(typed.props)


def field_input(box: Entry) -> Entry | None:
    """The text input of a built TextField: in the line box that is the box's one child."""
    for line in box.children:
        if line.typed.kind == FIELD_LINE:
            return next((c for c in line.children if c.typed.kind == FIELD_INPUT), None)
    return None


@dataclass(slots=True)
class View:
    """What was built: the attached roots and the named nodes."""

    window: Window
    roots: list[TreNode]
    nodes: dict[str, TreNode]
    kinds: dict[str, str] = field(default_factory=dict)  # node id -> block word
    applied: dict[str, dict[str, Any]] = field(default_factory=dict)  # node id -> tre props set
    # (node id, group) -> the node the ``layout`` listener of an attached Panel is on: a node takes
    # it once (a rebuild that makes a new node under the same id takes it again)
    layout_watched: dict[tuple[str, str], TreNode] = field(default_factory=dict)
    # id of a wire -> the built entry it belongs to (``reindex``): an event finds its entry here and
    # does not walk the tree for it
    entry_of_wire: dict[int, Entry] = field(default_factory=dict)
    entries: list[Entry] = field(default_factory=list)
    wires: dict[str, Wire] = field(default_factory=dict)  # node id -> its wire
    motions: dict[str, Motion] = field(default_factory=dict)  # node id -> its transition
    runners: dict[TreNode, MarqueeRunner] = field(default_factory=dict)  # a Marquee's box -> scroll
    controls: dict[TreNode, controls.Control] = field(default_factory=dict)  # a control's block
    # the values of keys that give tre nothing (``Chosen``), as a slot last set them: by node id
    dynamic: dict[str, dict[str, Value]] = field(default_factory=dict)
    # a Popup's view: told when a menu row (node id, ``Opens``) is entered, left or clicked
    menu_sink: Callable[[str, str, str], None] | None = None
    row_keys: bool = False  # a focused Popup: Up and Down move between list rows
    disposed: bool = False
    parent: TreNode | None = None  # where the roots are attached; ``window.root`` when None
    sink: Callable[[Handler, str, Any], None] | None = None  # (handler, event key, tre event)

    def rebuild(self, nodes: Sequence[Node | UseNode | IfNode | ForNode]) -> RebuildStats:
        """Make the view show ``nodes``, changing only what differs (Render Binder Design > The
        Keyed Diff). Raises :class:`BindFailed` and changes nothing if any value is wrong."""
        from tess_shell.binder.rebuild import rebuild

        return rebuild(self, nodes)

    def reindex(self) -> None:
        """Rebuild the id maps from the entries."""
        self.nodes.clear()
        self.kinds.clear()
        self.applied.clear()
        self.wires.clear()
        self.motions.clear()
        self.entry_of_wire.clear()
        self.dynamic.clear()  # a rebuild resolved every slot: the typed props are current
        self.roots = [e.tre for e in self.entries if e.tre is not None]

        flat: list[Entry] = []  # the entries that have a tre node, in document order (``_flat``)

        def walk(entries: Sequence[Entry]) -> None:
            for e in entries:
                self._wire(e)
                tre = e.tre
                if tre is not None:
                    flat.append(e)
                    if e.wire is not None:
                        self.entry_of_wire[id(e.wire)] = e
                    if e.props.get("visible") is False:
                        # tre 0.6.7 lays out a node that is built hidden when it also has an
                        # explicit ``display`` (every FlexBox does): it keeps its space until
                        # ``visible`` is set again. Setting it once more takes it out of the
                        # layout, so a hidden module root takes no Bar Spacing.
                        tre.set(visible=False)
                    name = e.typed.name
                    if name is not None:
                        self.nodes[name] = tre
                        self.kinds[name] = e.typed.kind
                        self.applied[name] = e.props  # the same dict: an update changes both
                        if e.wire is not None:
                            self.wires[name] = e.wire
                        if e.motion is not None:
                            self.motions[name] = e.motion
                walk(e.children)

        walk(self.entries)
        self._controls(flat)
        self._sync(self.entries)
        self._marquees(flat)

    def _line_height_after(self, node_id: str, converted: dict[str, Any]) -> dict[str, Any]:
        """A new ``Line_Height`` (pixels) or a new ``Font_Size`` under one: tre's ``line_height``
        is a multiple of the font size, so it is worked out again from the pixels the node has."""
        have = self.applied.get(node_id, {})
        old_font = float(have.get("font_size") or TRE_FONT_SIZE)
        if "line_height" in converted:
            font = converted.get("font_size") or have.get("font_size")
            return {**converted, "line_height": line_ratio(converted["line_height"], font)}
        if "font_size" in converted and have.get("line_height"):
            pixels = float(have["line_height"]) * old_font
            return {**converted, "line_height": line_ratio(pixels, converted["font_size"])}
        return converted

    def set_expanded(self, node_id: str, open_: bool) -> None:
        """The accessibility state ``expanded`` of a menu row whose submenu opened or closed."""
        node = self.nodes.get(node_id)
        if node is not None and node.get("expanded") is not None:
            node.set(expanded=open_)

    def resync(self) -> None:
        """A control changed a flag state of a block: its parts and its entries show it."""
        self._sync(self.entries)

    # -- keyboard focus -----------------------------------------------------------------------

    def _flat(self) -> list[Entry]:
        """Every built entry that has a tre node, in document order."""
        out: list[Entry] = []

        def walk(entries: Sequence[Entry]) -> None:
            for e in entries:
                if e.tre is not None:
                    out.append(e)
                walk(e.children)

        walk(self.entries)
        return out

    def tab_stops(self) -> list[TreNode]:
        """The focusable nodes in the order Tab visits them (the first is where Tab starts): the
        ones tre's Tab reaches, so a node under a hidden block (``Visible: false``, the content of
        a closed Expander) is not one."""
        return [
            e.tre
            for e in self._flat()
            if e.tre is not None and e.tre.get("focusable") and _shown(e.tre)
        ]

    def focus_holder(self, node: TreNode) -> TreNode | None:
        """The node that has keyboard focus, if it is ``node`` or one of the nodes above it (a
        click on a block's icon focuses the block that holds it)."""
        cur: TreNode | None = node
        while cur is not None:
            if cur.get("focused"):
                return cur
            cur = cur.parent()
        return None

    def ring_shown(self, node: TreNode) -> bool:
        """Whether ``node`` has focus with its ring (the keyboard moved it there)."""
        for e in self._flat():
            if e.tre == node:
                return e.wire is not None and e.wire.focused
        return False

    def restore_focus(self, node: TreNode, ring: bool) -> bool:
        """Give ``node`` the keyboard focus back, with its ring or without: the block a Popup was
        opened from, when the Popup closes (Accessibility, rule 12). ``False`` when the node is no
        longer one of this view's, or the view is gone."""
        if self.disposed:
            return False
        for e in self._flat():
            if e.tre == node:
                wire = e.wire
                if wire is not None:
                    wire.override = ring
                try:
                    node.focus()
                finally:
                    if wire is not None:
                        wire.override = None
                return True
        return False

    def window_active(self, active: bool) -> None:
        """Its window lost the keyboard (``active`` false) or has it again: a ring is drawn only
        while the window has the keyboard."""
        if self.disposed:
            return
        for e in self._flat():
            if e.wire is not None:
                e.wire.window_active(active)

    def focus_first(self) -> bool:
        """Give the first Tab stop the keyboard focus, ring shown (a Popup opened from the
        keyboard takes focus). ``False`` when the view has no focusable block."""
        stops = self.tab_stops()
        if not stops or self.disposed:
            return False
        return self.restore_focus(stops[0], ring=True)

    # -- the rows of a list from the keyboard (a Popup) ---------------------------------------

    def list_rows(self) -> list[list[Entry]]:
        """The rows of the lists (the outermost blocks with the role LISTITEM) that have a Tab
        stop, in document order, each as its stops."""
        rows: list[list[Entry]] = []

        def walk(entries: Sequence[Entry], row: list[Entry] | None) -> None:
            for e in entries:
                here = row
                if here is None and e.tre is not None and e.tre.get("role") == "listitem":
                    here = []
                    rows.append(here)
                if here is not None and self._stop(e):
                    here.append(e)
                walk(e.children, here)

        walk(self.entries, None)
        return [row for row in rows if row]

    def _stop(self, entry: Entry) -> bool:
        tre = entry.tre
        return tre is not None and bool(tre.get("focusable")) and _shown(tre)

    def focused_stop(self) -> Entry | None:
        return next(
            (
                e
                for e in self._flat()
                if e.tre is not None and self._stop(e) and e.tre.get("focused")
            ),
            None,
        )

    def move_row(self, step: int) -> bool:
        """Up (-1) or Down (1) in a view with list rows: the focus goes to the same control of the
        next row (the last one it has, if it has fewer). Down from a stop before the rows goes to
        the first row, and Up from the first row goes back to it. A TextEditor keeps its arrows.
        Whether the key was used."""
        rows = self.list_rows()
        now = self.focused_stop()
        if not rows or now is None or now.typed.kind == "TextEditor":
            return False
        flat = [e for e in self._flat() if self._stop(e)]
        at = self._place(rows, now)
        if at is None:
            if step < 0 or flat.index(now) > flat.index(rows[0][0]):
                return False
            target = rows[0][0]
        else:
            row, column = at
            if row + step < 0:
                head = flat[: flat.index(rows[0][0])]
                before = [e for e in head if e.tre is not None and e.tre.get("role") != "list"]
                if not before:
                    return True
                target = before[-1]
            else:
                to = rows[min(row + step, len(rows) - 1)]
                target = to[min(column, len(to) - 1)]
        assert target.tre is not None
        self.restore_focus(target.tre, ring=True)
        return True

    @staticmethod
    def _place(rows: list[list[Entry]], entry: Entry) -> tuple[int, int] | None:
        for r, row in enumerate(rows):
            for c, e in enumerate(row):
                if e is entry:
                    return r, c
        return None

    def row_focus(self) -> tuple[TreNode, tuple[int, int], bool] | None:
        """The focused stop of a list row, where it is and whether its ring shows, to hold on to
        over a rebuild (:meth:`keep_row_focus`)."""
        now = self.focused_stop()
        at = None if now is None else self._place(self.list_rows(), now)
        if now is None or now.tre is None or at is None:
            return None
        return now.tre, at, self.ring_shown(now.tre)

    def keep_row_focus(self, held: tuple[TreNode, tuple[int, int], bool]) -> None:
        """After a rebuild that dropped the focus of a list row: the same block again, else the
        row now at its place, else the first Tab stop."""
        if self.focused_stop() is not None:
            return
        node, (row, column), ring = held
        if self.restore_focus(node, ring):
            return
        rows = self.list_rows()
        if rows:
            to = rows[min(row, len(rows) - 1)]
            target = to[min(column, len(to) - 1)].tre
            assert target is not None
            self.restore_focus(target, ring)
        else:
            self.focus_first()

    # -- a menu from the keyboard -------------------------------------------------------------

    def menu_rows(self) -> list[Entry]:
        """The rows of the menu (the blocks with ``Menu_Item``) the keys can reach, in document
        order: a disabled row, and a separator (it is no row), is passed over."""
        return [
            e
            for e in self._flat()
            if e.tre is not None
            and isinstance(self.controls.get(e.tre), controls.Item)
            and (e.wire is None or not e.wire.blocked)
        ]

    def mark_row(self, row: Entry | None) -> None:
        """The one row the arrow keys are on (``None``: none), lit as a hovered row is."""
        for e in self._flat():
            if e.wire is not None and e is not row and e.wire.active:
                e.wire.set_active(False)
        if row is not None and row.wire is not None:
            row.wire.set_active(True)

    def marked_row(self) -> Entry | None:
        """The row the arrow keys are on, else the one the pointer rests on."""
        rows = self.menu_rows()
        return next((e for e in rows if e.wire and e.wire.active), None) or next(
            (e for e in rows if e.wire and e.wire.hovered), None
        )

    def activate(self, entry: Entry) -> None:
        """What a click on the block does, with no pointer: a menu row chosen with Enter."""
        node = entry.tre
        if node is None or entry.wire is None:
            return
        event = SimpleNamespace(
            target=node,
            current=node,
            button=None,
            x=None,
            y=None,
            window_x=None,
            window_y=None,
        )
        self._run_click(entry.wire, node, event)

    def point_fields(self, select: Any) -> None:
        """The text fields that name the list ``select`` (their ``Active_Descendant`` is the id of
        its block) take its chosen entry as their active descendant, or none when no entry is
        chosen: a screen reader reads that row as the current item while the keyboard stays in the
        field (tre 0.6.10; ADR-0023, proposed)."""
        node_id = next((k for k, n in self.nodes.items() if n is select.tre), None)
        if node_id is None:
            return
        chosen = next(
            (c.tre for k, c in select.keys() if k == select.chosen and c.tre is not None), None
        )
        for e in self._flat():
            if e.tre is None or "Active_Descendant" not in e.typed.props:
                continue
            named = self.dynamic.get(e.typed.name or "", {}).get("Active_Descendant")
            named = named if named is not None else e.typed.props.get("Active_Descendant")
            if not isinstance(named, Text) or named.value != node_id:
                continue
            target = e.wire.focus_target if e.wire is not None and e.wire.focus_target else e.tre
            if target.get("active_descendant") != chosen:
                target.set(active_descendant=chosen)

    def _controls(self, flat: list[Entry] | None = None) -> None:
        """Keep one control per block that has one (``Toggles``, ``Slides``, ``Selection_Mode``):
        a new block gets one, a kept block is told what it is now, a block that is gone loses
        its control. The first of the block's entries that carries a control key wins."""
        live: dict[TreNode, controls.Control] = {}
        entries = self._flat() if flat is None else flat

        for e in entries:
            if e.tre is not None and controls.kind_of(e):
                ctl = self.controls.get(e.tre)
                if ctl is None:
                    ctl = controls.make(self, e)
                if ctl is not None:
                    live[e.tre] = ctl
        for tre, ctl in self.controls.items():
            if tre not in live:
                ctl.stop()
        self.controls = live

        if live:
            for e in entries:
                ctl = live.get(e.tre) if e.tre is not None else None
                if ctl is not None:
                    ctl.configure(e)
                    ctl.listen_keys()

    def _marquees(self, flat: list[Entry] | None = None) -> None:
        """Keep one scroll runner per Marquee, configured from its block, and let each measure and
        begin, change or end its scroll if what decides it changed."""
        live: dict[TreNode, MarqueeRunner] = {}
        fresh: list[MarqueeRunner] = []

        for e in self._flat() if flat is None else flat:
            if e.typed.kind == MARQUEE and e.tre is not None and e.children:
                text = e.children[0].tre
                if text is not None:
                    runner = self.runners.get(e.tre)
                    if runner is None:
                        runner = MarqueeRunner(self.window, e.tre, text)
                        fresh.append(runner)
                    runner.text = text
                    live[e.tre] = runner
                    runner.configure(e.typed, e.wire.blocked if e.wire else False)
                    if e.wire is not None:
                        e.wire.tooltip_gate = runner.tooltip_gate
                        if not runner.hooked:  # the pointer over the box pauses the scroll
                            runner.hooked = True
                            e.wire.add_hook("enter", partial(runner.hover, True), always=True)
                            e.wire.add_hook("leave", partial(runner.hover, False), always=True)
        for box, runner in self.runners.items():
            if box not in live:
                runner.stop()
        self.runners = live
        for runner in live.values():
            runner.refresh()
        for runner in fresh:  # the first layout of a new surface may come after the build
            self.window.after(100, runner.refresh)

    def _wire(self, entry: Entry) -> None:
        """Give a node with handlers or state styles its tre listeners; a listener looks the
        handler up when the event arrives, so a reload that changes the handler needs no new
        listener."""
        if entry.tre is None:
            return
        if entry.wire is None:
            if _inert(entry):
                return
            entry.wire = Wire(
                entry.typed.handlers,
                tre=entry.tre,
                window=self.window,
                label=entry.typed.name or entry.typed.kind,
            )
        wire = entry.wire
        wire.states = entry.states
        wire.motion = entry.motion
        flag = entry.typed.props.get("Tooltip_When_Disabled")
        wire.tip_key = bool(getattr(flag, "value", False))
        wire.tip_auto = entry.typed.kind == MARQUEE
        if entry.typed.kind != MARQUEE:  # (a Marquee's box has its own gate)
            cut = entry.typed.props.get("Tooltip_When_Cut")
            gate = partial(self._text_is_cut, entry) if getattr(cut, "value", False) else None
            wire.tooltip_gate = gate
        if entry.typed.kind == FIELD_INPUT:
            self._ensure_field_events(entry)  # its states follow its box, which listens
            wire.listen_focus()  # its box draws the ring (``_wire_field`` links them)
        else:
            if any(state not in FLAG_STATES for state in wire.states):  # no pointer needed
                wire.listen()
            if entry.props.get("focusable"):
                wire.listen_focus()
            if str(entry.props.get("role")) == "button" or "On_Key_Down" in wire.handlers:
                wire.listen_keys()
            if "On_Key_Down" in wire.handlers:
                self._wire_block_keys(entry)
            self._ensure_click(entry)
            if entry.typed.kind == FIELD:
                self._wire_field(entry)
            if entry.typed.owner and not entry.typed.part and _pointer_parts(entry):
                self._wire_parts(entry)

    def _text_is_cut(self, entry: Entry) -> bool:
        """``Tooltip_When_Cut``: whether a Text inside the block is cut short, that is, whether the
        text at its own width is wider than the width the Text was given. Looked up when the
        pointer enters, from the entries as they are then."""

        def texts(entries: Sequence[Entry]) -> Iterator[Entry]:
            for e in entries:
                if e.typed.kind == "Text" and e.tre is not None:
                    yield e
                yield from texts(e.children)

        for e in texts(entry.children):
            node = e.tre
            assert node is not None
            try:
                font = {key: node.get(key) for key in TEXT_FONT}
                said, _ = self.window.measure_text(str(node.get("text")), **font)
                if said - float(node.get("layout_width")) > CUT_FIT:
                    return True
            except ValueError:  # a node that is gone
                continue
        return False

    def _wire_block_keys(self, entry: Entry) -> None:
        """A block's ``On_Key_Down``: the key that reaches the focused block, with its modifiers
        and the block's rectangle (a handler opens a menu beside it). The handler is looked up
        when the key arrives, so a reload that changes it needs no new listener."""
        assert entry.wire is not None and entry.tre is not None
        wire, tre = entry.wire, entry.tre

        def hook(event: Any) -> None:
            handler = wire.handlers.get("On_Key_Down")
            if handler is None or self.sink is None:
                return
            if reorder.takes_key(tre, event):
                return  # the engine's own: it raises ``reorder`` for this key, once
            self.sink(handler, "On_Key_Down", Raised(event, self.window, layout_rect(tre)))

        wire.key_hook = hook

    def _wire_parts(self, root: Entry) -> None:
        """A module's root block passes its hover and press on to the module's parts that have
        ``:hovered`` or ``:pressed`` styles (``MenuItem::label:pressed``), so a part is styled while
        the pointer is over, or presses, the block it belongs to (a Text takes no pointer itself).
        The parts are looked up when the event arrives, so a rebuild needs no new listener."""
        assert root.wire is not None
        wire = root.wire
        if "parts" in wire.wired:
            return
        wire.wired.add("parts")

        def follower(event: str) -> Callable[[], None]:
            def run() -> None:
                current = self.entry_of_wire.get(id(wire)) or next(
                    (e for e in self._flat() if e.wire is wire), None
                )
                if current is not None:
                    for part in _pointer_parts(current):
                        if part.wire is not None:
                            getattr(part.wire, event)()

            return run

        for event in ("enter", "leave", "down", "up"):
            wire.add_hook(event, follower(event))

    def _wire_field(self, entry: Entry) -> None:
        """A TextField's box: a press gives the text input the focus, and the box's hover and
        press are the text input's too (its ``Foreground`` states). The wires are looked up when
        an event arrives, so a rebuild that replaces the text input needs no new listener."""
        assert entry.wire is not None
        wire = entry.wire
        inner = field_input(entry)
        if inner is not None:
            self._wire(inner)  # the walk reaches the children after their box
        wire.focus_target = inner.tre if inner is not None else None
        wire.mirror = inner.wire if inner is not None else None
        if inner is not None and inner.wire is not None:
            inner.wire.focus_to = wire
        if "field" not in wire.wired:
            wire.wired.add("field")
            wire.add_hook("down", wire.focus_field)

            def follower(event: str, wire: Wire = wire) -> Callable[[], None]:
                return lambda: wire.follow(event)

            for event in ("enter", "leave", "down", "up"):
                wire.add_hook(event, follower(event))
        if inner is not None and inner.wire is not None:

            def block(blocked: bool, box: Entry = entry) -> None:
                self._block_field(box, blocked)

            inner.wire.on_block = block  # told by the next ``_sync``

    def _block_field(self, box: Entry, blocked: bool) -> None:
        """A disabled TextField takes no pointer and no keys (tre's ``disabled`` is an
        accessibility state only): its text input is read-only, takes no hit, says it is
        disabled, and gives up the focus. Enabled again, it has what the file declared."""
        inner = field_input(box)
        if inner is None or inner.tre is None or box.tre is None:
            return
        declared = inner.props
        changes: dict[str, Any] = {
            "hit_testable": not blocked,
            "disabled": blocked or bool(declared.get("disabled")),
            "read_only": blocked or bool(declared.get("read_only")),
            "focusable": not blocked and declared.get("focusable", True) is not False,
        }
        self.window.apply([(inner.tre, changes)])
        if blocked and inner.tre.get("focused"):
            # tre has no way to drop the focus but to give it away: the box takes it (a box that
            # no key or press can reach) and is not focusable again
            box.tre.set(focusable=True)
            box.tre.focus()
            box.tre.set(focusable=False)

    def _ensure_field_events(self, entry: Entry) -> None:
        """The text input's ``change``, ``submit``, ``input`` and ``key_down`` listeners
        (``On_Changed``, ``On_Submit``, ``On_Text_Commit``, ``On_Key_Down``), one each, once the
        node has a handler for it (``key_down`` is the node's one: tre gives it every key before
        the field acts and cannot be vetoed; the handler's ``event.stop()`` keeps the key from the
        surface above). A disabled field raises nothing, a read-only one raises no commit, and a
        commit that left the text as it was (``Max_Length`` refused the edit) raises none either."""
        wire, tre = entry.wire, entry.tre
        if tre is None or wire is None:
            return
        if "field:change" not in wire.wired:
            wire.field_text = str(tre.get("text") or "")
        for event, key in (
            ("change", "On_Changed"),
            ("submit", "On_Submit"),
            ("input", "On_Text_Commit"),
            ("key_down", "On_Key_Down"),
        ):
            token = f"field:{event}"
            # a node has one listener for an event, so ``change`` is always listened to: it keeps
            # the text a commit is compared to, whether or not the block has an ``On_Changed``
            if token in wire.wired or (key not in wire.handlers and event != "change"):
                continue
            wire.wired.add(token)

            def listener(raw: Any, wire: Wire = wire, key: str = key, tre: TreNode = tre) -> None:
                if key == "On_Changed":
                    wire.field_text = str(getattr(raw, "new_value", "") or "")
                handler = wire.handlers.get(key)
                if handler is None or wire.blocked or self.sink is None:
                    return
                if key == "On_Text_Commit":
                    if tre.get("read_only"):
                        return  # nothing was inserted
                    # tre raises ``input`` for an edit that ``Max_Length`` refused, with the text
                    # as it was: that commits nothing (Events and Actions, 2026-11-13)
                    if str(tre.get("text") or "") == wire.field_text:
                        return
                self.sink(handler, key, raw)

            tre.on(event, listener)

    def _sync(
        self,
        entries: Sequence[Entry],
        inherited: bool = False,
        flags: Mapping[str, tuple[bool, bool]] | None = None,
    ) -> None:
        """Tell every wire whether its block, or one above it, is disabled (``Enabled: false`` is
        tre's ``disabled`` in the node's properties), and what ``checked`` and ``selected`` the
        module root above a part holds (``flags``: module use -> its nearest block's two flags). A
        disabled block gets a ``click`` listener whatever its handlers, to swallow the click."""
        flags = flags or {}
        for e in entries:
            if e.wire is None and e.tre is not None:  # inert (``_inert``): nothing to tell
                if e.children:
                    self._sync(e.children, inherited, flags)
                continue
            own = bool(e.props.get("disabled"))
            owner = e.typed.owner or ""
            seen = flags.get(owner, (False, False))
            mine = seen
            if e.wire is not None:
                if not e.wire.owned:  # no control: the flags are the block's own props
                    e.wire.checked = bool(e.props.get("checked"))
                    e.wire.selected = bool(e.props.get("selected"))
                e.wire.invalid = bool(e.props.get("invalid"))
                # a text input is a part of its field: it shows ``disabled`` when the field is
                part = bool(e.typed.part) or e.typed.kind in (FIELD_INPUT, MARQUEE_TEXT)
                e.wire.sync(own, inherited, part, *seen)
                self._ensure_click(e)
                self._ensure_pointer(e, "On_Secondary_Click", "secondary_click")
                self._ensure_pointer(e, "On_Scroll", "wheel")
                self._ensure_middle(e)
                self._ensure_reorder(e)
                mine = (seen[0] or e.wire.checked, seen[1] or e.wire.selected)
            if e.tre is not None and e.typed.kind != FIELD_INPUT and e.props.get("focusable"):
                # tre's ``disabled`` blocks no focus: a disabled block, and every block under one,
                # leaves the Tab order (a TextField's text input does it in ``_block_field``)
                free = not (own or inherited)
                if e.tre.get("focusable") != free:
                    e.tre.set(focusable=free)
            self._sync(e.children, inherited or own, {**flags, owner: mine} if owner else flags)

    def _ensure_click(self, entry: Entry) -> None:
        """The one ``click`` listener of a node that has an ``On_Click`` or is disabled. It
        stops the event: tre's click bubbles to every ancestor's listener, and a clickable inside
        a clickable takes its click alone (as Material 3 expects), even when the handler raises.
        A disabled node swallows the click without running anything."""
        wire = entry.wire
        if entry.tre is None or wire is None or "On_Click" in wire.wired:
            return
        if "On_Click" not in wire.handlers and not wire.disabled and entry.tre not in self.controls:
            return
        wire.wired.add("On_Click")
        tre = entry.tre

        def listener(event: Any, wire: Wire = wire) -> None:
            stop = getattr(event, "stop", None)
            taken = True  # a raising handler takes the click too
            try:
                taken = self._run_click(wire, tre, event)
            finally:
                if taken and stop is not None:
                    stop()

        entry.tre.on("click", listener)

    def _run_click(self, wire: Wire, tre: TreNode, event: Any) -> bool:
        """What a click on the block does: nothing for a disabled block, else the control first (the
        handler sees the new state), then ``On_Click``; a control may refuse a click (an Enter on a
        Toggle). ``False`` when the block has no handler and no control (the click goes on to the
        blocks above)."""
        if wire.blocked:
            return True
        handler = wire.handlers.get("On_Click")
        ctl = self.controls.get(tre)
        if handler is None and ctl is None:  # the node was disabled once, and has no handler
            return False
        if ctl is not None:
            if not ctl.accepts(event):
                return True
            ctl.clicked(event)
        if handler is not None and self.sink is not None:
            self.sink(handler, "On_Click", Raised(event, self.window, layout_rect(tre)))
        return True

    def _ensure_middle(self, entry: Entry) -> None:
        """``On_Middle_Click``: tre has no middle click event, only ``pointer_down`` and
        ``pointer_up`` with ``button == "middle"``, so the node's state hooks (the one listener the
        node takes of each) do it: a middle press that is released on the same node is a click. A
        disabled block raises nothing (its hooks do not run). Unlike the other pointer events it
        does not stop the event: a block above that has the handler too hears it as well.
        The handler's event has ``button == "middle"`` and the pointer's position."""
        wire = entry.wire
        key = "On_Middle_Click"
        if entry.tre is None or wire is None or key in wire.wired or key not in wire.handlers:
            return
        wire.wired.add(key)
        pressed = [False]

        def down() -> None:
            pressed[0] = getattr(wire.event, "button", None) == "middle"

        def up() -> None:
            event = wire.event
            was, pressed[0] = pressed[0], False
            if not was or getattr(event, "button", None) != "middle":
                return
            handler = wire.handlers.get(key)
            if handler is None or self.sink is None:  # a reload dropped the handler
                return
            raw = SimpleNamespace(
                window_x=getattr(event, "window_x", None),
                window_y=getattr(event, "window_y", None),
                window=self.window,
                window_rect=layout_rect(entry.tre),
                button="middle",
            )
            self.sink(handler, key, raw)

        wire.add_hook("down", down)
        wire.add_hook("up", up)

    def _ensure_reorder(self, entry: Entry) -> None:
        """``On_Reorder``: the one ``reorder`` listener of a list (a block with ``Reorderable``)
        that has the handler, on an engine that has the feature. The engine moves nothing: it says
        which row goes where, and the module that holds the list sends it again in the new order,
        which the binder follows. The handler's event has ``from_index`` and ``to_index`` (the
        row's place among the list's rows before and after, 0 is the first), ``count`` and
        ``reason`` (``"pointer"`` or ``"keyboard"``). A drag that is canceled raises nothing, and
        neither does a disabled list; the event does not bubble, so a list hears only its own."""
        wire = entry.wire
        key = reorder.EVENT
        if entry.tre is None or wire is None or key in wire.wired or key not in wire.handlers:
            return
        if not reorder.supported():
            return
        wire.wired.add(key)

        def listener(event: Any, wire: Wire = wire) -> None:
            handler = wire.handlers.get(key)
            if wire.blocked or handler is None or self.sink is None:  # a reload dropped it
                return
            raw = SimpleNamespace(
                from_index=getattr(event, "from_index", None),
                to_index=getattr(event, "to_index", None),
                count=getattr(event, "count", None),
                reason=getattr(event, "reason", None),
            )
            self.sink(handler, key, raw)

        entry.tre.on("reorder", listener)

    def _ensure_pointer(self, entry: Entry, key: str, tre_event: str) -> None:
        """The one ``secondary_click`` or ``wheel`` listener of a node that has ``key``
        (``On_Secondary_Click``, ``On_Scroll``) or is disabled. Like the click it stops the event
        (the nearest block with the handler takes it alone; a disabled one swallows it); a block
        with no handler of its own has no listener, so the event bubbles to the nearest ancestor
        that has. A secondary click is its own tre event: it never reaches an ``On_Click``. The
        handler's event is a plain record: ``button`` is ``"secondary"``; a wheel step has
        ``delta``, +1 for one step down and -1 for one step up (the sign of tre's ``delta_y``; a
        purely sideways wheel raises nothing)."""
        wire = entry.wire
        if entry.tre is None or wire is None or key in wire.wired:
            return
        if key not in wire.handlers and not wire.disabled:
            return
        wire.wired.add(key)

        def listener(event: Any, wire: Wire = wire) -> None:
            stop = getattr(event, "stop", None)
            handler = wire.handlers.get(key)
            if not wire.blocked and handler is None:  # a reload dropped the handler
                return
            try:
                if wire.blocked or handler is None or self.sink is None:
                    return
                raw = SimpleNamespace(
                    window_x=getattr(event, "window_x", None),
                    window_y=getattr(event, "window_y", None),
                    window=self.window,
                    window_rect=layout_rect(entry.tre),
                )
                if key == "On_Scroll":
                    dy = getattr(event, "delta_y", None) or 0.0
                    if dy == 0:
                        return
                    raw.delta = 1.0 if dy > 0 else -1.0
                else:
                    raw.button = "secondary"
                self.sink(handler, key, raw)
            finally:
                if stop is not None:
                    stop()

        entry.tre.on(tre_event, listener)

    def update(self, changes: Sequence[tuple[str, str, Value]]) -> list[BindError]:
        """Set new typed values on named nodes: ``(node id, TDL key, value)``.

        Each is converted by the same table row that built the node. A value that converts to what
        the node already has makes no call; the rest go to tre in one ``Window.apply``. A bad
        value is returned as an error and leaves that property as it was.
        """
        errors: list[BindError] = []
        by_node: dict[str, dict[str, Any]] = {}
        touched: set[str] = set()  # nodes whose control reads something that changed
        walk = False  # a change that reaches other blocks: the whole tree is looked at again
        texts: list[tuple[str, str]] = []  # a field's text the shell sets: its wire remembers it
        for node_id, key, value in changes:
            kind = self.kinds.get(node_id)
            row = BLOCKS.get(kind) if kind else None
            key_row = (row.style.get(key) or row.keys.get(key)) if row else None
            if row is None or key_row is None or node_id not in self.nodes:
                errors.append(BindError(f"cannot update {key} on {node_id}", value.origin))
                continue
            converted = _convert(key, key_row, value, errors)
            if converted is None:
                continue
            converted = self._line_height_after(node_id, converted)
            reorder.prepare(converted)
            if not key_row.tre:  # a key that gives tre nothing: a control reads it
                self.dynamic.setdefault(node_id, {})[key] = value
                touched.add(node_id)
                walk = walk or key not in VALUE_KEYS
            have = self.applied.setdefault(node_id, {})
            fresh = {n: v for n, v in converted.items() if n not in have or have[n] != v}
            if kind == FIELD_INPUT and "text" in fresh:
                tre = self.nodes[node_id]
                if tre.get("text") == fresh["text"]:
                    # the module echoes what the user typed: setting it again would put the caret
                    # at the end of the text
                    have["text"] = fresh.pop("text")
                else:
                    texts.append((node_id, str(fresh["text"])))
            wire = self.wires.get(node_id)
            if wire is not None and wire.saved:
                # a state holds some of these: the base value waits under it
                held = {n: v for n, v in fresh.items() if n in wire.saved}
                wire.saved.update(held)
                have.update(held)
                fresh = {n: v for n, v in fresh.items() if n not in held}
            if fresh:
                by_node.setdefault(node_id, {}).update(fresh)
        if by_node:
            eased: dict[str, dict[str, Any]] = {}
            for node_id, props in by_node.items():
                motion = self.motions.get(node_id)
                if motion is not None and any(n in motion.props for n in props):
                    eased[node_id] = {n: v for n, v in props.items() if n in motion.props}
            try:
                self.window.apply(
                    [
                        (self.nodes[i], {n: v for n, v in p.items() if n not in eased.get(i, ())})
                        for i, p in by_node.items()
                    ]
                )
            except ValueError as exc:
                for node_id in by_node:
                    errors.append(BindError(f"{node_id}: {exc}", Origin("<tre>", 1, 1)))
                return errors
            for node_id, props in by_node.items():
                self.applied[node_id].update(props)
            for node_id, text in texts:
                wire = self.wires.get(node_id)
                if wire is not None and node_id in by_node:
                    wire.field_text = text
            for node_id, props in eased.items():
                left = start_motion(self.nodes[node_id], props, self.motions[node_id])
                if left:  # tre could not ease these: they jump
                    self.nodes[node_id].set(**left)
            touched.update(i for i, p in by_node.items() if p.keys() & CONTROL_PROPS)
            walk = walk or any(p.keys() & FLAG_PROPS for p in by_node.values())
            if any("disabled" in props or "focusable" in props for props in by_node.values()):
                self._sync(self.entries)  # a block above may have been disabled or enabled
                self._marquees()
            else:
                for node_id in by_node:
                    runner = self._runner_of(node_id)
                    if runner is not None:
                        runner.refresh()
        for node_id in touched:
            node = self.nodes.get(node_id)
            ctl = self.controls.get(node) if node is not None else None
            if ctl is not None:
                ctl.sync()
        if walk:
            self._sync(self.entries)
        return errors

    def _runner_of(self, node_id: str) -> MarqueeRunner | None:
        """The scroll of the Marquee that the node ``node_id`` is, or is the text of."""
        kind = self.kinds.get(node_id)
        tre = self.nodes.get(node_id)
        if tre is None or kind not in (MARQUEE, MARQUEE_TEXT):
            return None
        box = tre if kind == MARQUEE else tre.parent()
        return self.runners.get(box) if box is not None else None

    def dispose(self) -> None:
        """Free the whole subtree. Safe to call twice."""
        if self.disposed:
            return
        self.disposed = True
        for runner in self.runners.values():
            runner.stop()
        self.runners.clear()
        for ctl in self.controls.values():
            ctl.stop()
        self.controls.clear()
        for root in self.roots:
            root.destroy()
        self.roots.clear()
        self.nodes.clear()


def _suggest(word: str, choices: Sequence[str]) -> str:
    close = difflib.get_close_matches(word, list(choices), n=3, cutoff=0.5)
    if close:
        return f"did you mean {', '.join(close)}?"
    return f"allowed: {', '.join(sorted(choices))}"


_UNRESOLVED = (SlotValue, TokenRef)  # a value the model should have resolved before binding


TRE_FONT_SIZE = 16.0  # the size tre sets text in when none is given


def line_ratio(pixels: float, font_size: float | None) -> float:
    """tre's ``line_height`` (a multiple of the font size) for a line ``pixels`` high."""
    return float(pixels) / float(font_size or TRE_FONT_SIZE)


def _convert(key: str, row: KeyRow, value: Value, errors: list[BindError]) -> dict[str, Any] | None:
    if isinstance(value, _UNRESOLVED):
        if isinstance(value, SlotValue):
            errors.append(BindError(f"{key}: a slot was not evaluated", value.origin))
        else:
            errors.append(
                BindError(f"{key}: the token ${value.path} was not resolved", value.origin)
            )
        return None
    try:
        return CONVERTERS[row.convert](value, row.tre, row.choices)
    except BindError as exc:
        errors.append(BindError(f"{key}: {exc.message}", exc.origin, exc.hint))
        return None


def convert_states(node: Node, errors: list[BindError]) -> dict[str, dict[str, Any]]:
    """The tre properties of each of ``node``'s style states, by the table row that converts the
    same key in the base style. An empty state is left out."""
    row = BLOCKS.get(node.kind)
    out: dict[str, dict[str, Any]] = {}
    if row is None:
        return out
    for state, values in node.states.items():
        props: dict[str, Any] = {}
        for key, value in values.items():
            key_row = row.style.get(key)
            if key_row is None:
                hint = _suggest(key, list(row.style))
                errors.append(
                    BindError(
                        f"unknown key {key} in the {state} style of {node.kind}", value.origin, hint
                    )
                )
                continue
            converted = _convert(key, key_row, value, errors)
            if converted is not None:
                props.update(converted)
        if "line_height" in props:
            font = props.get("font_size") or _written_font_size(node)
            props["line_height"] = line_ratio(props["line_height"], font)
        if props:
            out[state] = props
    return out


def _written_font_size(node: Node) -> float | None:
    """The ``Font_Size`` the block itself was written with (a state that sets only
    ``Line_Height`` is a multiple of that), or ``None``: tre's own."""
    for values in (node.style, node.props):
        value = values.get("Font_Size")
        if isinstance(value, Number):
            return float(value.value)
    return None


def entry_states(node: Node) -> dict[str, dict[str, Any]]:
    """What a built node shows and listens for: its converted state styles. A kind tre sends no
    pointer events (a ``Text``) has no ``hovered`` or ``pressed``, unless it is a part of a module
    (``MenuItem::label:pressed``): its root passes its hover and press on to it
    (``View._wire_parts``); its ``disabled`` still shows."""
    if not node.states:
        return {}
    states = convert_states(node, [])
    if node.kind in NO_POINTER_BLOCKS and not node.part:
        return {s: v for s, v in states.items() if s in FLAG_STATES}
    return states


def _plan(
    node: Node | UseNode | IfNode | ForNode,
    path: str,
    extra: Mapping[str, Any],
    errors: list[BindError],
    index: _Index | None,
    seen: dict[str, Origin],
) -> dict[str, Any] | None:
    """The spec ``Window.build`` takes for ``node``; ``index`` (when given) records where each
    path and tre property came from, which only the translation of a tre error needs."""
    if not isinstance(node, Node):
        if isinstance(node, UseNode):
            hint = "the model expands a module call before binding"
            errors.append(
                BindError(f"the module call {node.module} was not expanded", node.origin, hint)
            )
            return None
        word = "If" if isinstance(node, IfNode) else "For"
        hint = "the model resolves it to the blocks that show before binding"
        errors.append(BindError(f"{word} was not resolved", node.origin, hint))
        return None
    if index is not None:
        index.nodes[path] = node.origin
    row: BlockRow | None = BLOCKS.get(node.kind)
    if row is None:
        errors.append(
            BindError(f"unknown block {node.kind}", node.origin, _suggest(node.kind, list(BLOCKS)))
        )
        return None

    props: dict[str, Any] = {}
    node_props, node_style = node.props, node.style
    if node_props and node_style:
        for key in node_props.keys() & node_style.keys():
            errors.append(
                BindError(
                    f"{key} is written both in the block and in its Style",
                    node_style[key].origin,
                    f"keep one; the other is at {node_props[key].origin}",
                )
            )
    for scope, values, allowed in (
        ("", node_props, ALLOWED[node.kind]),  # a style key may be written on the block
        ("Style ", node_style, row.style),
    ):
        for key, value in values.items():
            key_row = allowed.get(key)
            if key_row is None:
                errors.append(
                    BindError(
                        f"unknown {scope}key {key} in {node.kind}",
                        value.origin,
                        _suggest(key, list(allowed)),
                    )
                )
                continue
            if isinstance(value, _UNRESOLVED):
                converted = _convert(key, key_row, value, errors)
                if converted is None:
                    continue
            else:  # as ``_convert``, without the call
                try:
                    converted = CONVERTERS[key_row.convert](value, key_row.tre, key_row.choices)
                except BindError as exc:
                    errors.append(BindError(f"{key}: {exc.message}", exc.origin, exc.hint))
                    continue
            props.update(converted)
            if index is not None:
                for tre_name in converted:
                    index.props[(path, tre_name)] = value.origin
    if node.states:
        convert_states(node, errors)  # a state style is checked like the base style
    if "Transition" in node_style or "Transition" in node_props:
        errors.extend(check_motion(node))
    for need in row.required:
        options = (need,) if isinstance(need, str) else need
        if not any(k in node.props or k in node.style for k in options):
            errors.append(BindError(f"{node.kind} needs {' or '.join(options)}", node.origin))
    if node.children and not row.children_ok:
        errors.append(BindError(f"{node.kind} cannot have children", node.origin))
    if node.kind == "ScrollBox" and len(node.children) > 1:
        errors.append(
            BindError(
                "a ScrollBox scrolls one child",
                node.origin,
                "put the entries in a FlexBox and the FlexBox in the ScrollBox",
            )
        )

    for name, default in row.defaults.items():
        props.setdefault(name, default)
    props.update(row.fixed)
    props.update(extra)
    reorder.prepare(props)
    if "line_height" in props:  # written in pixels, tre takes a multiple of the font size
        props["line_height"] = line_ratio(props["line_height"], props.get("font_size"))
    if node.kind == "Spacer":  # no pointer events unless it has a click to run
        props.setdefault("hit_testable", bool(_POINTER_EVENTS & node.handlers.keys()))
    if node.kind in DECORATIVE:  # an image or a shape is not announced unless it has a Label
        props.setdefault("a11y_hidden", "label" not in props)
    if "focusable" not in props and default_focusable(node):  # a block that takes input
        props["focusable"] = True
    if row.post:
        POSTS[row.post](props, node)

    spec: dict[str, Any] = {"kind": row.tre_kind, "props": props}
    if node.name is not None:
        if node.name in seen:
            errors.append(BindError(f'the name "{node.name}" is used twice', node.origin))
        seen[node.name] = node.origin
        spec["id"] = node.name
    if node.children:
        children: list[dict[str, Any]] = []
        child_extra = row.child_props
        for child in node.children:
            child_path = f"{path}.children[{len(children)}]" if index is not None else ""
            planned = _plan(child, child_path, child_extra, errors, index, seen)
            if planned is not None:
                children.append(planned)
        if children:
            spec["children"] = children
    return spec


def _translate(exc: ValueError, index: _Index, fallback: Origin) -> BindError:
    message = str(exc)
    m = _TRE_ERROR.match(message)
    if m is None:
        return BindError(message, fallback)
    path = m["path"]
    origin = index.nodes.get(path, fallback)
    if m["id"]:
        return BindError(m["message"], origin)
    prop = _TRE_PROP.search(m["message"])
    if prop and (path, prop["prop"]) in index.props:
        origin = index.props[(path, prop["prop"])]
    return BindError(m["message"], origin)


def build(
    nodes: Sequence[Node | UseNode | IfNode | ForNode],
    window: Window,
    parent: TreNode | None = None,
) -> View:
    """Bind ``nodes`` under ``parent`` (default ``window.root``). Raises :class:`BindFailed` and
    builds nothing if any value is wrong."""
    errors: list[BindError] = []
    plans: list[tuple[Node, dict[str, Any]]] = []
    seen: dict[str, Origin] = {}
    for node in nodes:
        spec = _plan(node, "spec", {}, errors, None, seen)
        if spec is not None and isinstance(node, Node):
            plans.append((node, spec))
    if errors:
        errors.sort(key=lambda e: (e.origin.file, e.origin.line, e.origin.column))
        raise BindFailed(errors)

    built: list[TreNode] = []
    try:
        for node, spec in plans:
            try:
                built.append(window.build(spec)[0])
            except ValueError as exc:
                index = _Index()
                _plan(node, "spec", {}, [], index, {})
                raise BindFailed([_translate(exc, index, node.origin)]) from exc
    except BindFailed:
        for root in built:
            root.destroy()
        raise
    view = View(window, [], {}, parent=parent)
    for (node, spec), root in zip(plans, built, strict=True):
        view.entries.append(make_entry(node, spec, root))
        (parent or window.root).add_child(root)
    view.reindex()
    return view


def make_entry(node: Node, spec: dict[str, Any], tre: TreNode) -> Entry:
    """The entry of a built node and, below it, of its children (the spec and the tre node mirror
    the typed tree one to one). The entry takes the spec's props: the spec is not used again."""
    children: Sequence[Entry] = ()
    if node.children:
        kids = [c for c in node.children if isinstance(c, Node)]
        if kids:
            children = [
                make_entry(c, sp, t)
                for c, sp, t in zip(kids, spec.get("children", []), tre.children(), strict=True)
            ]
    states = entry_states(node) if node.states else {}
    motion = motion_of(node) if "Transition" in node.style or "Transition" in node.props else None
    return Entry(node, tre, spec["props"], children, states=states, motion=motion)
