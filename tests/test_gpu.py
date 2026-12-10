"""The GPU meter (System Monitor Modules): finding the card's file and reading it, against a fake
``/sys/class/drm`` tree (nothing reads the real hardware)."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from tess_shell.modules import sampling as S


def card(root: Path, name: str, busy: str | None) -> Path:
    device = root / name / "device"
    device.mkdir(parents=True)
    if busy is not None:
        (device / "gpu_busy_percent").write_text(busy + "\n")
    return root / name


def test_the_first_card_with_the_file_is_taken_or_the_one_named(tmp_path: Path) -> None:
    card(tmp_path, "card0", None)  # an Intel card: no file
    card(tmp_path, "card1", "40")
    card(tmp_path, "card2", "7")
    (tmp_path / "card1-DP-1").mkdir()  # a connector, not a card
    first = S.find_gpu_busy(tmp_path, "")
    assert first is not None and first.parent.parent.name == "card1"
    named = S.find_gpu_busy(tmp_path, "card2")
    assert named is not None and named.parent.parent.name == "card2"
    assert S.find_gpu_busy(tmp_path, "card0") is None  # named, but it has no file
    assert S.find_gpu_busy(tmp_path / "none", "") is None


class Ctx:
    def __init__(self) -> None:
        self.warned: list[str] = []
        self.log = SimpleNamespace(warning=self.warned.append, debug=lambda *a: None)


def make(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, **params: Any) -> tuple[Any, Any]:
    from tess_shell.shipped.GPU import GPU_Module as G

    monkeypatch.setattr(G, "DRM", tmp_path)
    module = G.GPU()
    module.ctx = Ctx()
    return module, SimpleNamespace(key="GPU@1", params=params)


def test_the_busy_share_is_read_and_held_to_0_to_100(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = card(tmp_path, "card1", "63")
    module, use = make(tmp_path, monkeypatch)
    assert module.read(use) == 63.0
    (path / "device" / "gpu_busy_percent").write_text("250\n")
    assert module.read(use) == 100.0


def test_a_machine_without_the_file_gives_no_value_one_warning_and_no_crash(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    card(tmp_path, "card0", None)
    module, use = make(tmp_path, monkeypatch)
    assert module.read(use) is None and module.read(use) is None
    assert len(module.ctx.warned) == 1  # said once, not at every reading
    card(tmp_path, "card1", "12")  # a card appears: the next reading finds it
    assert module.read(use) == 12.0


def test_a_card_that_went_away_or_answers_nonsense_is_no_value(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = card(tmp_path, "card1", "30")
    module, use = make(tmp_path, monkeypatch)
    assert module.read(use) == 30.0
    (path / "device" / "gpu_busy_percent").write_text("n/a\n")
    assert module.read(use) is None
    (path / "device" / "gpu_busy_percent").write_text("45\n")
    assert module.read(use) == 45.0


def test_the_metric_is_checked() -> None:
    from tess_shell.shipped.GPU import GPU_Module as G

    module = G.GPU()
    with pytest.raises(ValueError, match="BUSY"):
        module.validate_use(SimpleNamespace(key="G", params={"Metric": "TEMP"}))
    module.validate_use(SimpleNamespace(key="G", params={"Metric": "BUSY"}))
