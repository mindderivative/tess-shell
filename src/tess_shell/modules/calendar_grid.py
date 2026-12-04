"""The month grid of the Clock's calendar (UX spec Calendar Popup): six weeks of seven days, the
keys that move through it, and where a week starts. Pure: dates in, plain data out; no clock,
no locale call except :func:`default_week_start`, which reads the name it is given.

A day is a dict the layout draws: its ``key`` (``2026-12-19``), the number, whether it belongs to
the shown month, today, the day the keys are on (``focus``), and the words a screen reader hears.
"""

from __future__ import annotations

import calendar
from datetime import date, timedelta
from typing import Any

WEEK_STARTS = ("MONDAY", "SUNDAY", "SATURDAY")
_FIRST = {"MONDAY": 0, "SUNDAY": 6, "SATURDAY": 5}  # the weekday number (Monday is 0)

# regions whose week starts on Sunday or Saturday; every other starts on Monday
_SUNDAY = frozenset(
    (
        "US CA MX BR JP KR TW HK IL IN PH TH ZA AU NZ "
        "AR CL CO PE VE BO PY UY EC GT HN NI PA PR SV DO"
    ).split()
)
_SATURDAY = frozenset("AF DZ BH IQ IR JO KW LY OM QA SD SY EG SA AE".split())


def default_week_start(locale_name: str) -> str:
    """The first day of the week of a locale name (``en_US.UTF-8``, ``de_DE``): by its region;
    ``MONDAY`` when the name has none (``C``, empty)."""
    region = locale_name.split(".")[0].split("@")[0].partition("_")[2].upper()
    if region in _SATURDAY:
        return "SATURDAY"
    if region in _SUNDAY:
        return "SUNDAY"
    return "MONDAY"


def week_of(day: date, week_start: str) -> date:
    """The first day of the week that holds ``day``."""
    return day - timedelta(days=(day.weekday() - _FIRST[week_start]) % 7)


def add_months(day: date, months: int) -> date:
    """``day`` moved ``months`` months, its day of the month kept or cut to the new month's last."""
    index = day.year * 12 + (day.month - 1) + months
    year, month = divmod(index, 12)
    month += 1
    last = calendar.monthrange(year, month)[1]
    return date(year, month, min(day.day, last))


def move(day: date, key: str, shift: bool, week_start: str) -> date | None:
    """Where the arrow, Home, End and Page keys take the day the keys are on (the APG grid keys);
    ``None`` for any other key. Shift with Page Up or Down moves a year."""
    first = week_of(day, week_start)
    match key:
        case "arrow_left":
            return day - timedelta(days=1)
        case "arrow_right":
            return day + timedelta(days=1)
        case "arrow_up":
            return day - timedelta(days=7)
        case "arrow_down":
            return day + timedelta(days=7)
        case "home":
            return first
        case "end":
            return first + timedelta(days=6)
        case "page_up":
            return add_months(day, -12 if shift else -1)
        case "page_down":
            return add_months(day, 12 if shift else 1)
    return None


def month_grid(
    shown: date,
    focus: date,
    today: date,
    week_start: str,
    day_name: Any,
    long_date: Any,
) -> list[dict[str, Any]]:
    """Six weeks of seven days for the month of ``shown``; the first week is the one that holds
    the 1st. ``day_name(d)`` and ``long_date(d)`` give a day's weekday and its full date in the
    caller's language; the label of a day is the full date, ``, today`` for today and
    ``, selected`` for the day the keys are on."""
    start = week_of(shown.replace(day=1), week_start)
    weeks: list[dict[str, Any]] = []
    for w in range(6):
        monday = start + timedelta(days=7 * w)
        days = []
        for i in range(7):
            d = monday + timedelta(days=i)
            label = str(long_date(d))
            if d == today:
                label += ", today"
            if d == focus:
                label += ", selected"
            days.append(
                {
                    "key": d.isoformat(),
                    "number": d.day,
                    "outside": d.month != shown.month,
                    "today": d == today,
                    "focus": d == focus,
                    "label": label,
                }
            )
        weeks.append({"week": (monday + timedelta(days=3)).isocalendar().week, "days": days})
    return weeks


def weekday_row(week_start: str, name: Any) -> list[dict[str, str]]:
    """The seven column headers from the first day of the week: a narrow initial and the full
    name (the header's accessible name). ``name(weekday)`` is the full weekday name, Monday 0."""
    first = _FIRST[week_start]
    out = []
    for i in range(7):
        full = str(name((first + i) % 7))
        out.append({"initial": full[:1].upper(), "name": full})
    return out
