"""``Reorderable`` (Reorderable Adoption): the keys on Box, FlexBox and ScrollBox, ``On_Reorder``,
the capability check and the degrade on an engine without the feature.

The tests that need the engine's feature (tesserae-engine 0.6.18, development channel only) are
skipped on the stable engine with their reason; every other test runs on both, and a test that
needs "no feature" patches the capability, so it runs on both too."""

from __future__ import annotations

from typing import Any

import pytest
from tess_re import Window

from tess_shell.binder import reorder
from tess_shell.binder.build import View, build
from tess_shell.binder.model import Bool, Enum, Handler, Length, Node, Number, Origin
from tess_shell.binder.tables import BLOCKS
from tess_shell.model.args import event_record
from tess_shell.module import Event
from tess_shell.reorder_notes import reorder_notes
from tess_shell.schema import blocks, docs

needs_engine = pytest.mark.skipif(
    not reorder.supported(),
    reason="needs tesserae-engine 0.6.18 (development channel): Reorderable",
)
LIST_KINDS = ("Box", "FlexBox", "ScrollBox")


def row(name: str, marked: bool = True) -> Node:
    props: dict[str, Any] = {"Width": Length(40), "Height": Length(30), "Focusable": Bool(True)}
    if marked:
        props["Reorder_Row"] = Bool(True)
    return Node("FlexBox", name=name, props=props)


def listing(*extra: tuple[str, Any], rows: int = 3, handler: bool = True, **kw: Any) -> Node:
    props: dict[str, Any] = {
        "Flex": Enum("HORIZONTAL"),
        "Reorderable": Bool(True),
        "Reorder_Items": Enum("MARKED"),
        **dict(extra),
    }
    handlers = {"On_Reorder": Handler("moved", use="L@1")} if handler else {}
    kids = (row("lead", marked=False), *(row(f"r{i}") for i in range(rows)))
    return Node("FlexBox", name="list", props=props, handlers=handlers, children=kids)


def rig(node: Node) -> tuple[Window, View, list[tuple[str, str, Any]]]:
    window = Window(width=300, height=100)
    seen: list[tuple[str, str, Any]] = []
    view = build([node], window)
    view.sink = lambda h, key, raw: seen.append((h.action, key, raw))
    window.advance(0.05)
    return window, view, seen


# -- the tables and the schema ------------------------------------------------------------------


def test_the_list_keys_are_on_three_blocks_and_the_row_keys_on_every_block() -> None:
    list_keys = ("Reorderable", "Reorder_Axis", "Reorder_Items", "Reorder_Line_Color")
    for kind, table in BLOCKS.items():
        if "." in kind:
            continue
        for key in ("Reorder_Row", "Reorder_Exempt", "Reorder_Handle"):
            assert key in table.keys, (kind, key)
        for key in list_keys:
            assert (key in table.keys) == (kind in LIST_KINDS), (kind, key)
    for kind in LIST_KINDS:
        assert "On_Reorder" in blocks.BLOCK_EVENTS[kind]
    assert "On_Reorder" in blocks.EVENT_KEYS and docs.EVENT_DOCS["On_Reorder"]


def test_every_reorder_property_is_one_a_key_gives() -> None:
    given = {n for r in BLOCKS.values() for k in r.keys.values() for n in k.tre}
    assert reorder.KEY_PROPS <= given
    assert set(reorder.KEY_DEFAULTS) <= {k for r in BLOCKS.values() for k in r.keys}


def test_the_event_record_has_the_reorder_fields_in_the_lowercase_family() -> None:
    from types import SimpleNamespace

    raw = SimpleNamespace(from_index=2, to_index=0, count=5, reason="pointer", item=object())
    record = event_record("On_Reorder", raw)
    assert record == {
        "name": "reorder",
        "from_index": 2,
        "to_index": 0,
        "count": 5,
        "reason": "pointer",
    }
    event = Event("reorder", "L@1", from_index=1, to_index=2, count=3, reason="keyboard")
    assert (event.from_index, event.to_index, event.count, event.reason) == (1, 2, 3, "keyboard")


# -- the capability and the degrade -------------------------------------------------------------


