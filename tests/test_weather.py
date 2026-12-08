"""The Weather module: the request, the schedule, the states and the texts (Weather Module). The
server is a function that answers or fails; the clock is a variable; the module runs against a
stub context. The request runs on a real worker thread."""

from __future__ import annotations

import threading
from types import SimpleNamespace
from typing import Any

import pytest

from tess_shell.modules import netfetch
from tess_shell.modules import weather as W


def sample(**over: Any) -> dict[str, Any]:
    data: dict[str, Any] = {
        "utc_offset_seconds": 3600,
        "current": {
            "temperature_2m": 18.4, "apparent_temperature": 15.6, "relative_humidity_2m": 62,
            "is_day": 1, "weather_code": 2, "wind_speed_10m": 14.2, "wind_direction_10m": 315,
        },
        "hourly": {
            "time": [f"2026-12-08T{h:02d}:00" for h in range(13, 22)],
            "temperature_2m": [18, 19, None, 17, 16, 15, 14, 13, 12],
            "weather_code": [2, 2, 61, 3, 3, 0, 0, 0, 0],
            "precipitation_probability": [0, 10, 40, None, 0, 0, 0, 0, 0],
            "is_day": [1, 1, 1, 1, 0, 0, 0, 0, 0],
        },
        "daily": {
            "time": [f"2026-12-{d:02d}" for d in range(8, 14)],
            "weather_code": [2, 61, 3, 0, 71, 95],
            "temperature_2m_max": [19, 17, 16, 15, 1, 12],
            "temperature_2m_min": [12, 9, 8, 7, -0.4, 5],
            "precipitation_probability_max": [10, 40, 20, 0, 80, 60],
        },
    }  # fmt: skip
    data.update(over)
    return data


# -- the pure parts -------------------------------------------------------------------------------


def test_the_request_has_rounded_coordinates_the_listed_variables_and_nothing_else() -> None:
    p = W.request_params(52.5200066, 13.404954, "METRIC")
    assert (p["latitude"], p["longitude"]) == ("52.52", "13.40")
    assert set(p) == {
        "latitude", "longitude", "current", "hourly", "daily", "forecast_hours", "forecast_days",
        "timezone",
    }  # fmt: skip
    imperial = W.request_params(1.0, 2.0, "IMPERIAL")
    assert (imperial["temperature_unit"], imperial["wind_speed_unit"]) == ("fahrenheit", "mph")


def test_settings_fall_back_with_a_warning_and_a_bad_location_means_no_request() -> None:
    s = W.settings_of(
        {"Latitude": 52.5, "Longitude": 13.4, "Refresh_Minutes": 5, "Units": "kelvin"}
    )
    assert (s.refresh, s.units, s.problem) == (10, "METRIC", "")
    assert len(s.warnings) == 2
    assert (
        W.settings_of({"Latitude": 52.5, "Longitude": 13.4, "Refresh_Minutes": "x"}).refresh == 30
    )
    assert W.settings_of({}).problem == W.NO_LOCATION_TEXT
    assert W.settings_of({"Latitude": 0, "Longitude": 0}).problem == W.NO_LOCATION_TEXT
    assert (
        W.settings_of({"Latitude": 91, "Longitude": 0}).problem
        == "Latitude must be between -90 and 90"
    )
    assert "Longitude must be between" in W.settings_of({"Latitude": 0, "Longitude": 181}).problem
    bad = W.settings_of({"Latitude": 1, "Longitude": 1, "Provider": "OTHER"})
    assert bad.problem == "Provider is not supported" and bad.warnings == [bad.problem]


def test_rounding_halves_away_from_zero_and_minus_zero_reads_zero() -> None:
    nb = W.NBSP
    assert W.temp_text(0.5, "METRIC") == f"1{nb}°C" and W.temp_text(-0.5, "METRIC") == f"-1{nb}°C"
    assert (
        W.temp_text(-0.4, "IMPERIAL") == f"0{nb}°F" and W.temp_text(None, "METRIC") == f"--{nb}°C"
    )
    assert W.temp_spoken(-3.2, "METRIC") == "minus 3 degrees Celsius"
    assert W.wind_text(14.2, 315, "IMPERIAL") == f"northwest 14{nb}mph"


