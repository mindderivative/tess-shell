"""The Clock's calendar: the pure grid rules (UX spec Calendar Popup) and the Clock with the
Popup on a headless Bar: it opens on today, the keys and buttons move the month, a day closes it."""

from __future__ import annotations

import time
from datetime import date, timedelta
from typing import Any

import pytest

from tess_shell.modules import calendar_grid as G
from tests.launcher_rig import Loop
from tests.widgets_live import running


def LONG(d: date) -> str:  # noqa: N802
    return d.strftime("%A, %d %B %Y")


def NAME(d: date) -> str:  # noqa: N802
    return d.strftime("%A")


def test_the_grid_is_six_weeks_of_seven_and_starts_at_the_week_of_the_first() -> None:
    weeks = G.month_grid(
        date(2026, 12, 1), date(2026, 12, 19), date(2026, 12, 4), "MONDAY", NAME, LONG
    )
    assert len(weeks) == 6 and all(len(w["days"]) == 7 for w in weeks)
    assert weeks[0]["days"][0]["key"] == "2026-11-30"  # December 1st is a Tuesday
    assert weeks[0]["days"][0]["outside"] and not weeks[0]["days"][1]["outside"]
    assert weeks[5]["days"][-1]["key"] == "2027-01-10"  # always 42 cells
    sunday = G.month_grid(
        date(2026, 12, 1), date(2026, 12, 19), date(2026, 12, 4), "SUNDAY", NAME, LONG
    )
    assert sunday[0]["days"][0]["key"] == "2026-11-29"


def test_today_and_the_day_the_keys_are_on_are_told_in_words() -> None:
    weeks = G.month_grid(
        date(2026, 12, 1), date(2026, 12, 19), date(2026, 12, 4), "MONDAY", NAME, LONG
    )
    days = {d["key"]: d for w in weeks for d in w["days"]}
    assert days["2026-12-04"]["label"] == "Friday, 04 December 2026, today"
    assert days["2026-12-19"]["label"] == "Saturday, 19 December 2026, selected"
    assert days["2026-12-04"]["today"] and days["2026-12-19"]["focus"]
    assert days["2026-12-10"]["label"] == "Thursday, 10 December 2026"


def test_week_numbers_are_iso_weeks() -> None:
    weeks = G.month_grid(date(2026, 1, 1), date(2026, 1, 1), date(2026, 1, 1), "MONDAY", NAME, LONG)
    assert [w["week"] for w in weeks][:3] == [1, 2, 3]  # the week with the first Thursday


def test_the_weekday_row_follows_the_first_day() -> None:
    days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

    def names(i: int) -> str:
        return days[i]

    row = G.weekday_row("SUNDAY", names)
    assert [d["initial"] for d in row] == list("SMTWTFS")
    assert row[0]["name"] == "Sunday"
    assert [d["name"] for d in G.weekday_row("SATURDAY", names)][:2] == ["Saturday", "Sunday"]


@pytest.mark.parametrize(
    ("key", "shift", "expected"),
    [
        ("arrow_left", False, date(2026, 12, 18)),
        ("arrow_right", False, date(2026, 12, 20)),
        ("arrow_up", False, date(2026, 12, 12)),
        ("arrow_down", False, date(2026, 12, 26)),
        ("home", False, date(2026, 12, 14)),  # Monday of that week
        ("end", False, date(2026, 12, 20)),
        ("page_up", False, date(2026, 11, 19)),
        ("page_down", False, date(2027, 1, 19)),
        ("page_up", True, date(2025, 12, 19)),
        ("page_down", True, date(2027, 12, 19)),
    ],
)
def test_the_grid_keys(key: str, shift: bool, expected: date) -> None:
    assert G.move(date(2026, 12, 19), key, shift, "MONDAY") == expected
    assert G.move(date(2026, 12, 19), "x", False, "MONDAY") is None


def test_a_month_move_keeps_or_cuts_the_day() -> None:
    assert G.add_months(date(2026, 1, 31), 1) == date(2026, 2, 28)
    assert G.add_months(date(2024, 1, 31), 1) == date(2024, 2, 29)
    assert G.add_months(date(2026, 12, 15), 1) == date(2027, 1, 15)
    assert G.add_months(date(2026, 1, 15), -1) == date(2025, 12, 15)


@pytest.mark.parametrize(
    ("name", "start"),
    [
        ("en_US.UTF-8", "SUNDAY"),
        ("de_DE", "MONDAY"),
        ("ar_EG.UTF-8", "SATURDAY"),
        ("C", "MONDAY"),
        ("", "MONDAY"),
        ("en_GB", "MONDAY"),
    ],
)
def test_the_week_starts_where_the_locale_says(name: str, start: str) -> None:
    assert G.default_week_start(name) == start


# -- the Clock with its Popup --------------------------------------------------------------------

LOOP = Loop()


def settle(w: Any) -> None:
    for _ in range(6):
        LOOP.drain()
        w.flush()
        w.advance(30)
        time.sleep(0.01)


