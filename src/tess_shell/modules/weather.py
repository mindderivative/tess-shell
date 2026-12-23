"""The Weather module: one place from Open-Meteo (Weather Module; UX note "Weather Module").

The pure parts (the request, the condition table, the texts, the forecast read from the answer) are
plain functions; :class:`WeatherMixin` is the schedule, the state and the actions. The request is
``tess_shell.modules.netfetch`` (the rules of a network module) on a worker thread; the result
comes back through ``ctx.call_soon``. The shipped module extends ``Module`` directly and keeps its
``@action`` methods."""

from __future__ import annotations

import math
import subprocess
import threading
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import TYPE_CHECKING, Any

from tess_shell.modules import netfetch
from tess_shell.modules.calls import caller_use, toggle_off

if TYPE_CHECKING:
    from tess_shell.modules.context import UseRecord
    from tess_shell.modules.ticks import Cancellable

POPUP = "Weather_Popup"
PROVIDERS = {"OPEN_METEO": ("api.open-meteo.com", "/v1/forecast")}
ATTRIBUTION = "Weather data by Open-Meteo.com"
ATTRIBUTION_URL = "https://open-meteo.com/"
NBSP = "\u00a0"
DASHES = "--"
HOURS_SHOWN, DAYS_SHOWN = 8, 5
BACKOFF_MINUTES = (1, 2, 4, 8)
MIN_REFRESH, DEFAULT_REFRESH, MAX_REFRESH = 10, 30, 7 * 24 * 60
MAX_SHOWN = 1e6
WATCHDOG = 30.0  # seconds a request may run before the loop gives up on it (the fetch has 10)
REFRESH_SPACING = 10.0  # seconds between two request starts
ANNOUNCE_GAP = 2.0  # a repeat of the same text inside this is dropped
OK, STALE, FAILED, LOADING, NO_LOCATION = "OK", "STALE", "FAILED", "LOADING", "NO_LOCATION"
NO_LOCATION_TEXT = (
    "No location set. Set Latitude, Longitude and Place in the settings of this module."
)
UNKNOWN_ICON, UNKNOWN_TEXT = "mdi:cloud-question", "unknown conditions"
CAUSES = {
    netfetch.NO_CONNECTION: "Could not load the weather. No connection to Open-Meteo. Try again.",
    netfetch.RATE_LIMITED: "Open-Meteo is limiting requests. Try again later.",
    netfetch.HTTP: "Open-Meteo reported an error. Try again later.",
    netfetch.BAD_DATA: "Open-Meteo sent data this module cannot read.",
}

# (day icon, night icon, text) by WMO weather code (the provider's table)
_CLEAR = ("mdi:weather-sunny", "mdi:weather-night")
_PARTLY = ("mdi:weather-partly-cloudy", "mdi:weather-night-partly-cloudy")
CONDITIONS: dict[int, tuple[str, str, str]] = {
    0: (*_CLEAR, "clear sky"),
    1: (*_CLEAR, "mainly clear"),
    2: (*_PARTLY, "partly cloudy"),
    3: ("mdi:weather-cloudy", "mdi:weather-cloudy", "overcast"),
}
for _codes, _icon, _text in (
    ((45, 48), "mdi:weather-fog", "fog"),
    ((51, 53, 55), "mdi:weather-rainy", "drizzle"),
    ((61, 63), "mdi:weather-rainy", "rain"),
    ((80, 81), "mdi:weather-rainy", "rain showers"),
    ((65,), "mdi:weather-pouring", "heavy rain"),
    ((82,), "mdi:weather-pouring", "violent rain showers"),
    ((56, 57), "mdi:weather-snowy-rainy", "freezing drizzle"),
    ((66, 67), "mdi:weather-snowy-rainy", "freezing rain"),
    ((71, 73, 77), "mdi:weather-snowy", "snow"),
    ((85,), "mdi:weather-snowy", "snow showers"),
    ((75,), "mdi:weather-snowy-heavy", "heavy snow"),
    ((86,), "mdi:weather-snowy-heavy", "heavy snow showers"),
    ((95,), "mdi:weather-lightning-rainy", "thunderstorm"),
    ((97,), "mdi:weather-lightning-rainy", "heavy thunderstorm"),
    ((96,), "mdi:weather-hail", "thunderstorm with hail"),
    ((99,), "mdi:weather-hail", "thunderstorm with heavy hail"),
):
    for _code in _codes:
        CONDITIONS[_code] = (_icon, _icon, _text)