def test_the_condition_table_maps_day_and_night_and_unknown_codes() -> None:
    assert W.condition(0, True) == ("mdi:weather-sunny", "clear sky")
    assert W.condition(0, False)[0] == "mdi:weather-night"
    assert W.condition(65)[0] == "mdi:weather-pouring" and W.condition(99)[0] == "mdi:weather-hail"
    assert (
        W.condition(1234) == (W.UNKNOWN_ICON, W.UNKNOWN_TEXT)
        and W.condition(None)[0] == W.UNKNOWN_ICON
    )
    icons = {icon for day, night, _ in W.CONDITIONS.values() for icon in (day, night)}
    from tess_shell import shipped

    mdi = (shipped.__path__[0] if hasattr(shipped, "__path__") else "") + "/Icons/mdi.json"
    text = open(mdi, encoding="utf-8").read()
    assert all(f'"{i.removeprefix("mdi:")}"' in text for i in icons | {W.UNKNOWN_ICON})


def test_the_forecast_has_8_hours_after_the_current_one_and_5_days_from_tomorrow() -> None:
    f = W.parse(sample(), "METRIC", "Berlin", 3600)
    assert [h["time"] for h in f["hours"]] == [f"{h}:00" for h in range(14, 22)]
    assert f["hours"][1]["temp"] == "--°" and f["hours"][2]["precip"] == "--"  # nulls: --
    assert f["hours"][1]["name"] == "15:00, rain, -- degrees, precipitation 40 percent"
    assert [d["day"] for d in f["days"]][0] == "Tomorrow" and len(f["days"]) == 5
    assert f["days"][3]["range"] == "0° / 1°"  # -0.4 reads 0
    assert f["low_high"] == "12° / 19°" and f["hours_heading"] == "Next hours"
    assert W.parse(sample(), "METRIC", "Berlin", 0)["hours_heading"] == "Next hours, Berlin time"


def test_an_answer_with_no_current_values_is_bad_data_and_a_wrong_type_shows_dashes() -> None:
    with pytest.raises(netfetch.FetchError) as info:
        W.parse({"hourly": {}}, "METRIC", "", 0)
    assert info.value.kind == netfetch.BAD_DATA
    odd = sample(current={"temperature_2m": "warm", "weather_code": "x"}, hourly=5, daily=None)
    f = W.parse(odd, "METRIC", "", 0)
    assert f["temp"] == f"--{W.NBSP}°C" and f["hours"] == [] and f["days"] == []


def test_the_backoff_is_1_2_4_8_minutes_then_the_interval_and_stale_is_after_two() -> None:
    assert [W.next_delay_minutes(n, 30) for n in range(1, 7)] == [1, 2, 4, 8, 30, 30]
    rec = W.Rec(settings=W.Settings(refresh=30), success_at=1000.0)
    assert not W.is_stale(rec, 1000 + 3600) and W.is_stale(rec, 1000 + 3601)
    assert W.age_text(59 * 60) == "59 min ago" and W.age_text(60 * 60) == "1 h ago"
    assert W.age_text(48 * 3600) == "2 d ago" and W.age_text(47 * 3600) == "47 h ago"


# -- the module -----------------------------------------------------------------------------------


class Tick:
    def __init__(self, unit: str, fn: Any) -> None:
        self.unit, self.fn, self.live = unit, fn, True

    def cancel(self) -> None:
        self.live = False


class Ctx:
    def __init__(self, params: dict[str, Any]) -> None:
        self.use = SimpleNamespace(key="Weather@1", params=params)
        self.uses = {"Weather@1": self.use}
        self.sent: dict[str, Any] = {}
        self.ticks: list[Tick] = []
        self.said: list[tuple[str, str]] = []
        self.logged: list[str] = []
        self.log = SimpleNamespace(warning=self.logged.append)
        self.popups: list[tuple[str, dict[str, Any] | None]] = []
        self.open_popup = False
        self.later: list[Any] = []
        self.lock = threading.Lock()

    def send(self, key: str, value: Any, use: Any = None) -> None:
        self.sent[key] = value

    def on_tick(self, unit: str, fn: Any) -> Tick:
        tick = Tick(unit, fn)
        self.ticks.append(tick)
        return tick

    def call_soon(self, fn: Any) -> None:
        with self.lock:
            self.later.append(fn)

    def announce(self, text: str, *, politeness: str = "polite", use: Any = None) -> None:
        self.said.append((politeness, text))

    def is_popup_open(self, name: str) -> bool:
        return self.open_popup

    def popup(self, name: str, data: Any = None, use: Any = None) -> None:
        self.open_popup = not self.open_popup
        self.popups.append((name, data))

    def update_popup(self, name: str, data: Any) -> None:
        self.popups.append((name, data))

    def tick(self, unit: str) -> None:
        for t in [t for t in self.ticks if t.live and t.unit == unit]:
            t.fn()