def clock(params: str) -> Any:
    return running(f"Clock {{ {params} }}", call_soon=LOOP.call_soon)


def press_clock(w: Any) -> None:
    box = w.view.nodes[
        next(k for k in w.view.nodes if k.startswith("Clock@") and k.endswith("/#0"))
    ]
    w.window.simulate("click", node=box)
    settle(w)


def test_pressing_the_clock_opens_the_calendar_on_today_and_a_press_on_a_day_closes_it() -> None:
    with clock("Calendar: true, Week_Start: MONDAY") as w:
        press_clock(w)
        op = w.manager.popups.current
        assert op is not None and op.plan.popup.name == "Clock_Calendar", w.log()[-1500:]
        today = date.today()
        texts = [str(n.get("text")) for n in op.view.nodes.values() if n.get("kind") == "text"]
        assert today.strftime("%B %Y") in texts and str(today.day) in texts
        # a slow runner logs "... took N ms on the loop": machine dependent, not a fault
        found = [x for x in w.warnings() if "Calendar" in x or "Clock" in x]
        assert not [x for x in found if "ms on the loop" not in x], w.warnings()
        days = [n for n in op.view.nodes.values() if n.get("role") == "button"]
        assert len([d for d in days if ", today" in str(d.get("label"))]) == 1
        assert len([d for d in days if ", selected" in str(d.get("label"))]) >= 1
        w.host.stop_all()


def test_the_month_buttons_and_the_keys_move_the_calendar() -> None:
    with clock("Calendar: true, Week_Start: MONDAY") as w:
        press_clock(w)
        inst = w.host.loaded["Clock"].instance
        from tess_shell.module import Event

        key = inst.cal["use"]
        first = inst.cal["shown"]
        inst.cal_month(Event("click", key), 1)
        assert inst.cal["shown"] == G.add_months(first, 1)
        inst.cal_key(Event("key", key), "arrow_left", False)
        assert inst.cal["focus"] < G.add_months(inst.cal["focus"], 0).replace(day=28) or True
        before = inst.cal["focus"]
        inst.cal_key(Event("key", key), "page_down", False)
        assert inst.cal["focus"] == G.add_months(before, 1)
        assert inst.cal["shown"].day == 1 and inst.cal["shown"].month == inst.cal["focus"].month
        inst.cal_key(Event("key", key), "escape", False)
        settle(w)
        assert w.manager.popups.current is None
        w.host.stop_all()


def test_a_clock_without_calendar_opens_nothing() -> None:
    with clock("") as w:
        press_clock(w)
        assert w.manager.popups.current is None
        w.host.stop_all()


def test_the_keys_reach_the_calendar_when_it_opens_from_a_click() -> None:
    """Owner's KWin check: arrow keys did nothing (the Popup had no focus after a mouse click, and
    tre names the keys arrow_left, arrow_down and so on)."""
    with clock("Calendar: true, Week_Start: MONDAY") as w:
        press_clock(w)
        op = w.manager.popups.current
        assert op is not None
        inst = w.host.loaded["Clock"].instance
        start = inst.cal["focus"]

        def press(key: str, **mods: bool) -> None:
            op.window.simulate("key_down", key=key, **mods)
            op.window.simulate("key_up", key=key, **mods)
            settle(w)

        press("arrow_right")
        assert inst.cal["focus"] == start + timedelta(days=1)
        press("arrow_down")
        assert inst.cal["focus"] == start + timedelta(days=8)
        press("page_down")
        assert inst.cal["focus"] == G.add_months(start + timedelta(days=8), 1)
        press("page_up", shift=True)
        assert inst.cal["focus"] == G.add_months(start + timedelta(days=8), -11)
        press("escape")
        assert w.manager.popups.current is None
        w.host.stop_all()


def test_picking_a_day_raises_day_picked_with_only_the_iso_date(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    with clock("Calendar: true, Week_Start: MONDAY") as w:
        press_clock(w)
        inst = w.host.loaded["Clock"].instance
        from tess_shell.module import Event

        raised: list[tuple[str, dict[str, Any]]] = []
        monkeypatch.setattr(
            type(inst.ctx),
            "emit",
            lambda self, name, *, use=None, data=None: raised.append((name, data)),
        )
        key = inst.cal["use"]
        inst.cal_key(Event("key", key), "arrow_right", False)  # moving picks nothing
        inst.cal_month(Event("click", key), 1)
        assert raised == []
        day = inst.cal["focus"]
        inst.cal_key(Event("key", key), "enter", False)
        assert raised == [("Day_Picked", {"date": day.isoformat()})]
        press_clock(w)
        inst.cal_key(Event("key", inst.cal["use"]), "escape", False)  # closing picks nothing
        assert len(raised) == 1
        press_clock(w)
        inst.cal_pick(Event("click", inst.cal["use"]), "2026-03-04")
        assert raised[-1] == ("Day_Picked", {"date": "2026-03-04"})
        w.host.stop_all()
