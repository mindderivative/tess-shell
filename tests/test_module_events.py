"""Module events (Module Events): a module declares ``Events { Finished { } }``, raises one
with ``ctx.emit`` and the handler the user wrote on the call (``On_Finished``) runs, with the
plain data readable as ``event.data``. Declared names only; nothing runs without a binding; caps;
the export."""

from __future__ import annotations

import threading
from typing import Any

import pytest
import tess_dl

from tess_shell.schema.export import _declared_events
from tess_shell.schema.shell import read_module
from tests.launcher_rig import Loop
from tests.widgets_live import running

LOOP = Loop()
HEAD = "---\nTDL: 0.2\nShell: 0.1\nName: X\n---\n"

DRIVER = """
Module {
    Events {
        Finished { Description: "The work is done" }
        Progress { Description: "A step" }
    }
    FlexBox { Name: Root, Width: 10, Height: 10 }
}
"""


def driver(call: str) -> Any:
    return running(f"Driver {{ {call} }}", driver=DRIVER, call_soon=LOOP.call_soon)


def settle(w: Any) -> None:
    for _ in range(4):
        LOOP.drain()
        w.flush()
        w.advance(16)


def seen(w: Any) -> list[Any]:
    return w.host.loaded["Driver"].instance.seen


def emitter(w: Any) -> Any:
    return w.host.loaded["Driver"].ctx


def test_an_event_reaches_the_handler_on_the_call_with_its_data_readable() -> None:
    with driver(
        'On_Finished { Action: Call, Target: "Driver.pressed", '
        "label: <| event.data.label |>, n: <| event.data.n |> }"
    ) as w:
        emitter(w).emit("Finished", data={"label": "Tea", "n": 3})
        assert seen(w) == []  # delivered on the loop, not at the call
        settle(w)
        ((kind, _use, args),) = seen(w)
        assert kind == "pressed" and args["label"] == "Tea" and args["n"] == 3
        w.host.stop_all()


def test_a_handler_with_no_arguments_runs_too() -> None:
    with driver('On_Finished { Action: Call, Target: "Driver.pressed" }') as w:
        emitter(w).emit("Finished")
        settle(w)
        assert [s[0] for s in seen(w)] == ["pressed"]
        w.host.stop_all()


def test_an_event_nobody_bound_does_nothing_and_is_not_an_error() -> None:
    with driver("") as w:
        emitter(w).emit("Finished", data={"a": 1})
        settle(w)
        assert seen(w) == [] and not w.warnings()
        w.host.stop_all()


def test_only_the_use_that_is_named_hears_it() -> None:
    calls = (
        'Driver { On_Finished { Action: Call, Target: "Driver.pressed", n: 1 } } '
        'Driver { Name: two, On_Finished { Action: Call, Target: "Driver.pressed", n: 2 } }'
    )
    with running(calls, driver=DRIVER, call_soon=LOOP.call_soon) as w:
        uses = list(emitter(w).uses)
        assert len(uses) == 2
        emitter(w).emit("Finished", use=uses[1])
        settle(w)
        assert [s[2]["n"] for s in seen(w)] == [2]
        emitter(w).emit("Finished")  # no use: every use of the module
        settle(w)
        assert sorted(s[2]["n"] for s in seen(w)) == [1, 2, 2]
        w.host.stop_all()


def test_an_undeclared_name_and_bad_data_are_errors_at_the_call() -> None:
    with driver('On_Finished { Action: Call, Target: "Driver.pressed" }') as w:
        ctx = emitter(w)
        with pytest.raises(ValueError, match="does not declare the event 'Other'"):
            ctx.emit("Other")
        with pytest.raises(ValueError, match="data.x"):
            ctx.emit("Finished", data={"x": object()})
        with pytest.raises(ValueError, match="over 4096 bytes"):
            ctx.emit("Finished", data={"x": "a" * 5000})
        settle(w)
        assert seen(w) == []
        w.host.stop_all()


def test_the_data_a_handler_reads_is_a_copy() -> None:
    with driver(
        'On_Finished { Action: Call, Target: "Driver.pressed", v: <| event.data.items[0] |> }'
    ) as w:
        data = {"items": [1, 2]}
        emitter(w).emit("Finished", data=data)
        data["items"][0] = 99  # after the call: not seen by the handler
        settle(w)
        assert seen(w)[0][2]["v"] == 1
        w.host.stop_all()


def test_an_emit_from_another_thread_arrives_on_the_loop_in_order() -> None:
    with driver(
        'On_Finished { Action: Call, Target: "Driver.pressed", n: <| event.data.n |> }'
    ) as w:
        ctx = emitter(w)

        def work() -> None:
            for n in range(5):
                ctx.emit("Finished", data={"n": n})

        thread = threading.Thread(target=work)
        thread.start()
        thread.join()
        assert seen(w) == []
        settle(w)
        assert [s[2]["n"] for s in seen(w)] == [0, 1, 2, 3, 4]
        w.host.stop_all()


def test_more_than_a_hundred_events_a_second_are_dropped_with_one_warning() -> None:
    with driver('On_Finished { Action: Call, Target: "Driver.pressed" }') as w:
        ctx = emitter(w)
        for _ in range(150):
            ctx.emit("Finished")
        settle(w)
        assert len(seen(w)) == 100
        assert len([x for x in w.warnings() if "events a second" in x]) == 1
        w.host.stop_all()


def test_a_key_for_an_event_the_module_does_not_declare_is_an_error_at_load() -> None:
    with pytest.raises(AssertionError):  # running() asserts the shell file reads
        with driver('On_Missing { Action: Call, Target: "Driver.pressed" }') as w:
            w.host.stop_all()


def test_the_events_of_a_module_file_are_read_and_a_clash_with_a_built_in_is_refused() -> None:
    def read(events: str) -> Any:
        text = HEAD + f"Module {{ Events {{ {events} }} FlexBox {{ Name: Root }} }}\n"
        doc = tess_dl.parse(text, path="X_Module.tdl").document
        assert doc is not None
        return read_module(doc, "X_Module.tdl")

    definition, findings = read('Finished { Description: "Done" } Other { }')
    assert definition is not None and dict(definition.events) == {"Finished": "Done", "Other": ""}
    bad, findings = read("Click { }")  # On_Click is the shell's own
    assert bad is None and any(f.rule == "event-clash" for f in findings)
    doc = tess_dl.parse(
        HEAD + 'Module { Events { Finished { Description: "Done" } } FlexBox { } }\n',
        path="X_Module.tdl",
    ).document
    assert doc is not None and _declared_events(doc) == {"Finished": "Done"}


def test_the_export_lists_the_declared_events_of_every_module() -> None:
    from tess_shell.schema.export import schema_dict

    modules = schema_dict()["modules"]
    assert modules and all(isinstance(m["declared_events"], list) for m in modules.values())


def test_every_block_says_where_its_inner_blocks_are_written() -> None:
    """``children_form``: ``direct`` inside the block, ``children`` inside its ``Children { }``
    (``Monitor { Bar { } }`` is an error, ``Monitor { Children { Bar { } } }`` is not)."""
    from tess_shell.schema.export import schema_dict

    data = schema_dict()
    entries = {**data["roots"], **data["blocks"]}
    assert all(e["children_form"] in ("direct", "children") for e in entries.values())
    direct = {n for n, e in entries.items() if e["children_form"] == "direct"}
    assert {"Shell", "Stylesheet", "Shadows", "Edges", "Module", "Style"} <= direct
    for name in ("Monitor", "Bar", "Panel", "Popup", "Tooltip", "FlexBox", "Box", "Edge"):
        assert entries[name]["children_form"] == "children", name
