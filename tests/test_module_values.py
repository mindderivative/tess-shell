"""``Values { }`` in a module file: what the module sends and its slots read, for the language
server's completion (schema export ``modules[Name].values`` and ``scopes``). A module file declares
them; every name a shipped layout reads from its Python must be declared."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import tess_dl

from tess_shell.schema.export import schema_dict
from tess_shell.schema.shell import read_module
from tests.widgets_live import SHIPPED

HEAD = "---\nTDL: 0.2\nShell: 0.1\nName: X\n---\n"
D = schema_dict()


def read(text: str) -> tuple[Any, list[Any]]:
    doc = tess_dl.parse(HEAD + text, path="X_Module.tdl").document
    assert doc is not None
    return read_module(doc, "X_Module.tdl")


def test_values_are_read_with_their_types_docs_and_fields() -> None:
    definition, findings = read(
        'Module { Values { percent { Type: number, Description: "The charge." } '
        "rows { Type: list, Fields { id { Type: string } "
        'n { Type: number, Description: "N" } } } } '
        "FlexBox { Name: Root } }\n"
    )
    assert definition is not None, findings
    assert (
        definition.values["percent"].type == "number"
        and definition.values["percent"].doc == "The charge."
    )
    assert dict(definition.values["rows"].fields) == {"id": ("string", ""), "n": ("number", "N")}


def test_a_value_with_no_known_type_or_a_repeated_name_is_refused() -> None:
    bad, findings = read("Module { Values { x { Type: float } } FlexBox { Name: Root } }\n")
    assert bad is None and any("Type is one of" in f.message for f in findings)
    bad, findings = read(
        "Module { Values { x { Type: string } x { Type: string } } FlexBox { } }\n"
    )
    assert bad is None


def test_the_export_lists_what_each_shipped_module_sends() -> None:
    battery = D["modules"]["Battery"]["values"]
    assert battery["percent"] == {"type": "number", "doc": "The charge, 0 to 100."}
    entries = D["modules"]["Notification_Mirror"]["values"]["entries"]
    assert entries["type"] == "list" and entries["fields"]["summary"]["type"] == "string"
    assert all(isinstance(m["values"], dict) for m in D["modules"].values())


def test_the_scopes_every_slot_may_read_are_exported() -> None:
    scopes = D["scopes"]
    assert scopes["params"]["type"] == "map" and scopes["caller.data"]["type"] == "map"
    assert scopes["density.row_height"]["type"] == "number"
    assert scopes["space.step_3"]["type"] == "number"
    assert scopes["event.data"]["type"] == "map" and scopes["event.shift"]["type"] == "boolean"


KNOWN = {
    "params", "density", "space", "caller", "event", "color", "type", "shape", "motion", "state",
    "elevation", "scrollbar", "str", "not", "and", "or", "if", "else", "None", "True", "False",
    "len", "min", "max", "round", "int", "float", "abs", "in", "is", "for",
}  # fmt: skip
# the layouts of the controls read state of their own block (open, picked...), not a value the
# module sends: they are not declared
OWN_STATE = {"Button": {"open"}, "Expander": {"open"}, "List": {"picked", "w", "results_count"}}
OWN_STATE["ProgressBar"] = {"clamp"}


def slot_names(text: str) -> list[str]:
    fors = set(re.findall(r"For\s+(\w+)\s+In", text))
    names: list[str] = []
    for m in re.finditer(r"<\|(.*?)\|>", text, re.S):
        expr = re.sub(r'"[^"]*"', "", m.group(1))
        for w in re.finditer(r"(?<![\w.$])([A-Za-z_]\w*)", expr):
            n = w.group(1)
            if n not in KNOWN and n not in fors and n not in names:
                names.append(n)
    return names


def test_every_name_a_shipped_layout_reads_from_its_python_is_declared() -> None:
    missing: list[str] = []
    for tdl in sorted(Path(SHIPPED).glob("*/*_Module.tdl")):
        name = tdl.parent.name
        text = tdl.read_text()
        params = set(re.findall(r"^\s{8}(\w+)\s*\{\s*Type:", text, re.M))
        declared = set(D["modules"][name]["values"])
        for n in slot_names(text):
            if n not in params and n not in declared and n not in OWN_STATE.get(name, set()):
                missing.append(f"{name}.{n}")
    assert not missing, f"slots that read a value no Values block declares: {missing}"
