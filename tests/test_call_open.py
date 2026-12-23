"""``tesserae-shell call <Module> open`` (no calling block: ``Event.use`` is empty) for every
popup module, and the width each shipped Popup leaves its content."""

from __future__ import annotations

import re
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock

import pytest

from tess_shell.module import Event
from tess_shell.modules.audio_mixer import AudioMixerMixin
from tess_shell.modules.bluetooth import BluetoothMixin
from tess_shell.modules.brightness import BrightnessMixin
from tess_shell.modules.clipboard_history import ClipMixin
from tess_shell.modules.keyboard_layout import KeyboardLayoutMixin
from tess_shell.modules.notification_mirror import MirrorMixin
from tess_shell.modules.peripherals import PeripheralsMixin
from tess_shell.modules.power import PowerMixin
from tess_shell.modules.quick_settings import QuickMixin
from tess_shell.modules.weather import WeatherMixin
from tess_shell.modules.wifi import WifiMixin
from tess_shell.schema.default_popups import POPUPS

SHIPPED = Path(__file__).parent.parent / "src" / "tess_shell" / "shipped"
MIXINS: tuple[Any, ...] = (
    AudioMixerMixin,
    BluetoothMixin,
    BrightnessMixin,
    ClipMixin,
    KeyboardLayoutMixin,
    MirrorMixin,
    PeripheralsMixin,
    PowerMixin,
    QuickMixin,
    WeatherMixin,
    WifiMixin,
)


def module(open_now: bool) -> tuple[Any, Any]:
    """A module that is ready, with one use and its popup open or closed."""
    use = SimpleNamespace(key="use1", params={})
    m = MagicMock()
    m.ctx.uses = {"use1": use}
    m.ctx.is_popup_open.return_value = open_now
    m.popup_open.return_value = open_now
    m.layouts = ["us", "de"]
    return m, use


@pytest.mark.parametrize("mixin", MIXINS)
def test_a_call_with_no_caller_opens_beside_the_first_use(mixin: Any) -> None:
    m, use = module(open_now=False)
    mixin.do_open(m, Event("call", ""))
    if mixin is PowerMixin:  # it asks logind first, then shows
        m.client.return_value.availability.assert_called_once()
    else:
        assert m.ctx.popup.call_args.kwargs["use"] is use


@pytest.mark.parametrize("mixin", MIXINS)
def test_a_call_with_no_caller_closes_an_open_popup(mixin: Any) -> None:
    m, _ = module(open_now=True)
    mixin.do_open(m, Event("call", ""))
    m.ctx.close_popup.assert_called_once()
    m.ctx.popup.assert_not_called()


@pytest.mark.parametrize("mixin", [WeatherMixin, QuickMixin])
def test_a_close_call_with_no_caller_closes(mixin: Any) -> None:
    m, _ = module(open_now=True)
    mixin.do_close(m, Event("call", ""))
    m.ctx.close_popup.assert_called_once()


def test_every_shipped_popup_is_as_wide_as_its_list() -> None:
    checked = 0
    for popups in POPUPS.values():
        for name, text in popups:
            content = re.search(r"Children \{ (\w+) \{", text)
            assert content is not None, name
            tdl = SHIPPED / content[1] / f"{content[1]}_Module.tdl"
            # the width of the module's root block (8 spaces in)
            root = (
                re.search(r"^        Width: (\d+)$", tdl.read_text(), re.M)
                if tdl.exists()
                else None
            )
            if root is None or " Width: " in text.replace("Max_Width", ""):
                continue
            cap = re.search(r"Max_Width: (\d+)", text)
            assert int(root[1]) <= (int(cap[1]) if cap else 300), name
            checked += 1
    assert checked >= 7
