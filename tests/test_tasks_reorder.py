"""Tasks and ``Reorderable`` end to end (Reorderable Adoption > Use 1): the shipped module on the
headless Bar with a fake KWin; a move of a pinned launcher by the engine's Alt and arrow (which
raises ``On_Reorder``), what is saved in ``tasks.json`` and that the row follows. Needs the engine's
feature (tesserae-engine 0.6.18, development channel): skipped on the stable engine. The keys, the
menu and the stale cases of the module's own paths are in ``tests/test_tasks_pins.py``."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from tess_shell.binder import reorder
from tess_shell.services.apps import AppService
from tests.fake_dbus import HAVE_DAEMON
from tests.launcher_rig import FakeRunner
from tests.tasks_rig import TasksDesk, tasks_desk, tasks_shell
from tests.test_tasks import buttons, labels, root, start
from tests.widgets_live import Widgets

pytestmark = [
    pytest.mark.skipif(not HAVE_DAEMON, reason="dbus-daemon is not installed"),
    pytest.mark.skipif(
        not reorder.supported(),
        reason="needs tesserae-engine 0.6.18 (development channel): Reorderable",
    ),
]


def shell(t: TasksDesk, tmp_path: Path, children: str) -> Any:
    """The Bar with a Tasks use and the application service the pinned launchers read."""
    apps = AppService(
        t.icons.apps,
        runner=FakeRunner(),
        counts=tmp_path / "counts.json",
        call_soon=t.d.pump.call_soon,
        env={},
        home=str(tmp_path),
    )
    return tasks_shell(t, children, apps=apps)


def pinned(t: TasksDesk, w: Widgets, *names: str) -> None:
    """The row shows the launchers, in this order."""
    assert t.settle(w, lambda: labels(w)[: len(names)] == [f"Start {n}" for n in names])


def test_alt_arrow_on_a_pinned_launcher_moves_it_saves_the_order_and_the_row_follows(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    with tasks_desk(tmp_path) as t:
        for app in ("alpha", "beta", "gamma"):
            t.entry(app, "fake-icon", name=app.title())
        with shell(t, tmp_path, 'Tasks { Pinned: "alpha, beta, gamma", show_empty: true }') as w:
            start(t, w)
            pinned(t, w, "Alpha", "Beta", "Gamma")
            assert root(w).get("reorderable") is True
            assert [b.get("reorder_row") for b in buttons(w)] == [True, True, True]
            buttons(w)[1].focus()
            w.view.window.simulate("key_down", key="arrow_left", alt=True)
            pinned(t, w, "Beta", "Alpha", "Gamma")
            state = tmp_path / "data" / "tesserae-shell" / "tasks.json"
            assert json.loads(state.read_text())["pins"] == ["beta", "alpha", "gamma"]
            buttons(w)[2].focus()
            w.view.window.simulate("key_down", key="arrow_right", alt=True)  # the last: nothing
            assert json.loads(state.read_text())["pins"] == ["beta", "alpha", "gamma"]


def test_allow_reorder_false_makes_the_row_a_plain_row(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    with tasks_desk(tmp_path) as t:
        for app in ("alpha", "beta"):
            t.entry(app, "fake-icon", name=app.title())
        with shell(t, tmp_path, 'Tasks { Pinned: "alpha, beta", allow_reorder: false }') as w:
            start(t, w)
            pinned(t, w, "Alpha", "Beta")
            assert root(w).get("reorderable") is False
            assert [b.get("reorder_row") for b in buttons(w)] == [False, False]
            buttons(w)[1].focus()
            w.view.window.simulate("key_down", key="arrow_left", alt=True)
            t.settle(w, lambda: False, 0.3)
            assert labels(w) == ["Start Alpha", "Start Beta"]
            assert not (tmp_path / "data" / "tesserae-shell" / "tasks.json").exists()