def test_without_the_feature_the_keys_are_accepted_and_left_out(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(reorder, "supported", lambda: False)
    node = listing(("Reorder_Axis", Enum("HORIZONTAL")), ("Reorder_Ghost_Opacity", Number(0.5)))
    _, view, seen = rig(node)  # no error, and no listener (an engine without it refuses one)
    (root,) = view.roots
    assert root.children()[1].get("focusable") is True
    assert not any(name in reorder.KEY_PROPS for name in view.entries[0].props)
    assert seen == []


def test_a_row_key_alone_is_also_left_out_without_the_feature(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(reorder, "supported", lambda: False)
    props: dict[str, object] = {"reorder_row": True, "width": 4}
    reorder.prepare(props)
    assert props == {"width": 4}


def test_prepare_with_the_feature_makes_the_engine_say_nothing_unless_asked(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(reorder, "supported", lambda: True)
    plain: dict[str, object] = {"reorderable": True}
    reorder.prepare(plain)
    assert plain == {"reorderable": True, "reorder_announce": ""}
    asked: dict[str, object] = {"reorderable": True, "reorder_announce": "Moved {position}"}
    reorder.prepare(asked)
    assert asked["reorder_announce"] == "Moved {position}"
    off: dict[str, object] = {"reorderable": False}
    reorder.prepare(off)
    assert off == {"reorderable": False}


def test_the_capability_is_read_once() -> None:
    reorder.supported.cache_clear()
    first = reorder.supported()
    assert reorder.supported() is first
    assert reorder.supported.cache_info().misses == 1


def test_the_check_warns_once_for_a_block_that_uses_the_keys_on_an_engine_without_them() -> None:
    origin = Origin("Shell.tdl", 7, 3)
    node = Node(
        "FlexBox",
        props={"Reorderable": Bool(True), "Reorder_Axis": Enum("HORIZONTAL")},
        handlers={"On_Reorder": Handler("moved")},
        origin=origin,
    )
    plain = Node("FlexBox", props={"Width": Length(4)}, children=(node,))
    shells = {"a": {"x": plain}, "b": (plain,)}
    found = reorder_notes(shells, supported=False)
    assert len(found) == 1
    assert (found[0].file, found[0].line, found[0].severity) == ("Shell.tdl", 7, "warning")
    assert found[0].rule == "reorder-no-effect"
    assert "Reorder_Axis, Reorderable, On_Reorder" in found[0].message
    assert reorder_notes(shells, supported=True) == []


# -- the engine's feature -----------------------------------------------------------------------


@needs_engine
def test_the_keys_reach_the_engine_and_the_shell_announces_instead_of_it() -> None:
    _, view, _ = rig(
        listing(
            ("Reorder_Axis", Enum("HORIZONTAL")),
            ("Reorder_Ghost", Bool(False)),
            ("Reorder_Ghost_Opacity", Number(0.5)),
            ("Reorder_Line_Thickness", Number(3)),
        )
    )
    (root,) = view.roots
    assert root.get("reorderable") is True
    assert root.get("reorder_items") == "marked"
    assert root.get("reorder_axis") == "horizontal"
    assert root.get("reorder_ghost") is False
    assert root.get("reorder_ghost_opacity") == 0.5
    assert root.get("reorder_line_thickness") == 3
    assert root.get("reorder_announce") == ""  # the module says "name, position N of M"
    lead, *rows = root.children()
    assert [r.get("reorder_row") for r in rows] == [True, True, True]
    assert lead.get("reorder_row") is False


@needs_engine
def test_the_announcement_may_be_the_engines_when_the_file_asks() -> None:
    from tess_shell.binder.model import Text

    _, view, _ = rig(listing(("Reorder_Announce", Text("Moved to {position}"))))
    assert view.roots[0].get("reorder_announce") == "Moved to {position}"


@needs_engine
def test_alt_arrow_raises_on_reorder_with_the_places_among_the_rows() -> None:
    window, view, seen = rig(listing())
    rows = view.roots[0].children()[1:]
    rows[1].focus()
    window.simulate("key_down", key="arrow_left", alt=True)
    assert [(a, k) for a, k, _ in seen] == [("moved", "On_Reorder")]
    raw = seen[0][2]
    assert (raw.from_index, raw.to_index, raw.count, raw.reason) == (1, 0, 3, "keyboard")
    assert event_record("On_Reorder", raw)["to_index"] == 0
    assert view.roots[0].children()[1:] == rows  # the engine moves nothing


@needs_engine
def test_the_first_row_cannot_move_before_the_rows_and_nothing_is_raised() -> None:
    window, view, seen = rig(listing())
    view.roots[0].children()[1].focus()
    window.simulate("key_down", key="arrow_left", alt=True)
    assert seen == []


@needs_engine
def test_a_disabled_list_raises_nothing() -> None:
    window, view, seen = rig(listing(("Enabled", Bool(False))))
    view.roots[0].children()[2].focus()
    window.simulate("key_down", key="arrow_right", alt=True)
    assert seen == []


@needs_engine
def test_a_list_without_the_handler_has_no_listener_and_the_engine_still_works() -> None:
    window, view, seen = rig(listing(handler=False))
    view.roots[0].children()[2].focus()
    window.simulate("key_down", key="arrow_right", alt=True)
    assert seen == []


@needs_engine
def test_update_turns_the_list_off_and_on() -> None:
    from tess_shell.binder.model import Bool as B

    _, view, _ = rig(listing())
    assert view.update([("list", "Reorderable", B(False))]) == []
    assert view.roots[0].get("reorderable") is False


def keyed(*keys: str) -> Node:
    """A list whose rows have ``On_Key_Down``, as a module's rows do for the keys it gives a row."""
    base = listing()
    kids = tuple(
        Node(
            k.kind,
            name=k.name,
            props=k.props,
            handlers={"On_Key_Down": Handler("key", use="L@1")},
            children=k.children,
        )
        for k in base.children
        if isinstance(k, Node)
    )
    return Node(base.kind, name=base.name, props=base.props, handlers=base.handlers, children=kids)


@needs_engine
def test_the_engines_alt_arrow_does_not_also_reach_the_rows_on_key_down() -> None:
    window, view, seen = rig(keyed())
    rows = view.roots[0].children()[1:]
    rows[1].focus()
    window.simulate("key_down", key="arrow_left", alt=True)
    assert [k for _, k, _ in seen] == ["On_Reorder"]  # one move, not two
    seen.clear()
    window.simulate("key_down", key="arrow_left")  # a plain arrow is the module's
    window.simulate("key_down", key="arrow_left", alt=True, shift=True)
    assert [k for _, k, _ in seen] == ["On_Key_Down", "On_Key_Down"]


@needs_engine
def test_a_row_that_is_not_a_row_of_the_list_still_hears_its_alt_arrows() -> None:
    window, view, seen = rig(keyed())
    view.roots[0].children()[0].focus()  # ``lead``: not marked, so not a row
    window.simulate("key_down", key="arrow_right", alt=True)
    assert [k for _, k, _ in seen] == ["On_Key_Down"]


def test_without_the_feature_the_rows_hear_their_alt_arrows(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(reorder, "supported", lambda: False)
    window, view, seen = rig(keyed())
    view.roots[0].children()[2].focus()
    window.simulate("key_down", key="arrow_left", alt=True)
    assert [k for _, k, _ in seen] == ["On_Key_Down"]