class Rig:
    """A module with a scripted server: ``answers`` holds one dict or error per request."""

    def __init__(self, **params: Any) -> None:
        params.setdefault("Latitude", 52.52)
        params.setdefault("Longitude", 13.41)
        params.setdefault("Place", "Berlin")
        self.ctx = Ctx(params)
        self.now = 1_000_000.0
        self.requests: list[tuple[str, str, dict[str, str]]] = []
        self.answers: list[Any] = []
        self.gate: threading.Event | None = None
        self.m = W.WeatherMixin()
        self.m.ctx = self.ctx
        self.m.clock = lambda: self.now
        self.m.fetcher = self.fetch
        self.m.opener = lambda url: self.opened.append(url)
        self.opened: list[str] = []
        self.event = SimpleNamespace(use="Weather@1")

    def fetch(self, host: str, path: str, params: dict[str, str]) -> dict[str, Any]:
        self.requests.append((host, path, params))
        if self.gate is not None:
            self.gate.wait(5)
        answer = self.answers.pop(0) if self.answers else sample()
        if isinstance(answer, Exception):
            raise answer
        return answer  # type: ignore[no-any-return]

    def start(self) -> Rig:
        self.m.start()
        self.settle()
        return self

    def settle(self) -> None:
        """Wait for the worker threads, then run what they handed to the loop."""
        for _ in range(500):
            rec = next(iter(self.m.recs.values()), None)
            with self.ctx.lock:
                ready = bool(self.ctx.later)
            if ready or rec is None or not (rec.in_flight or self.m.live):
                break
            threading.Event().wait(0.01)
        with self.ctx.lock:
            later, self.ctx.later = self.ctx.later, []
        for fn in later:
            fn()

    def advance(self, seconds: float) -> None:
        self.now += seconds


def test_one_request_at_start_with_the_fixed_host_and_the_rounded_coordinates() -> None:
    rig = Rig().start()
    assert [(h, p) for h, p, _ in rig.requests] == [("api.open-meteo.com", "/v1/forecast")]
    assert rig.requests[0][2]["latitude"] == "52.52" and "Place" not in str(rig.requests[0][2])
    assert rig.ctx.sent["state"] == W.OK and rig.ctx.sent["text"] == f"18{W.NBSP}°C"
    assert rig.ctx.sent["name"] == "Weather, Berlin, 18 degrees Celsius, partly cloudy"
    assert (
        rig.ctx.sent["tooltip"].endswith(W.ATTRIBUTION)
        and rig.ctx.sent["glyph"] == "mdi:weather-partly-cloudy"
    )
    assert rig.ctx.said == []  # none on first load


def test_no_location_or_an_unknown_provider_sends_nothing() -> None:
    for params in ({"Latitude": None, "Longitude": None}, {"Provider": "OTHER"}):
        rig = Rig(**params).start()
        assert rig.requests == [] and rig.ctx.sent["state"] == W.NO_LOCATION
        assert not any(t.live for t in rig.ctx.ticks)  # no timer without a request to make
    rig = Rig(Latitude=None, Longitude=None).start()
    assert rig.ctx.sent["name"] == "Weather, no location set" and rig.ctx.sent["text"] == ""


def test_the_next_request_is_at_the_first_minute_tick_at_or_after_the_interval() -> None:
    rig = Rig(Refresh_Minutes=30).start()
    for _ in range(29):
        rig.advance(60)
        rig.ctx.tick("minute")
        rig.settle()
    assert len(rig.requests) == 1
    rig.advance(60)
    rig.ctx.tick("minute")
    rig.settle()
    assert len(rig.requests) == 2
    rig.advance(2 * 3600)  # a resume from suspend: one request at the next tick, not a burst
    rig.ctx.tick("minute")
    rig.settle()
    assert len(rig.requests) == 3


