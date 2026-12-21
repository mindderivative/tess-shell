"""``tesserae-shell doctor`` (IPC and CLI > Doctor): the checks with fake probes, the exit code, the
JSON form, and that no service method is ever called."""

from __future__ import annotations

import json
from typing import Any

import pytest

from tess_shell import doctor
from tess_shell.cli import main

PINS = [("tesserae-engine", ">=0.6.14,<0.7"), ("tesserae-el", ">=0.2.0,<0.3")]


def collect(monkeypatch: pytest.MonkeyPatch, **over: Any) -> dict[str, doctor.Check]:
    monkeypatch.setattr(doctor, "pins", lambda: PINS)
    args: dict[str, Any] = {
        "env": {
            "XDG_SESSION_TYPE": "wayland",
            "XDG_CURRENT_DESKTOP": "KDE",
            "XDG_RUNTIME_DIR": "/nowhere",
        },
        "owns": lambda bus, name: True,
        "which": lambda p: f"/usr/bin/{p}",
        "installed_version": lambda d: {"tesserae-engine": "0.6.14", "tesserae-el": "0.2.1"}.get(d),
        "kwin_script": lambda: (True, True),
        "session_files": lambda: (True, True),
    } | over
    return {c.id: c for c in doctor.collect(**args)}


def test_everything_present_is_ok_but_the_layer_shell_which_cannot_be_asked(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    got = collect(monkeypatch, env={"WAYLAND_DISPLAY": "w", "XDG_CURRENT_DESKTOP": "KDE:Plasma"})
    assert got["wayland"].status == "ok" and got["kwin"].status == "ok"
    assert got["layer-shell"].status == "unknown"
    assert got["bluez"].status == "ok" and got["pin:tesserae-engine"].status == "ok"
    assert got["sound-server"].status == "missing"  # no runtime folder in this fake env


def test_a_missing_service_or_tool_says_what_it_switches_off_and_is_not_required(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    got = collect(
        monkeypatch,
        owns=lambda bus, name: name != "org.bluez",
        which=lambda p: None if p == "xdg-open" else "/x",
    )
    assert got["bluez"].status == "missing" and "Bluetooth" in got["bluez"].disables
    assert got["xdg-open"].status == "missing" and "Web" in got["xdg-open"].disables
    assert not any(c.required and c.status == "missing" for c in got.values())


def test_no_wayland_or_an_old_engine_is_a_required_miss(monkeypatch: pytest.MonkeyPatch) -> None:
    got = collect(monkeypatch, env={}, installed_version=lambda d: "0.6.9")
    assert got["wayland"].status == "missing" and got["wayland"].required
    assert got["pin:tesserae-engine"].status == "missing" and got["pin:tesserae-engine"].required
    assert got["pin:tesserae-el"].status == "missing" and not got["pin:tesserae-el"].required


def test_no_bus_is_not_applicable_and_not_kwin_turns_the_script_check_off(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    got = collect(monkeypatch, owns=lambda bus, name: None, env={"XDG_SESSION_TYPE": "wayland"})
    assert got["upower"].status == "not applicable"
    assert got["kwin"].status == "not applicable" and got["kwin-script"].status == "not applicable"


def test_version_specifiers() -> None:
    assert doctor.version_tuple("0.6.18.dev6") == (0, 6, 18)
    assert doctor.satisfies("0.6.14", ">=0.6.14,<0.7") and doctor.satisfies(
        "0.6.18.dev3", ">=0.6.14,<0.7"
    )
    assert not doctor.satisfies("0.6.13", ">=0.6.14,<0.7") and not doctor.satisfies(
        "0.7.0", ">=0.6.14,<0.7"
    )
    assert doctor.satisfies("1.0", "") and doctor.satisfies("0.2", ">=0.2.0")


def test_the_command_prints_text_or_json_and_exits_1_only_for_a_required_miss(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    ok = [doctor.Check("a", "ok", "fine", ""), doctor.Check("b", "missing", "no", "Bluetooth")]
    monkeypatch.setattr(doctor, "collect", lambda: ok)
    assert main(["doctor"]) == 0
    assert "missing        b: no -> off: Bluetooth" in capsys.readouterr().out
    assert main(["--json", "doctor"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data[1] == {
        "id": "b",
        "status": "missing",
        "detail": "no",
        "disables": "Bluetooth",
        "required": False,
    }
    bad = [*ok, doctor.Check("wayland", "missing", "none", "everything", required=True)]
    monkeypatch.setattr(doctor, "collect", lambda: bad)
    assert main(["doctor"]) == 1
    assert "a required item is missing" in capsys.readouterr().out


def test_the_only_bus_call_is_name_has_owner(monkeypatch: pytest.MonkeyPatch) -> None:
    import inspect

    source = inspect.getsource(doctor)
    calls = {m for m in __import__("re").findall(r'new_method_call\([^,]+,\s*"(\w+)"', source)}
    assert calls == {"NameHasOwner"}