CURRENT_VARIABLES = (
    "temperature_2m,apparent_temperature,relative_humidity_2m,is_day,weather_code,"
    "wind_speed_10m,wind_direction_10m"
)
HOURLY_VARIABLES = "temperature_2m,weather_code,precipitation_probability,is_day"
DAILY_VARIABLES = "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max"
COMPASS = (
    "north", "northeast", "east", "southeast", "south", "southwest", "west", "northwest",
)  # fmt: skip


# -- the settings ---------------------------------------------------------------------------------


@dataclass(slots=True)
class Settings:
    """What a call's params make: ``problem`` is empty when a request can be made."""

    lat: float = 0.0
    lon: float = 0.0
    place: str = ""
    units: str = "METRIC"
    refresh: int = DEFAULT_REFRESH
    problem: str = ""
    warnings: list[str] = field(default_factory=list)


def _number(value: Any) -> float | None:
    """A finite number; an integer too big for a float, a NaN, an infinity, a bool or any other
    type is ``None`` (the answer of a server is not trusted to hold sane numbers)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    try:
        number = float(value)
    except OverflowError:
        return None
    return number if math.isfinite(number) else None


def settings_of(params: Mapping[str, Any]) -> Settings:
    """Read the params; an invalid one never raises: it makes ``problem`` (no request) or a
    fallback with a warning."""
    s = Settings(place=str(params.get("Place") or "").strip())
    units = str(params.get("Units", "METRIC")).strip().upper()
    if units in ("METRIC", "IMPERIAL"):
        s.units = units
    else:
        s.warnings.append(
            f"Units {params.get('Units')!r} is not METRIC or IMPERIAL: METRIC is used"
        )
    raw = params.get("Refresh_Minutes", DEFAULT_REFRESH)
    minutes = _number(raw)
    if minutes is None:
        s.warnings.append(f"Refresh_Minutes {raw!r} is not a number: {DEFAULT_REFRESH} is used")
    elif minutes < MIN_REFRESH:
        s.warnings.append(f"Refresh_Minutes {raw!r} is below {MIN_REFRESH}: {MIN_REFRESH} is used")
        s.refresh = MIN_REFRESH
    elif minutes > MAX_REFRESH:
        s.warnings.append(f"Refresh_Minutes {raw!r} is above {MAX_REFRESH}: {MAX_REFRESH} is used")
        s.refresh = MAX_REFRESH
    else:
        s.refresh = int(minutes)
    provider = str(params.get("Provider", "OPEN_METEO")).strip().upper()
    lat_raw, lon_raw = params.get("Latitude"), params.get("Longitude")
    lat, lon = _number(lat_raw), _number(lon_raw)
    if (lat_raw is None and lon_raw is None) or (lat == 0 and lon == 0):  # 0 and 0: not set
        s.problem = NO_LOCATION_TEXT
    elif lat is None or not -90 <= lat <= 90:
        s.problem = "Latitude must be between -90 and 90"
    elif lon is None or not -180 <= lon <= 180:
        s.problem = "Longitude must be between -180 and 180"
    elif provider not in PROVIDERS:
        s.problem = "Provider is not supported"
    else:
        s.lat, s.lon = lat, lon
    if s.problem and s.problem != NO_LOCATION_TEXT:
        s.warnings.append(s.problem)
    return s


def request_params(lat: float, lon: float, units: str) -> dict[str, str]:
    """The query: the rounded coordinates, the variables and the units. Nothing else is sent."""
    params = {
        "latitude": f"{lat:.2f}",
        "longitude": f"{lon:.2f}",
        "current": CURRENT_VARIABLES,
        "hourly": HOURLY_VARIABLES,
        "daily": DAILY_VARIABLES,
        "forecast_hours": "9",
        "forecast_days": "6",
        "timezone": "auto",
    }
    if units == "IMPERIAL":
        params["temperature_unit"] = "fahrenheit"
        params["wind_speed_unit"] = "mph"
    return params


# -- the texts ------------------------------------------------------------------------------------


def condition(code: Any, is_day: bool = True) -> tuple[str, str]:
    """The glyph and the words for a WMO code; a code the table lacks is the unknown one."""
    number = _number(code)
    found = CONDITIONS.get(int(number)) if number is not None and number == int(number) else None
    if found is None:
        return UNKNOWN_ICON, UNKNOWN_TEXT
    return (found[0] if is_day else found[1]), found[2]


def whole(value: float | None) -> int | None:
    """Rounded to the whole degree, halves away from zero; ``-0`` reads ``0``."""
    if value is None or abs(value) > MAX_SHOWN:
        return None  # a value no weather has is shown as missing, not as 300 digits
    n = int(math.floor(abs(value) + 0.5))
    return -n if value < 0 and n else n


def temp_text(value: float | None, units: str) -> str:
    n = whole(value)
    unit = "°F" if units == "IMPERIAL" else "°C"
    return f"{DASHES if n is None else n}{NBSP}{unit}"


def temp_spoken(value: float | None, units: str) -> str:
    n = whole(value)
    scale = "Fahrenheit" if units == "IMPERIAL" else "Celsius"
    if n is None:
        return "unknown temperature"
    return f"{'minus ' if n < 0 else ''}{abs(n)} degrees {scale}"


def degrees(value: float | None) -> str:
    n = whole(value)
    return f"{DASHES}°" if n is None else f"{n}°"


def percent(value: float | None) -> str:
    n = whole(value)
    return DASHES if n is None else f"{n}{NBSP}%"


def compass(direction: float | None) -> str:
    if direction is None:
        return ""
    return COMPASS[int(((direction % 360) + 22.5) // 45) % 8]


def speed_unit(units: str) -> str:
    return "mph" if units == "IMPERIAL" else "km/h"


def wind_text(speed: float | None, direction: float | None, units: str) -> str:
    n = whole(speed)
    value = f"{DASHES if n is None else n}{NBSP}{speed_unit(units)}"
    return f"{compass(direction)} {value}".strip()


def wind_spoken(speed: float | None, direction: float | None, units: str) -> str:
    n = whole(speed)
    words = "kilometers per hour" if units == "METRIC" else "miles per hour"
    return f"wind {compass(direction)} {DASHES if n is None else n} {words}".replace("  ", " ")


def age_text(seconds: float) -> str:
    """``N min ago`` under an hour, ``N h ago`` under 48 hours, then ``N d ago``."""
    minutes = max(int(seconds // 60), 0)
    if minutes < 60:
        return f"{minutes} min ago"
    if minutes < 48 * 60:
        return f"{minutes // 60} h ago"
    return f"{minutes // 1440} d ago"


def age_spoken(seconds: float) -> str:
    minutes = max(int(seconds // 60), 0)
    if minutes < 60:
        return f"{minutes} minutes ago"
    if minutes < 48 * 60:
        return f"{minutes // 60} hours ago"
    return f"{minutes // 1440} days ago"


def clock_text(when: float) -> str:
    return time.strftime("%H:%M", time.localtime(when))


# -- the forecast ---------------------------------------------------------------------------------


def _at(values: Any, index: int) -> float | None:
    if not isinstance(values, list) or not 0 <= index < len(values):
        return None
    return _number(values[index])


def _text_at(values: Any, index: int) -> str:
    if isinstance(values, list) and 0 <= index < len(values):
        return str(values[index]) if isinstance(values[index], str) else ""
    return ""


def _section(data: Mapping[str, Any], name: str) -> Mapping[str, Any]:
    section = data.get(name)
    return section if isinstance(section, dict) else {}


def _dashes(value: float | None) -> str:
    n = whole(value)
    return DASHES if n is None else str(n)


def _rain_spoken(value: float | None) -> str:
    n = whole(value)
    return f"precipitation {DASHES if n is None else f'{n} percent'}"


def _degrees_spoken(value: float | None) -> str:
    n = whole(value)
    if n is None:
        return f"{DASHES} degrees"
    return f"{'minus ' if n < 0 else ''}{abs(n)} degrees"


def _hours(hourly: Mapping[str, Any]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for i in range(1, 1 + HOURS_SHOWN):
        try:
            shown = datetime.fromisoformat(_text_at(hourly.get("time"), i)).strftime("%H:%M")
        except ValueError:
            continue
        day = _at(hourly.get("is_day"), i) != 0
        icon, words = condition(_at(hourly.get("weather_code"), i), day)
        temp = _at(hourly.get("temperature_2m"), i)
        rain = _at(hourly.get("precipitation_probability"), i)
        rows.append(
            {
                "key": i,
                "time": shown,
                "icon": icon,
                "temp": degrees(temp),
                "precip": percent(rain),
                "name": f"{shown}, {words}, {_degrees_spoken(temp)}, {_rain_spoken(rain)}",
            }
        )
    return rows


def _days(daily: Mapping[str, Any]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for i in range(1, 1 + DAYS_SHOWN):
        try:
            when = date.fromisoformat(_text_at(daily.get("time"), i))
        except ValueError:
            continue
        label = "Tomorrow" if i == 1 else when.strftime("%a")
        icon, words = condition(_at(daily.get("weather_code"), i))
        low, high = _at(daily.get("temperature_2m_min"), i), _at(daily.get("temperature_2m_max"), i)
        rain = _at(daily.get("precipitation_probability_max"), i)
        rows.append(
            {
                "key": i,
                "day": label,
                "icon": icon,
                "range": f"{degrees(low)} / {degrees(high)}",
                "precip": percent(rain),
                "name": f"{label}, {words}, {_dashes(low)} to {_dashes(high)} degrees, "
                f"{_rain_spoken(rain)}",
            }
        )
    return rows


def parse(data: Mapping[str, Any], units: str, place: str, local_offset: int) -> dict[str, Any]:
    """The forecast the module shows, read from the answer. A value that is missing or has the wrong
    type becomes ``--``; an answer with no ``current`` object is ``BAD_DATA``."""
    current = data.get("current")
    if not isinstance(current, dict):
        raise netfetch.FetchError(netfetch.BAD_DATA, "no current values")
    day = _number(current.get("is_day")) != 0
    icon, words = condition(current.get("weather_code"), day)
    temp, feels = (
        _number(current.get("temperature_2m")),
        _number(current.get("apparent_temperature")),
    )
    speed = _number(current.get("wind_speed_10m"))
    direction = _number(current.get("wind_direction_10m"))
    humidity = _number(current.get("relative_humidity_2m"))
    daily = _section(data, "daily")
    low, high = _at(daily.get("temperature_2m_min"), 0), _at(daily.get("temperature_2m_max"), 0)
    offset = _number(data.get("utc_offset_seconds"))
    elsewhere = offset is not None and int(offset) != local_offset
    humid = "humidity " + (DASHES if whole(humidity) is None else f"{whole(humidity)} percent")
    return {
        "icon": icon,
        "words": words,
        "condition": words,
        "temp": temp_text(temp, units),
        "temp_spoken": temp_spoken(temp, units),
        "feels": temp_text(feels, units),
        "feels_spoken": temp_spoken(feels, units),
        "wind": wind_text(speed, direction, units),
        "wind_spoken": wind_spoken(speed, direction, units),
        "humidity": percent(humidity),
        "humidity_spoken": humid,
        "low_high": f"{degrees(low)} / {degrees(high)}",
        "low_high_spoken": f"low {_dashes(low)} high {_dashes(high)}",
        "hours": _hours(_section(data, "hourly")),
        "days": _days(daily),
        "hours_heading": f"Next hours, {place} time" if elsewhere and place else "Next hours",
    }


# -- the state of one use -------------------------------------------------------------------------


@dataclass(slots=True)
class Rec:
    settings: Settings
    forecast: dict[str, Any] | None = None
    success_at: float | None = None
    error: str = ""
    failures: int = 0
    due: float = 0.0  # the wall time the next request is due
    in_flight: bool = False
    started_at: float = 0.0
    deferred_to: float | None = None  # a Refresh press inside the spacing runs at this time
    manual: bool = False  # the running request was asked for with a press
    serial: int = 0
    restart: bool = False  # a request is due, but an old one of this use is still running
    seen_condition: str = ""
    said_stale: bool = False
    said_failure: bool = False


def next_delay_minutes(failures: int, refresh: int) -> int:
    """Minutes to the next request after ``failures`` in a row: 1, 2, 4, 8, then every refresh."""
    return BACKOFF_MINUTES[failures - 1] if 1 <= failures <= len(BACKOFF_MINUTES) else refresh


def is_stale(rec: Rec, now: float) -> bool:
    return rec.success_at is not None and now - rec.success_at > 2 * rec.settings.refresh * 60


class WeatherMixin:
    """The schedule, the state of every use and the actions. ``ctx`` is the module's context."""

    ctx: Any

    def __init__(self) -> None:
        self.recs: dict[str, Rec] = {}
        self.serial = 0  # the number of the last request: an answer is applied only if it matches
        self.live: dict[str, int] = {}  # use key -> the request whose thread is running
        self.clock: Callable[[], float] = time.time
        self.fetcher: Callable[..., dict[str, Any]] = netfetch.fetch_json
        self.opener: Callable[[str], None] = open_in_browser
        self.minute: Cancellable | None = None
        self.second: Cancellable | None = None
        self.said: dict[str, float] = {}
        self.warned: set[tuple[str, str]] = set()

    # -- the module's lifecycle --

    def start(self) -> None:
        for use in list(self.ctx.uses.values()):
            self.setup(use)
        self.arm()

    def use_added(self, use: UseRecord) -> None:
        self.setup(use)
        self.arm()

    def use_removed(self, use: UseRecord) -> None:
        self.recs.pop(use.key, None)
        self.arm()

    def reload(self) -> None:
        for use in list(self.ctx.uses.values()):
            old = self.recs.get(use.key)
            fresh = settings_of(use.params)
            same = old is not None and (old.settings.lat, old.settings.lon, old.settings.units) == (
                fresh.lat,
                fresh.lon,
                fresh.units,
            )
            if old is None or not same or fresh.problem:
                self.setup(use)
            else:
                old.settings = fresh
                self.publish(use)
        self.arm()

    def stop(self) -> None:
        for tick in (self.minute, self.second):
            if tick is not None:
                tick.cancel()
        self.minute = self.second = None
        self.recs.clear()  # a request in flight is ignored when it arrives
        self.live.clear()

    def setup(self, use: UseRecord) -> None:
        settings = settings_of(use.params)
        for text in settings.warnings:
            if (use.key, text) not in self.warned:
                self.warned.add((use.key, text))
                self.ctx.log.warning(text)
        rec = Rec(settings=settings)
        self.recs[use.key] = rec
        self.publish(use)
        if not settings.problem:
            self.begin(use.key, manual=False)

    def arm(self) -> None:
        """The minute tick runs while some use can make a request; no other timer does."""
        wanted = any(not r.settings.problem for r in self.recs.values())
        if wanted and self.minute is None:
            self.minute = self.ctx.on_tick("minute", self.on_minute)
        elif not wanted and self.minute is not None:
            self.minute.cancel()
            self.minute = None
        pending = any(r.deferred_to is not None for r in self.recs.values())
        if pending and self.second is None:
            self.second = self.ctx.on_tick("second", self.on_second)
        elif not pending and self.second is not None:
            self.second.cancel()
            self.second = None

    # -- the schedule --

    def on_minute(self) -> None:
        now = self.clock()
        for key, rec in list(self.recs.items()):
            use = self.ctx.uses.get(key)
            if use is None or rec.settings.problem:
                continue
            if rec.in_flight and now - rec.started_at > WATCHDOG:
                self.abandon(key, rec, now)  # a stuck lookup or read: not waited for any longer
            if is_stale(rec, now) and not rec.said_stale:
                rec.said_stale = True
                self.announce("Weather data is out of date")
            if not rec.in_flight and now >= rec.due:
                self.begin(key, manual=False)
            else:
                self.publish(use)  # the age text moves

    def on_second(self) -> None:
        now = self.clock()
        for key, rec in list(self.recs.items()):
            if rec.deferred_to is not None and now >= rec.deferred_to and not rec.in_flight:
                rec.deferred_to = None
                self.begin(key, manual=True)
        self.arm()

    def begin(self, key: str, manual: bool) -> None:
        rec = self.recs.get(key)
        if rec is None or rec.in_flight or rec.settings.problem:
            return
        if key in self.live:  # never two requests for one use: this one starts when that ends
            rec.restart = True
            return
        rec.in_flight, rec.manual = True, manual
        rec.started_at = self.clock()
        self.serial += 1
        rec.serial = serial = self.serial
        self.live[key] = serial
        s = rec.settings
        host, path = PROVIDERS["OPEN_METEO"]
        params = request_params(s.lat, s.lon, s.units)
        use = self.ctx.uses.get(key)
        if use is not None:
            self.publish(use)

        def work() -> None:
            try:
                answer: dict[str, Any] | netfetch.FetchError = self.fetcher(host, path, params)
            except netfetch.FetchError as exc:
                answer = exc
            except Exception as exc:  # a bug must not leave the use waiting for ever
                answer = netfetch.FetchError(netfetch.BAD_DATA, type(exc).__name__)
            try:
                self.ctx.call_soon(lambda: self.arrived(key, serial, answer))
            except RuntimeError:
                pass  # the shell is gone

        threading.Thread(target=work, name="weather-request", daemon=True).start()

    def abandon(self, key: str, rec: Rec, now: float) -> None:
        """The loop stops waiting for a request that outran the watchdog: it counts as a failure
        and its thread, when it ends, is ignored."""
        self.live.pop(key, None)
        rec.serial = -rec.serial  # the late answer matches no request
        rec.in_flight = False
        manual, rec.manual = rec.manual, False
        self.failed(rec, netfetch.NO_CONNECTION, now, manual)
        use = self.ctx.uses.get(key)
        if use is not None:
            self.publish(use)

    def arrived(self, key: str, serial: int, answer: Any) -> None:
        if self.live.get(key) == serial:
            del self.live[key]
        rec, use = self.recs.get(key), self.ctx.uses.get(key)
        if rec is not None and rec.restart and key not in self.live and rec.serial != serial:
            rec.restart = False  # the use was set up again while this one ran: ask now
            self.begin(key, manual=False)
        if rec is None or use is None or rec.serial != serial:
            return
        now = self.clock()
        rec.in_flight = False
        manual, rec.manual = rec.manual, False
        if isinstance(answer, netfetch.FetchError):
            self.failed(rec, answer.kind, now, manual)
        else:
            try:
                forecast = parse(answer, rec.settings.units, rec.settings.place, local_offset())
            except netfetch.FetchError as exc:
                self.failed(rec, exc.kind, now, manual)
            except Exception as exc:  # an odd answer is never allowed to leave the use stuck
                self.ctx.log.warning(f"the weather answer could not be read ({type(exc).__name__})")
                self.failed(rec, netfetch.BAD_DATA, now, manual)
            else:
                self.succeeded(rec, forecast, now, manual)
        self.publish(use)
        self.arm()

    def succeeded(self, rec: Rec, forecast: dict[str, Any], now: float, manual: bool) -> None:
        changed = rec.seen_condition not in ("", forecast["condition"])
        rec.forecast, rec.success_at, rec.error = forecast, now, ""
        rec.failures, rec.said_stale, rec.said_failure = 0, False, False
        rec.due = now + rec.settings.refresh * 60
        if manual:
            self.announce("Weather updated")
        elif changed:
            place = rec.settings.place
            where = f" in {place}" if place else ""
            self.announce(f"Weather{where}: {forecast['condition']}, {forecast['temp_spoken']}")
        rec.seen_condition = forecast["condition"]

    def failed(self, rec: Rec, kind: str, now: float, manual: bool) -> None:
        rec.error = kind
        rec.failures += 1
        rec.due = now + next_delay_minutes(rec.failures, rec.settings.refresh) * 60
        self.ctx.log.warning(f"the weather request failed ({kind})")  # no body, no coordinates
        if manual or not rec.said_failure:
            self.announce("Could not update the weather")
        rec.said_failure = True

    def announce(self, text: str) -> None:
        now = self.clock()
        if now - self.said.get(text, -1e9) < ANNOUNCE_GAP:
            return
        self.said[text] = now
        self.ctx.announce(text, politeness="polite")

    # -- what is shown --

    def state_of(self, rec: Rec, now: float) -> str:
        if rec.settings.problem:
            return NO_LOCATION
        if rec.error:
            return FAILED
        if rec.forecast is None:
            return LOADING
        return STALE if is_stale(rec, now) else OK

    def bar_values(self, rec: Rec, icon: str, now: float) -> dict[str, Any]:
        s, f = rec.settings, rec.forecast
        state = self.state_of(rec, now)
        place = s.place or (f"{s.lat:.2f}, {s.lon:.2f}" if not s.problem else "")
        head = f"Weather, {place}" if place else "Weather"
        stale = is_stale(rec, now)
        age = age_spoken(now - rec.success_at) if rec.success_at is not None else ""
        mark = ""
        if state == FAILED:
            mark = "mdi:cloud-off-outline"
        elif stale:
            mark = "mdi:information-outline"
        if state == NO_LOCATION:
            name = (
                "Weather, no location set"
                if s.problem == NO_LOCATION_TEXT
                else "Weather, settings not valid"
            )
            return {
                "state": state, "glyph": icon, "text": "", "mark": "", "name": name,
                "tooltip": name, "error": "",
            }  # fmt: skip
        if f is None:
            if state == FAILED:
                name = (
                    f"{head}, unavailable, no connection"
                    if rec.error == netfetch.NO_CONNECTION
                    else f"{head}, unavailable"
                )
                glyph = "mdi:cloud-off-outline"
            else:
                name, glyph = f"{head}, loading", icon
            return {
                "state": state, "glyph": glyph, "text": temp_text(None, s.units),
                "mark": "", "name": name, "tooltip": name, "error": rec.error,
            }  # fmt: skip
        name = f"{head}, {f['temp_spoken']}, {f['words']}"
        brief = f"{place}: " if place else ""
        tip = f"{brief}{f['temp']}, {f['words']}, feels like {f['feels']}"
        if stale:
            name += f", out of date, updated {age}"
            tip += f"; Updated {age_text(now - (rec.success_at or now))}"
        if state == FAILED:
            name += ", could not update"
            tip += "; Could not update"
        return {
            "state": state, "glyph": f["icon"], "text": f["temp"], "mark": mark,
            "name": name, "tooltip": f"{tip}. {ATTRIBUTION}", "error": rec.error,
        }  # fmt: skip

    def popup_values(self, rec: Rec, bar: Mapping[str, Any], now: float) -> dict[str, Any]:
        s, f = rec.settings, rec.forecast
        place = s.place or (f"{s.lat:.2f}, {s.lon:.2f}" if not s.problem else "")
        data: dict[str, Any] = {
            "state": bar["state"],
            "title": f"Weather, {place}" if place else "Weather",
            "place": place,
            "loading": bar["state"] == LOADING,
            "busy": rec.in_flight,
            "problem": s.problem,
            "has_problem": bool(s.problem),
            "has_data": f is not None,
            "has_message": False,
            "message": "",
            "detail": "",
            "attribution": ATTRIBUTION,
            "has_attribution": f is not None,
            "refreshing": rec.in_flight and f is not None,
            "current": {},
            "hours": [],
            "days": [],
            "hours_heading": "Next hours",
            "updated": "",
            "stale": False,
            "description": "",
        }
        if rec.error:
            data["has_message"] = True
            data["message"] = CAUSES.get(rec.error, CAUSES[netfetch.HTTP])
            if rec.success_at is not None:
                data["detail"] = f"Showing data from {clock_text(rec.success_at)}"
        if f is not None and rec.success_at is not None:
            stale = is_stale(rec, now)
            data["stale"] = stale
            data["updated"] = (
                f"Updated {age_text(now - rec.success_at)}"
                if stale
                else f"Updated {clock_text(rec.success_at)}"
            )
            data["current"] = {
                "icon": f["icon"],
                "temp": f["temp"],
                "words": f["words"],
                "feels": f["feels"],
                "wind": f["wind"],
                "humidity": f["humidity"],
                "low_high": f["low_high"],
            }
            data["hours"], data["days"] = f["hours"], f["days"]
            data["hours_heading"] = f["hours_heading"]
            data["description"] = (
                f"{f['temp_spoken']}, {f['words']}, feels like {f['feels_spoken']}, "
                f"{f['wind_spoken']}, {f['humidity_spoken']}, {f['low_high_spoken']}"
            )
        return data

    def publish(self, use: UseRecord) -> None:
        rec = self.recs.get(use.key)
        if rec is None:
            return
        now = self.clock()
        icon = str(use.params.get("Icon") or "mdi:weather-cloudy-clock")
        bar = self.bar_values(rec, icon, now)
        for key, value in bar.items():
            self.ctx.send(key, value, use=use)
        self.ctx.send("busy", rec.in_flight, use=use)
        self.ctx.send("has_mark", bool(bar["mark"]), use=use)
        if self.ctx.is_popup_open(POPUP):
            self.ctx.update_popup(POPUP, self.popup_values(rec, bar, now))

    # -- the actions' work --

    def use_of(self, event: Any) -> UseRecord | None:
        return self.ctx.uses.get(event.use)  # type: ignore[no-any-return]

    def do_open(self, event: Any) -> None:
        use = caller_use(self.ctx, event)
        rec = self.recs.get(use.key) if use is not None else None
        if use is None or rec is None:
            return
        if self.ctx.is_popup_open(POPUP):
            toggle_off(self.ctx, event, use, POPUP)  # the same press closes it
            return
        now = self.clock()
        bar = self.bar_values(rec, str(use.params.get("Icon") or "mdi:weather-cloudy-clock"), now)
        self.ctx.popup(POPUP, data=self.popup_values(rec, bar, now), use=use)  # sends nothing

    def do_close(self, event: Any) -> None:
        use = caller_use(self.ctx, event)
        if use is not None and self.ctx.is_popup_open(POPUP):
            toggle_off(self.ctx, event, use, POPUP)

    def do_refresh(self, event: Any) -> None:
        """A press on Refresh or Retry: one request now, or at the end of the 10 seconds after the
        last start; never two in flight."""
        use = self.use_of(event)
        rec = self.recs.get(use.key) if use is not None else None
        if use is None or rec is None or rec.settings.problem or rec.in_flight:
            return
        now = self.clock()
        if rec.deferred_to is not None:
            return  # one is already waiting
        if rec.started_at and now - rec.started_at < REFRESH_SPACING:
            rec.deferred_to = rec.started_at + REFRESH_SPACING
            self.arm()
            return
        self.begin(use.key, manual=True)

    def do_open_attribution(self, event: Any) -> None:
        """The attribution link: the provider's page in the system browser (a fixed address)."""
        try:
            self.opener(ATTRIBUTION_URL)
        except OSError as exc:
            self.ctx.log.warning(f"the browser could not be started ({exc})")


def local_offset() -> int:
    return time.localtime().tm_gmtoff or 0


def open_in_browser(url: str) -> None:
    subprocess.Popen(["xdg-open", url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)  # noqa: S603, S607