def test_a_failing_server_keeps_the_data_and_retries_at_1_2_4_8_then_every_interval() -> None:
    rig = Rig(Refresh_Minutes=30).start()
    rig.answers = [netfetch.FetchError(netfetch.NO_CONNECTION)] * 6 + [sample()]
    due: list[int] = []
    rig.advance(30 * 60)
    for _ in range(80):
        before = len(rig.requests)
        rig.ctx.tick("minute")
        rig.settle()
        if len(rig.requests) > before:
            due.append(int(rig.now - 1_000_000) // 60)
            if len(rig.requests) == 8:
                break
        rig.advance(60)
    gaps = [b - a for a, b in zip(due, due[1:], strict=False)]
    assert gaps == [1, 2, 4, 8, 30, 30, 30][: len(gaps)] and len(rig.requests) == 8
    assert (
        rig.ctx.sent["state"] == W.OK and rig.m.recs["Weather@1"].failures == 0
    )  # a success resets


def test_a_failure_marks_the_data_says_the_cause_once_and_a_press_says_the_result() -> None:
    rig = Rig().start()
    rig.answers = [netfetch.FetchError(netfetch.RATE_LIMITED)] * 3
    rig.advance(30 * 60)
    rig.ctx.tick("minute")
    rig.settle()
    assert rig.ctx.sent["state"] == W.FAILED and rig.ctx.sent["mark"] == "mdi:cloud-off-outline"
    assert rig.ctx.sent["text"] == f"18{W.NBSP}°C" and rig.ctx.sent["error"] == "RATE_LIMITED"
    assert rig.ctx.said == [("polite", "Could not update the weather")]
    rig.advance(60)
    rig.ctx.tick("minute")
    rig.settle()
    assert len(rig.ctx.said) == 1  # a later retry of the same run is silent
    rig.ctx.open_popup = True
    rig.advance(60)
    rig.m.do_refresh(rig.event)
    rig.settle()
    data = rig.ctx.popups[-1][1] or {}
    assert data["has_message"] and data["message"] == W.CAUSES["RATE_LIMITED"]
    assert data["detail"].startswith("Showing data from ") and data["has_data"]


def test_without_data_a_failure_is_the_region_error() -> None:
    rig = Rig()
    rig.answers = [netfetch.FetchError(netfetch.NO_CONNECTION)]
    rig.start()
    assert (
        rig.ctx.sent["glyph"] == "mdi:cloud-off-outline"
        and rig.ctx.sent["name"] == "Weather, Berlin, unavailable, no connection"
    )
    assert rig.ctx.sent["text"] == f"--{W.NBSP}°C"


def test_stale_after_more_than_twice_the_interval_and_announced_once() -> None:
    rig = Rig(Refresh_Minutes=30).start()
    rig.answers = [netfetch.FetchError(netfetch.HTTP)] * 50
    rig.advance(60 * 60)
    rig.ctx.tick("minute")
    rig.settle()
    assert rig.ctx.sent["state"] == W.FAILED  # (failed with data kept: the failure is the state)
    rec = rig.m.recs["Weather@1"]
    assert not W.is_stale(rec, rig.now)
    rig.advance(61)
    rig.ctx.tick("minute")
    rig.settle()
    assert W.is_stale(rec, rig.now)
    assert [t for _, t in rig.ctx.said].count("Weather data is out of date") == 1
    rig.advance(3600)
    rig.ctx.tick("minute")
    rig.settle()
    assert [t for _, t in rig.ctx.said].count("Weather data is out of date") == 1


def test_two_presses_three_seconds_apart_give_one_request_now_and_one_at_ten_seconds() -> None:
    rig = Rig().start()
    rig.advance(100)
    rig.m.do_refresh(rig.event)
    rig.settle()
    assert len(rig.requests) == 2
    rig.advance(3)
    rig.m.do_refresh(rig.event)
    rig.m.do_refresh(rig.event)  # a third press while one waits changes nothing
    assert len(rig.requests) == 2 and any(t.live and t.unit == "second" for t in rig.ctx.ticks)
    rig.advance(6)
    rig.ctx.tick("second")
    rig.settle()
    assert len(rig.requests) == 2
    rig.advance(1)
    rig.ctx.tick("second")
    rig.settle()
    assert len(rig.requests) == 3 and not any(t.live and t.unit == "second" for t in rig.ctx.ticks)


def test_a_press_while_one_is_in_flight_starts_no_second_and_the_loop_is_not_blocked() -> None:
    rig = Rig()
    rig.gate = threading.Event()
    rig.m.start()  # the fetch blocks on the gate: start() returns at once, on the loop thread
    rec = rig.m.recs["Weather@1"]
    assert rec.in_flight and rig.ctx.sent["busy"] is True
    rig.m.do_refresh(rig.event)
    rig.advance(60)
    rig.ctx.tick("minute")
    assert len(rig.requests) <= 1
    rig.gate.set()
    rig.settle()
    assert len(rig.requests) == 1 and rig.ctx.sent["busy"] is False


def test_the_condition_change_is_announced_but_a_temperature_change_alone_is_not() -> None:
    rig = Rig().start()
    warmer = sample(current={**sample()["current"], "temperature_2m": 25})
    rainy = sample(current={**sample()["current"], "weather_code": 61})
    rig.answers = [warmer, rainy]
    for _ in range(2):
        rig.advance(30 * 60)
        rig.ctx.tick("minute")
        rig.settle()
    assert rig.ctx.said == [("polite", "Weather in Berlin: rain, 18 degrees Celsius")]


def test_a_press_on_refresh_says_updated_once() -> None:
    rig = Rig().start()
    rig.advance(100)
    rig.m.do_refresh(rig.event)
    rig.settle()
    assert rig.ctx.said == [("polite", "Weather updated")]


def test_opening_the_popup_sends_no_request_and_the_attribution_opens_the_provider_page() -> None:
    rig = Rig().start()
    rig.m.do_open(rig.event)
    assert len(rig.requests) == 1 and rig.ctx.popups[-1][0] == W.POPUP
    data = rig.ctx.popups[-1][1] or {}
    assert data["title"] == "Weather, Berlin" and data["attribution"] == W.ATTRIBUTION
    assert (
        data["current"]["temp"] == f"18{W.NBSP}°C"
        and len(data["hours"]) == 8
        and len(data["days"]) == 5
    )
    assert data["updated"].startswith("Updated ") and not data["stale"]
    rig.m.do_open_attribution(rig.event)
    assert rig.opened == ["https://open-meteo.com/"]


def test_a_stale_popup_has_the_relative_footer_and_the_info_mark() -> None:
    rig = Rig(Refresh_Minutes=30).start()
    rig.answers = [netfetch.FetchError(netfetch.HTTP)] * 3
    rig.advance(3 * 3600)
    rig.ctx.tick("minute")
    rig.settle()
    rig.m.do_open(rig.event)
    data = rig.ctx.popups[-1][1] or {}
    assert data["stale"] and data["updated"] == "Updated 3 h ago"


# -- on a real Bar --------------------------------------------------------------------------------


def test_the_button_and_its_popup_show_the_forecast_on_a_real_bar(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import time

    from tests.launcher_rig import Loop
    from tests.widgets_live import running

    loop = Loop()
    monkeypatch.setattr(netfetch, "fetch_json", lambda host, path, params: sample())
    with running(
        'Weather { Latitude: 52.52, Longitude: 13.41, Place: "Berlin" }', call_soon=loop.call_soon
    ) as w:
        deadline = time.monotonic() + 5
        key = next(u for u in w.uses if u.startswith("Weather@"))
        while time.monotonic() < deadline and w.store.values.get(key, {}).get("state") != W.OK:
            loop.drain()
            w.flush()
            w.advance(16)
            time.sleep(0.02)
        assert w.store.values[key]["text"] == f"18{W.NBSP}°C"
        (button,) = [n for k, n in w.view.nodes.items() if k.endswith("Open/Root")][:1]
        w.window.simulate("click", node=button)
        for _ in range(5):
            loop.drain()
            w.flush()
            w.advance(16)
        op = w.manager.popups.current
        assert op is not None and op.plan.popup.name == "Weather_Popup", w.log()[-1500:]
        texts = [str(n.get("text")) for n in op.view.nodes.values() if n.get("kind") == "text"]
        assert {"Berlin", "Next days"} <= set(texts) and any(
            t.startswith("Next hours") for t in texts
        ), texts
        w.host.stop_all()


def test_the_module_code_names_one_host_no_plain_http_and_no_position_lookup() -> None:
    import re
    from pathlib import Path

    for name in ("weather.py", "netfetch.py"):
        source = (Path(W.__file__).parent / name).read_text(encoding="utf-8")
        assert "http://" not in source and "geoclue" not in source.lower()
        assert not re.search(r"https?://(?!open-meteo\.com/|host/)", source), name
    assert W.PROVIDERS == {"OPEN_METEO": ("api.open-meteo.com", "/v1/forecast")}


# -- what the security review found ---------------------------------------------------------------


def test_numbers_a_server_should_not_send_are_missing_not_exceptions() -> None:
    assert W._number(10**400) is None and W._number(float("nan")) is None
    assert W._number(float("inf")) is None and W._number(True) is None
    assert W.whole(1e300) is None and W.temp_text(1e300, "METRIC") == f"--{W.NBSP}°C"
    odd = sample(current={**sample()["current"], "temperature_2m": 10**400})
    assert W.parse(odd, "METRIC", "", 0)["temp"] == f"--{W.NBSP}°C"
    assert W.settings_of({"Latitude": 1, "Longitude": 1, "Refresh_Minutes": 10**300}).refresh == (
        W.MAX_REFRESH
    )


def test_an_answer_the_parser_chokes_on_is_a_failure_and_never_leaves_the_use_in_flight(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def broken(*args: Any) -> Any:
        raise RuntimeError("a bug")

    monkeypatch.setattr(W, "parse", broken)
    rig = Rig().start()
    rec = rig.m.recs["Weather@1"]
    assert not rec.in_flight and rec.error == netfetch.BAD_DATA


def test_a_reload_that_changes_the_place_while_a_request_runs_waits_for_it_and_then_asks_once() -> (
    None
):
    rig = Rig()
    rig.gate = threading.Event()
    rig.m.start()
    assert len(rig.requests) <= 1
    rig.ctx.use.params["Latitude"] = 48.14  # the file changed: another place
    rig.m.reload()
    assert len(rig.m.live) == 1  # one thread for the use, whatever the reloads
    rig.gate.set()
    rig.settle()
    rig.settle()
    lats = [p["latitude"] for _, _, p in rig.requests]
    assert lats == ["52.52", "48.14"]  # the old one ended, then the new place was asked
    rec = rig.m.recs["Weather@1"]
    assert rec.forecast is not None and rec.settings.lat == 48.14 and not rec.in_flight


def test_the_answer_of_an_old_request_is_not_applied_to_the_new_settings() -> None:
    rig = Rig()
    rig.gate = threading.Event()
    rig.answers = [sample(current={**sample()["current"], "temperature_2m": 99})]
    rig.m.start()
    rig.ctx.use.params["Latitude"] = 48.14
    rig.m.reload()
    rig.gate.set()
    rig.settle()
    rig.settle()
    assert rig.m.recs["Weather@1"].forecast["temp"] != f"99{W.NBSP}°C"  # type: ignore[index]


def test_a_request_that_outlives_the_watchdog_is_a_failure_and_the_next_retry_can_start() -> None:
    rig = Rig()
    rig.gate = threading.Event()
    rig.m.start()
    rec = rig.m.recs["Weather@1"]
    assert rec.in_flight
    rig.advance(W.WATCHDOG + 1)
    rig.ctx.tick("minute")
    assert not rec.in_flight and rec.error == netfetch.NO_CONNECTION and not rig.m.live
    rig.gate.set()  # the stuck thread ends late: its answer is ignored
    threading.Event().wait(0.2)
    rig.settle()
    assert rec.error == netfetch.NO_CONNECTION and rec.forecast is None
    rig.gate = None
    rig.advance(120)
    rig.ctx.tick("minute")
    rig.settle()
    assert rec.forecast is not None and rec.error == ""
