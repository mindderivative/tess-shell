"""Module Manifest: the block parses (an unknown key is an error), ``check`` warns for a missing
need and a changed locked file, ``status`` names capabilities. Nothing is started or fetched."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from tess_shell import init_command, manifest
from tess_shell.commands import ShellCommands
from tess_shell.config.settings import load_settings
from tess_shell.options import Options
from tess_shell.scanner import scan
from tess_shell.schema.model import Manifest, Origin

HEAD = "---\nTDL: 0.2\nName: Gpu_Temp\n---\n"
LAYOUT = 'Label { Text: "x" }'


def config_with(tmp_path: Path, manifest_text: str) -> Path:
    folder = tmp_path / "cfg"
    assert init_command.run(Options(config_dir=folder), known=set()) == 0
    (folder / "Modules").mkdir(exist_ok=True)
    (folder / "Modules" / "Gpu_Temp_Module.tdl").write_text(
        f"{HEAD}Module {{\n{manifest_text}\n{LAYOUT}\n}}\n"
    )
    return folder


def scanned(folder: Path) -> Any:
    settings, _ = load_settings(folder)
    assert settings is not None
    return scan(settings, folder)


def test_a_manifest_is_read_into_the_module(tmp_path: Path) -> None:
    text = """Manifest {
        Needs { Commands: ["spectacle"], Services: ["system:org.bluez"], Compositor: KWIN }
        Capabilities { Network: true, Files: ["~/.cache/gpu"] }
    }"""
    result = scanned(config_with(tmp_path, text))
    assert not [f for f in result.findings if f.severity == "error"]
    found = result.modules["Gpu_Temp"].definition.manifest
    assert found == Manifest(
        ("spectacle",), ("system:org.bluez",), "KWIN", True, False, ("~/.cache/gpu",)
    )
    assert found.capabilities() == ["Network", "Files"]


@pytest.mark.parametrize(
    "text",
    [
        "Manifest { Needs { Programs: [x] } }",
        "Manifest { Capabilities { Network: maybe } }",
        "Manifest { Needs { Compositor: SWAY } }",
        'Manifest { Needs { Commands: "x" } }',
        "Manifest { Secrets { } }",
        "Manifest { } Manifest { }",
    ],
)
def test_a_bad_manifest_is_an_error_at_load(tmp_path: Path, text: str) -> None:
    result = scanned(config_with(tmp_path, text))
    assert [f for f in result.findings if f.severity == "error"], text


def test_no_manifest_means_nothing_declared(tmp_path: Path) -> None:
    result = scanned(config_with(tmp_path, ""))
    assert result.modules["Gpu_Temp"].definition.manifest is None


def module(**kw: Any) -> Any:
    origin = Origin("Modules/Gpu_Temp_Module.tdl", 3, 1)
    definition = SimpleNamespace(manifest=Manifest(**kw), origin=origin, children=())
    return SimpleNamespace(definition=definition, path=Path("/nonexistent/Gpu_Temp_Module.tdl"))


def shell_using(*names: str) -> dict[str, Any]:

    uses = tuple(SimpleNamespace(module=n) for n in names)
    return {Path("Main_Shell.tdl"): SimpleNamespace(uses=uses)}


def test_a_missing_command_is_one_warning_naming_module_and_program(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(manifest, "walk_uses", lambda node: iter(getattr(node, "uses", ()) or ()))
    modules = {"Gpu_Temp": module(commands=("nvidia-smi", "sh"))}
    found = manifest.manifest_findings(
        modules, shell_using("Gpu_Temp"), tmp_path, owns=lambda b, n: True,
        which=lambda c: "/bin/sh" if c == "sh" else None,
    )  # fmt: skip
    assert [f.message for f in found] == ["Gpu_Temp needs the command nvidia-smi: not found"]
    assert found[0].severity == "warning"
    # a module no shell uses is not warned about
    assert manifest.manifest_findings(modules, shell_using(), tmp_path, which=lambda c: None) == []


def test_a_service_is_only_asked_who_owns_it(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(manifest, "walk_uses", lambda node: iter(getattr(node, "uses", ()) or ()))
    asked: list[tuple[str, str]] = []

    def owns(bus: str, name: str) -> bool | None:
        asked.append((bus, name))
        return {"org.there": True, "org.gone": False}.get(name)  # org.nobody-knows: None

    modules = {
        "Gpu_Temp": module(
            services=("org.there", "system:org.gone", "session:org.gone", "org.unknown.x"),
            compositor="KWIN",
        )
    }
    found = manifest.manifest_findings(modules, shell_using("Gpu_Temp"), tmp_path, owns=owns)
    assert [f.message for f in found] == [
        "Gpu_Temp needs the service org.gone on the system bus: nobody owns it",
        "Gpu_Temp needs the service org.gone on the session bus: nobody owns it",
    ]
    assert ("session", "org.kde.KWin") in asked  # KWIN is asked the same way; unknown: no warning
    assert len(asked) == len(set(asked))  # each name once


# -- modules.lock -----------------------------------------------------------------------------


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def lock_for(folder: Path, files: dict[str, bytes], name: str = "Gpu_Temp") -> dict[str, Any]:
    return {
        "version": 1,
        "modules": [
            {"name": name, "url": "https://x/y", "commit": "0" * 40,
             "files": {k: sha(v) for k, v in files.items()}}
        ],
    }  # fmt: skip


def installed(tmp_path: Path) -> tuple[Path, Path, dict[str, Any]]:
    config = tmp_path / "cfg"
    folder = config / "Modules" / "Gpu_Temp"
    folder.mkdir(parents=True)
    files = {"Gpu_Temp_Module.py": b"x = 1\n", "Gpu_Temp_Module.tdl": b"y\n"}
    for k, v in files.items():
        (folder / k).write_bytes(v)
    modules = {"Gpu_Temp": SimpleNamespace(path=folder / "Gpu_Temp_Module.tdl")}
    return config, folder, {"modules": modules, "lock": lock_for(folder, files)}


def test_a_changed_locked_file_warns_and_the_restored_one_does_not(tmp_path: Path) -> None:
    config, folder, ctx = installed(tmp_path)
    (config / "modules.lock").write_text(json.dumps(ctx["lock"]))
    assert manifest.lock_findings(ctx["modules"], config) == []
    py = folder / "Gpu_Temp_Module.py"
    py.write_bytes(b"x = 2\n")
    found = manifest.lock_findings(ctx["modules"], config)
    assert [f.message for f in found] == ["Gpu_Temp_Module.py differs from modules.lock (Gpu_Temp)"]
    py.write_bytes(b"x = 1\n")
    assert manifest.lock_findings(ctx["modules"], config) == []
    py.unlink()
    assert "is missing" in manifest.lock_findings(ctx["modules"], config)[0].message


def test_an_unlisted_file_in_the_modules_own_folder_warns(tmp_path: Path) -> None:
    config, folder, ctx = installed(tmp_path)
    (config / "modules.lock").write_text(json.dumps(ctx["lock"]))
    (folder / "extra.py").write_text("import os")
    (folder / "__pycache__").mkdir()
    (folder / "__pycache__" / "a.pyc").write_bytes(b"")
    found = manifest.lock_findings(ctx["modules"], config)
    assert [f.message for f in found] == ["extra.py of Gpu_Temp is not in modules.lock"]


def test_no_lock_file_is_nothing_and_a_bad_one_is_one_warning(tmp_path: Path) -> None:
    config, _, ctx = installed(tmp_path)
    assert manifest.lock_findings(ctx["modules"], config) == []
    for bad in (
        "not json",
        "[]",
        '{"version": 2, "modules": []}',
        '{"version": 1, "modules": [1]}',
    ):
        (config / "modules.lock").write_text(bad)
        found = manifest.lock_findings(ctx["modules"], config)
        assert len(found) == 1 and found[0].rule == "lock-malformed"


def test_a_lock_cannot_make_check_read_outside_the_module_folder(tmp_path: Path) -> None:
    config, _, ctx = installed(tmp_path)
    secret = tmp_path / "secret"
    secret.write_text("s")
    lock = {"version": 1, "modules": [{"name": "Gpu_Temp", "files": {"../../../secret": "0"}}]}
    (config / "modules.lock").write_text(json.dumps(lock))
    found = manifest.lock_findings(ctx["modules"], config)
    assert any("not safe" in f.message for f in found)
    assert not any("differs" in f.message for f in found)


def test_status_names_the_declared_capabilities_and_nothing_else() -> None:
    def loaded(**kw: Any) -> Any:
        return SimpleNamespace(definition=SimpleNamespace(manifest=Manifest(**kw)))

    host = SimpleNamespace(
        loaded={
            "Weather": loaded(network=True, files=("/secret/path",)),
            "Clock": SimpleNamespace(definition=SimpleNamespace(manifest=None)),
            "Quiet": loaded(commands=("x",)),
        }
    )
    commands = ShellCommands.__new__(ShellCommands)
    commands.host = host  # type: ignore[assignment]
    assert commands._capabilities() == {"capabilities": {"Weather": ["Network", "Files"]}}
    host.loaded.pop("Weather")
    assert commands._capabilities() == {}
