"""The Default Desktop (Default Desktop spec): what ``tesserae-shell init`` writes. It loads with no
finding, is one bottom Bar and two OSD Panels, uses only shipped modules, holds no private address
or user path and no literal color, takes its pinned launchers only from entries the machine has,
and a second ``init`` changes nothing."""

from __future__ import annotations

import contextlib
import io
import json
import re
from pathlib import Path

import pytest

from tess_shell import init_command
from tess_shell.cli import main
from tess_shell.init_command import DESKTOP, PINNED_MARK, pinned_found, starter_files
from tess_shell.preview import VirtualOutput, preview

SHIPPED = Path(init_command.__file__).parent / "shipped"
LISTED = {
    "Button", "Tasks", "Spacer", "CPU", "Memory", "Wifi_List", "Audio", "Battery",
    "Clipboard_History", "Keep_Awake", "Clock", "Volume_OSD", "Brightness_OSD", "FlexBox",
}  # fmt: skip


def write_desktop(tmp_path: Path, known: set[str], monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(init_command, "installed_entries", lambda: known)
    folder = tmp_path / "config"
    assert main(["init", "--quiet", "--config-dir", str(folder)]) == 0
    return folder


def test_the_guide_shows_the_files_the_package_ships() -> None:
    guide = Path(__file__).parent.parent / "docs/guide/examples/00-start/desktop"
    names = [p.as_posix() for p in starter_files(DESKTOP)]
    assert [p.as_posix() for p in starter_files(guide)] == names
    for name in names:
        assert (guide / name).read_text() == (DESKTOP / name).read_text(), name


def test_the_files_are_the_three_the_spec_names() -> None:
    assert [p.as_posix() for p in starter_files(DESKTOP)] == [
        "Shells/Main_Shell.tdl",
        "Stylesheets/Desktop_Stylesheet.tdl",
        "settings.tdl",
    ]


def test_it_passes_check_with_no_finding_and_its_preview_has_none(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder = write_desktop(tmp_path, {"firefox", "org.kde.dolphin"}, monkeypatch)
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = main(["check", "--json", "--strict", "--config-dir", str(folder)])
    report = json.loads(out.getvalue())
    assert code == 0 and report["ok"] is True and report["errors"] == [], report
    result = preview(folder, {}, [VirtualOutput("P", 1920, 1080)]).to_dict()
    assert result["findings"] == [], result["findings"]


def test_one_bottom_bar_two_osd_panels_and_only_the_listed_shipped_modules() -> None:
    shell = (DESKTOP / "Shells" / "Main_Shell.tdl").read_text()
    assert shell.count("Bar {") == 1 and "Edge: BOTTOM" in shell and "Height: 40" in shell
    assert shell.count("Panel {") == 2 and "Terminal_Drop" not in shell
    used = set(re.findall(r"^\s*(?:For |\w+ \{ )?([A-Z][A-Za-z_]*) \{", shell, re.M))
    used -= {"Shell", "Monitor", "Bar", "Panel", "Style", "Children"}
    assert used <= LISTED, used - LISTED
    shipped = {p.parent.name for p in SHIPPED.glob("*/*_Module.py")} | {
        p.parent.name for p in SHIPPED.glob("*/*_Module.tdl")
    }
    assert {m for m in LISTED if m not in ("FlexBox", "Spacer")} <= shipped
    assert "Notification_Mirror" not in shell and "Notes" not in shell and "Source:" not in shell


def test_no_private_address_no_user_path_and_no_literal_color() -> None:
    for relative in starter_files(DESKTOP):
        text = (DESKTOP / relative).read_text()
        assert "192.168." not in text and "/home/" not in text and "~/" not in text, relative
        assert not re.search(r'#[0-9a-fA-F]{6}\b|"rgb', text), relative
    stylesheet = (DESKTOP / "Stylesheets" / "Desktop_Stylesheet.tdl").read_text()
    assert "$color." in stylesheet and "$shape." in stylesheet


def test_the_pinned_launchers_are_only_entries_the_machine_has() -> None:
    assert pinned_found(set()) == []
    assert pinned_found({"firefox", "chromium", "org.kde.dolphin", "xterm", "kitty"}) == [
        "firefox",
        "org.kde.dolphin",
        "kitty",
    ]  # the first of each group
    assert pinned_found({"org.gnome.Nautilus.desktop"}) == ["org.gnome.Nautilus"]
    assert pinned_found({"secret-tool", "my-private-app"}) == []


def test_init_writes_the_pinned_list_it_found_or_an_empty_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder = write_desktop(tmp_path / "a", {"firefox", "org.kde.konsole"}, monkeypatch)
    text = (folder / "Shells" / "Main_Shell.tdl").read_text()
    assert 'Pinned: "firefox, org.kde.konsole"' in text and PINNED_MARK not in text
    empty = write_desktop(tmp_path / "b", set(), monkeypatch)
    assert 'Pinned: ""' in (empty / "Shells" / "Main_Shell.tdl").read_text()


def test_a_second_init_changes_nothing_and_the_starter_is_still_there(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    folder = write_desktop(tmp_path, set(), monkeypatch)
    before = {p: p.read_text() for p in folder.rglob("*") if p.is_file()}
    assert main(["init", "--config-dir", str(folder)]) == 1
    assert {p: p.read_text() for p in folder.rglob("*") if p.is_file()} == before
    capsys.readouterr()
    other = tmp_path / "starter"
    assert main(["init", "--starter", "--quiet", "--config-dir", str(other)]) == 0
    assert (other / "settings.tdl").read_text().count("Toggle_Terminal_Drop") == 1
