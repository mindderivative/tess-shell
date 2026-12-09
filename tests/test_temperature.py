"""The Temperature meter (System Monitor Modules): finding a hwmon chip by its name, the units and
the texts, against a fake ``/sys/class/hwmon`` tree (nothing reads the real hardware)."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from tess_shell.modules import meter as M
from tess_shell.modules import sampling as S


def chip(root: Path, index: int, name: str, **temps: str) -> Path:
    path = root / f"hwmon{index}"
    path.mkdir(parents=True)
    (path / "name").write_text(name + "\n")
    for channel, milli in temps.items():  # temp1=45000 or temp2_label="Tctl"
        if channel.endswith("_label"):
            (path / channel).write_text(milli + "\n")
        else:
            (path / f"{channel}_input").write_text(milli + "\n")
    return path


def test_a_chip_is_found_by_its_name_whatever_its_number(tmp_path: Path) -> None:
    chip(tmp_path, 0, "acpitz", temp1="30000")
    chip(tmp_path, 3, "k10temp", temp1="55250", temp1_label="Tctl")
    found = S.find_temperature(tmp_path, "k10temp", 1)
    assert (
        found is not None and found[0].parent.name == "hwmon3" and found[1:] == ("k10temp", "Tctl")
    )
    # the numbers change between boots: the same name is found at another index
    other = tmp_path.parent / (tmp_path.name + "_b")
    chip(other, 1, "k10temp", temp1="40000")
    again = S.find_temperature(other, "k10temp", 1)
    assert again is not None and again[0].parent.name == "hwmon1" and again[2] == ""


def test_with_no_name_it_looks_for_k10temp_then_coretemp_then_the_first_with_the_channel(
    tmp_path: Path,
) -> None:
    chip(tmp_path, 0, "nvme", temp1="30000")
    chip(tmp_path, 1, "coretemp", temp1="40000")
    first = S.find_temperature(tmp_path, "", 1)
    assert first is not None and first[1] == "coretemp"
    chip(tmp_path, 2, "k10temp", temp1="50000")
    second = S.find_temperature(tmp_path, "", 1)
    assert second is not None and second[1] == "k10temp"
    only = tmp_path.parent / (tmp_path.name + "_c")
    chip(only, 0, "nvme", temp2="33000")
    third = S.find_temperature(only, "", 2)
    assert third is not None and third[1] == "nvme"
    assert S.find_temperature(tmp_path, "nope", 1) is None
    assert S.find_temperature(tmp_path, "k10temp", 9) is None  # no such channel
    assert S.find_temperature(tmp_path / "missing", "", 1) is None


def test_millidegrees_become_degrees_and_fahrenheit() -> None:
    assert S.celsius("45500\n") == 45.5 and S.to_fahrenheit(100) == 212 and S.to_fahrenheit(0) == 32


class Ctx:
    def __init__(self) -> None:
        self.warned: list[str] = []
        self.log = SimpleNamespace(warning=self.warned.append, debug=lambda *a: None)


def make(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, **params: Any) -> tuple[Any, Any]:
    from tess_shell.shipped.Temperature import Temperature_Module as T

    monkeypatch.setattr(T, "HWMON", tmp_path)
    module = T.Temperature()
    module.ctx = Ctx()
    return module, SimpleNamespace(key="Temperature@1", params=params)


def test_a_reading_in_celsius_with_its_texts_and_the_sensor_in_the_tooltip(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    chip(tmp_path, 4, "k10temp", temp1="64500", temp1_label="Tctl")
    module, use = make(tmp_path, monkeypatch, Sensor="k10temp")
    value = module.read(use)
    assert value == 64.5
    shown, said, exact = module.value_texts(use, value)
    assert (shown, said) == ("65 °C", "65 degrees Celsius") and exact == "64.5 °C (k10temp, Tctl)"
    rng = module.range_of(use)
    assert (rng.warn, rng.critical, rng.maximum) == (75.0, 90.0, 110.0)


def test_fahrenheit_converts_the_reading_and_the_defaults_but_not_what_was_written(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    chip(tmp_path, 0, "coretemp", temp1="100000")
    module, use = make(tmp_path, monkeypatch, Unit="F", Warn_At=150)
    assert module.read(use) == 212.0
    assert module.value_texts(use, 212.0)[:2] == ("212 °F", "212 degrees Fahrenheit")
    rng = module.range_of(use)
    assert (rng.warn, rng.critical, rng.minimum, rng.maximum) == (150.0, 194.0, 32.0, 230.0)
    assert M.level_of(212.0, rng.warn, rng.critical) == M.CRITICAL


def test_a_missing_sensor_is_no_value_with_one_warning_and_it_is_found_when_it_appears(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    module, use = make(tmp_path, monkeypatch, Sensor="k10temp")
    assert module.read(use) is None and module.read(use) is None
    assert len(module.ctx.warned) == 1  # said once, not at every reading
    chip(tmp_path, 7, "k10temp", temp1="50000")
    assert module.read(use) == 50.0


def test_a_chip_that_moved_is_found_again_by_its_name(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    old = chip(tmp_path, 1, "k10temp", temp1="50000")
    module, use = make(tmp_path, monkeypatch, Sensor="k10temp")
    assert module.read(use) == 50.0
    (old / "temp1_input").unlink()
    (old / "name").unlink()
    old.rmdir()
    assert module.read(use) is None  # the file is gone
    chip(tmp_path, 5, "k10temp", temp1="61000")
    assert module.read(use) == 61.0


def test_the_unit_and_the_channel_are_checked() -> None:
    from tess_shell.shipped.Temperature import Temperature_Module as T

    module = T.Temperature()
    for bad in ({"Unit": "K"}, {"Channel": 0}, {"Channel": True}):
        with pytest.raises(ValueError):
            module.validate_use(SimpleNamespace(key="T", params=bad))
    module.validate_use(SimpleNamespace(key="T", params={"Unit": "F", "Channel": 2}))
