"""The starter configuration (``src/tess_shell/starter``): a folder that is a complete shell. It is
what ``tesserae-shell init`` writes and what the guide shows, so the guide's copy must be the same
files; it passes ``check``; and every piece it promises is in it."""

from __future__ import annotations

import contextlib
import io
import json
import shutil
from pathlib import Path

import pytest

from tess_shell.cli import main
from tess_shell.preview import VirtualOutput, preview
from tests import guide_tables as g

STARTER = Path(__file__).resolve().parent.parent / "src" / "tess_shell" / "starter"
GUIDE = g.EXAMPLES / "00-start" / "starter"


def files(root: Path) -> dict[str, str]:
    return {
        p.relative_to(root).as_posix(): p.read_text()
        for p in sorted(root.rglob("*"))
        if p.is_file()
    }


def test_the_guide_shows_the_files_the_package_ships() -> None:
    assert files(GUIDE) == files(STARTER)
    assert sorted(files(STARTER)) == ["Shells/Main_Shell.tdl", "settings.tdl"]


def run_check(tmp_path: Path) -> dict[str, object]:
    config = tmp_path / "config"
    shutil.copytree(STARTER, config)
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = main(["check", "--json", "--config-dir", str(config)])
    report: dict[str, object] = json.loads(out.getvalue())
    assert code == 0 and report["ok"] is True, report
    return report


def test_the_starter_passes_check_and_only_says_where_it_reads_from(tmp_path: Path) -> None:
    report = run_check(tmp_path)
    findings = report["errors"]
    assert isinstance(findings, list)
    assert {f["rule"] for f in findings} == {"monitor-source"}, findings
    assert report["files"] == 1


def test_every_piece_the_starter_promises_is_in_it() -> None:
    shell = (STARTER / "Shells" / "Main_Shell.tdl").read_text()
    for piece in (
        "Workspaces {", "Tasks {", "CPU {", "Memory {", "Disk {", "Audio {", "Network {",
        "Battery {", "Notes {", "Clock { Calendar: true }", "Run_Button {", "Monitor {",
        "Volume_OSD {", "Brightness_OSD {", "Terminal {", "Name: Top_Bar", "Name: Bottom_Bar",
        "Name: Terminal_Drop", "Target: Launcher",
    ):  # fmt: skip
        assert piece in shell, piece
    settings = (STARTER / "settings.tdl").read_text()
    for piece in ("Toggle_Launcher", "Toggle_Terminal_Drop", "Audio.step", "Audio.toggle_mute"):
        assert piece in settings, piece


def test_the_preview_of_the_starter_has_no_findings() -> None:
    result = preview(STARTER, {}, [VirtualOutput("P", 1920, 1080)]).to_dict()
    assert result["findings"] == []


@pytest.mark.parametrize(
    "name", ["Top_Bar", "Bottom_Bar", "Volume_Panel", "Brightness_Panel", "Terminal_Drop"]
)
def test_the_starter_names_its_surfaces(name: str) -> None:
    result = preview(STARTER, {}, [VirtualOutput("P", 1920, 1080)]).to_dict()
    assert name in json.dumps(result["surfaces"]), name


def test_every_surface_of_the_starter_is_laid_out_in_a_measured_preview() -> None:
    """A module that is not running sends no icon: the measure gives its SVG a sample, as it gives
    its Text one, so a front end sees real sizes and no ``preview-measure-failed``."""
    result = preview(STARTER, {}, [VirtualOutput("P", 1920, 1080)], measure=True).to_dict()
    assert result["findings"] == []
    unmeasured = [s["name"] for s in result["surfaces"] if not s["measured"]]
    assert unmeasured == []


def test_every_module_use_of_the_starter_has_a_place_in_the_measured_preview() -> None:
    """A module whose layout is another module (CPU, Memory and Disk are a Meter_Face) owns its
    entries under the outer use, so the run of entries found for it was empty and the whole row
    of the Top_Bar lost its rectangles: the View drew no module and selected none."""
    result = preview(STARTER, {}, [VirtualOutput("P", 1920, 1080)], measure=True).to_dict()

    def uses(block: dict[str, object]) -> list[dict[str, object]]:
        found = [block] if block.get("type") == "module" else []
        for child in block.get("children", []):  # type: ignore[attr-defined]
            found += uses(child)
        return found

    placed: dict[str, dict[str, object]] = {}
    for surface in result["surfaces"]:
        for block in surface["blocks"]:
            for use in uses(block):
                assert use["layout"] is not None, (surface["name"], use["module"])
                placed.setdefault(f"{surface['name']}/{use['module']}", use)
    for name in ("CPU", "Memory", "Disk", "Audio", "Network", "Battery", "Notes", "Clock"):
        layout = placed[f"Top_Bar/{name}"]["layout"]
        assert layout["width"] > 0 and layout["height"] > 0, name  # type: ignore[index]
    assert placed["Top_Bar/CPU"]["resolved"]["texts"], "a sample of what the meter says"  # type: ignore[index]
    assert placed["Top_Bar/CPU"]["source"]["line"] > 0  # type: ignore[index]


def test_a_module_with_several_states_shows_one_of_them_in_the_measured_preview() -> None:
    """Battery has a normal, a low and a critical box and Run_Button an idle and an asking one;
    with no module running the View got all of them (``100% 100% 100%``, a confirmation next to
    the button). Their ``Visible`` slots are worked out with every value false: one state shows."""
    result = preview(STARTER, {}, [VirtualOutput("P", 1920, 1080)], measure=True).to_dict()
    texts: dict[str, list[str]] = {}

    def collect(block: dict[str, object]) -> None:
        if block.get("type") == "module" and block.get("resolved"):
            texts.setdefault(str(block["module"]), block["resolved"]["texts"])  # type: ignore[index]
        for child in block.get("children", []):  # type: ignore[attr-defined]
            collect(child)

    for surface in result["surfaces"]:
        for block in surface["blocks"]:
            collect(block)
    assert texts["Battery"] == ["100%"]
    assert texts["Run_Button"] == ["Hello"]


def test_a_module_that_is_not_running_gives_the_view_something_to_draw() -> None:
    """The View drew a dash for the meters, a tiny text for the icon modules and an empty box for
    Workspaces and Tasks: a meter's sample is its Label, an icon module has its icon's name and a
    module that draws nothing until it runs has its name."""
    result = preview(STARTER, {}, [VirtualOutput("P", 1920, 1080)], measure=True).to_dict()
    resolved: dict[str, dict[str, object]] = {}

    def collect(block: dict[str, object], surface: str) -> None:
        if block.get("type") == "module" and block.get("resolved"):
            resolved.setdefault(f"{surface}/{block['module']}", block["resolved"])  # type: ignore[arg-type]
        for child in block.get("children", []):  # type: ignore[attr-defined]
            collect(child, surface)

    for surface in result["surfaces"]:
        for block in surface["blocks"]:
            collect(block, surface["name"])
    top = {name.split("/")[1]: value for name, value in resolved.items() if name.startswith("Top_")}
    for meter in ("CPU", "Memory", "Disk"):
        assert top[meter]["texts"] == [meter] and top[meter]["placeholder"] is True
    for icon_module in ("Audio", "Network", "Notes", "Battery"):
        icons = top[icon_module]["icons"]
        assert icons and all(str(i).startswith("mdi:") for i in icons), icon_module  # type: ignore[attr-defined]
    for quiet in ("Workspaces", "Tasks"):
        assert top[quiet]["texts"] == [quiet] and top[quiet]["placeholder"] is True
    assert top["Clock"]["texts"] == ["12:34"]  # a sample that was there stays


def test_the_view_gets_the_button_text_and_the_label_of_a_field() -> None:
    """Run_Button lists only its visible text (its confirmation is a state that is hidden), and a
    Monitor with a Label is that Label, not the module's name."""
    result = preview(STARTER, {}, [VirtualOutput("P", 1920, 1080)], measure=True).to_dict()
    bottom = next(s for s in result["surfaces"] if s["name"] == "Bottom_Bar")
    found: list[tuple[str, list[str]]] = []

    def collect(block: dict[str, object]) -> None:
        if block.get("type") == "module" and block.get("resolved"):
            found.append((str(block["module"]), block["resolved"]["texts"]))  # type: ignore[index]
        for child in block.get("children", []):  # type: ignore[attr-defined]
            collect(child)

    for block in bottom["blocks"]:
        collect(block)
    assert ("Run_Button", ["Hello"]) in found
    assert [t for m, t in found if m == "Monitor"] == [["Server CPU"], ["Forgejo"]]
