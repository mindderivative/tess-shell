"""The Monitor: the pure rules (pointer, texts, status, announcements), the fetch against a local
server and a file, and the module on a headless Bar with the two recorded payloads of the homelab
(``tests/fixtures/monitor``). No test reaches a real network."""

from __future__ import annotations

import http.server
import json
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import pytest

from tess_shell.modules import jsonsource as J
from tests.launcher_rig import Loop
from tests.widgets_live import running

FIXTURES = Path(__file__).parent / "fixtures" / "monitor"
STATUS = json.loads((FIXTURES / "status.json").read_text())
FORGEJO = json.loads((FIXTURES / "forgejo.json").read_text())

# -- the pointer ---------------------------------------------------------------------------------


def test_a_pointer_reaches_a_number_a_boolean_a_string_and_a_list_item() -> None:
    assert J.pointer(STATUS, "/memory/used_percent") == STATUS["memory"]["used_percent"]
    assert J.pointer(STATUS, "/cpu/per_core_percent/2") == STATUS["cpu"]["per_core_percent"][2]
    assert J.pointer(FORGEJO, "/forgejo_up") is True
    assert J.pointer(FORGEJO, "/state") == FORGEJO["state"]
    assert J.pointer(FORGEJO, "/last_run/repo") == FORGEJO["last_run"]["repo"]
    assert J.pointer(FORGEJO, "") == FORGEJO


@pytest.mark.parametrize(
    "path", ["/nope", "/cpu/per_core_percent/999", "/state/x", "state", "/cpu/x/y"]
)
def test_a_pointer_that_leads_nowhere_is_no_value(path: str) -> None:
    assert J.missing(J.pointer(FORGEJO if "state" in path else STATUS, path))


def test_escapes_in_a_pointer() -> None:
    doc = {"a/b": {"~": 1}}
    assert J.pointer(doc, "/a~1b/~0") == 1


# -- the text ------------------------------------------------------------------------------------


def test_values_are_shown_as_their_kind_says() -> None:
    now = 1_000_000.0
    kw = {"true_text": "up", "false_text": "down"}
    assert J.show(62.4, "AUTO", now).text == "62.4"
    assert J.show(62.0, "AUTO", now).text == "62"
    assert J.show(62.46, "AUTO", now, decimals=2).text == "62.46"
    assert J.show(3_000_000_000, "AUTO", now, divisor=1e9).text == "3"
    assert J.show(True, "AUTO", now, **kw).text == "up"
    assert J.show(False, "AUTO", now, **kw).text == "down"
    assert J.show("idle", "AUTO", now).text == "idle"
    assert J.show(now - 125, "AGE", now).text == "2 min ago"
    assert J.show(90061, "DURATION", now).text == "1 d 1 h"
    for nothing in (None, [], {}, "", float("nan")):
        assert J.show(nothing, "AUTO", now) == J.Shown(J.DASH, False)


@pytest.mark.parametrize(
    ("seconds", "text"),
    [
        (0, "0 s ago"),
        (29, "20 s ago"),
        (59, "50 s ago"),
        (60, "1 min ago"),
        (3599, "59 min ago"),
        (3600, "1 h ago"),
        (86399, "23 h ago"),
        (86400, "1 d ago"),
    ],
)
def test_the_age_steps(seconds: float, text: str) -> None:
    assert J.age_text(seconds) == text


# -- the status ----------------------------------------------------------------------------------


def test_the_status_rules() -> None:
    assert J.status_of(False, None, 10.0, 30000) == J.OFFLINE  # never read
    assert J.status_of(False, 5.0, 10.0, 30000) == J.OFFLINE  # offline wins over stale
    assert J.status_of(True, 10.0, 39.0, 30000) == J.OK
    assert J.status_of(True, 10.0, 41.0, 30000) == J.STALE
    assert J.status_of(True, 10.0, 99999.0, 0) == J.OK  # 0 is never stale


def derived(
    status: str, value: Any = 42.0, last_ok: float | None = 0.0, now: float = 120.0
) -> dict[str, Any]:
    return J.derive(
        label="CPU temperature",
        source="/t",
        unit="°C",
        shown=J.show(value, "AUTO", now),
        status=status,
        last_ok=last_ok,
        now=now,
    )


def test_the_texts_of_the_three_states() -> None:
    ok = derived(J.OK)
    assert (ok["value"], ok["name"], ok["reason"], ok["age"]) == (
        "42",
        "CPU temperature: 42 °C",
        "",
        "",
    )
    stale = derived(J.STALE)
    assert (stale["value"], stale["name"], stale["reason"], stale["age"]) == (
        "42",
        "CPU temperature: 42 °C, stale",
        "Last value 2 min ago",
        "2 min ago",
    )
    off = derived(J.OFFLINE)
    assert (off["value"], off["unit"], off["name"], off["reason"]) == (
        J.DASH,
        "",
        "CPU temperature: no value, offline",
        "No data from CPU temperature for 2 min",
    )
    never = derived(J.OFFLINE, last_ok=None)
    assert never["reason"] == "No data from CPU temperature yet"
    empty = derived(J.OK, value=None)
    assert (empty["value"], empty["name"]) == (J.DASH, "CPU temperature: no value")


def test_the_tooltip_text_says_value_status_last_read_and_where_from() -> None:
    def tip(status: str, last_ok: float | None, host: str = "box.lan:9100") -> str:
        got = J.derive(
            label="CPU",
            source="/cpu",
            host=host,
            unit="%",
            shown=J.show(42.0, "AUTO", 120.0),
            status=status,
            last_ok=last_ok,
            now=120.0,
        )
        return str(got["tip"])

    assert tip(J.OK, 110.0) == "CPU: 42 %\nStatus: OK\nLast read 10 s ago\nSource: box.lan:9100"
    assert (
        tip(J.STALE, 0.0) == "CPU: 42 %\nStatus: Stale\nLast read 2 min ago\nSource: box.lan:9100"
    )
    assert tip(J.OFFLINE, None, "") == "CPU: no value\nStatus: Offline\nNot read yet"


def test_the_source_of_a_tooltip_is_a_host_or_a_file_name_never_a_path() -> None:
    assert J.source_host("http://u:pw@192.168.4.202:9100/status.json?k=1") == "192.168.4.202:9100"
    assert J.source_host("https://example.org/a/b.json") == "example.org"
    assert J.source_host("/home/me/private/status.json") == "status.json"


def test_a_field_without_a_label_is_named_by_its_path() -> None:
    got = J.derive(
        label="",
        source="/cpu/percent",
        unit="%",
        shown=J.show(5, "AUTO", 0),
        status=J.OK,
        last_ok=0.0,
        now=0.0,
    )
    assert got["name"] == "/cpu/percent: 5 %" and got["has_label"] is False


# -- the announcements ---------------------------------------------------------------------------


def test_offline_and_back_are_said_once_and_rate_limited() -> None:
    a = J.Announcer()
    say = a.update
    assert say(J.OK, True, "CPU", 0) is None  # the first status is no change
    assert say(J.OFFLINE, False, "CPU", 1) == "Monitor CPU offline"
    assert say(J.OFFLINE, False, "CPU", 2) is None  # no change
    assert say(J.OK, True, "CPU", 10) == "Monitor CPU back"
    assert (
        say(J.OFFLINE, False, "CPU", 20) is None
    )  # an offline within 60 s of the last one: not said
    assert say(J.OK, True, "CPU", 30) is None  # and its back is not said
    assert say(J.OFFLINE, False, "CPU", 100) == "Monitor CPU offline"
    assert say(J.STALE, True, "CPU", 101) is None  # stale begins or ends: nothing


def test_a_field_that_never_showed_a_value_says_nothing() -> None:
    a = J.Announcer()
    assert a.update(J.OFFLINE, False, "X", 0) is None
    assert a.update(J.OK, True, "X", 5) is None  # the offline was never said, so no "back"
    assert a.update(J.OFFLINE, False, "X", 100) == "Monitor X offline"


def test_stale_to_offline_counts_as_entry_to_offline() -> None:
    a = J.Announcer()
    a.update(J.OK, True, "X", 0)
    a.update(J.STALE, True, "X", 10)
    assert a.update(J.OFFLINE, False, "X", 20) == "Monitor X offline"


# -- the fetch -----------------------------------------------------------------------------------


@contextmanager
def server(routes: dict[str, tuple[int, bytes, dict[str, str]]]) -> Iterator[str]:
    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            status, body, headers = routes.get(self.path, (404, b"", {}))
            self.send_response(status)
            for k, v in headers.items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_: Any) -> None:
            pass

    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{httpd.server_address[1]}"
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_the_fetch_reads_http_and_files_and_refuses_the_rest(tmp_path: Path) -> None:
    body = json.dumps(FORGEJO).encode()
    js = {"Content-Type": "application/json"}
    routes = {
        "/ok": (200, body, js),
        "/bad": (200, b"<html>", js),
        "/text": (200, body, {"Content-Type": "text/html"}),
        "/none": (200, body, {}),
        "/big": (200, b"[" + b"1," * 200_000 + b"1]", js),
        "/moved": (302, b"", {"Location": "/ok"}),
    }
    with server(routes) as base:
        assert J.fetch(base + "/ok") == FORGEJO
        for path, why in (
            ("/bad", "not JSON"),
            ("/text", "not usable JSON"),
            ("/none", "not usable JSON"),
            ("/big", "size limit"),
            ("/nope", "HTTP error"),
            ("/moved", "HTTP error"),
        ):
            with pytest.raises(J.SourceError, match=why):
                J.fetch(base + path)
    with pytest.raises(J.SourceError):
        J.fetch("http://127.0.0.1:1/x", timeout=0.5)  # nothing listens
    f = tmp_path / "s.json"
    f.write_text(json.dumps(STATUS))
    assert J.fetch(str(f))["host"] == STATUS["host"]
    with pytest.raises(J.SourceError):
        J.fetch(str(tmp_path / "missing.json"))
    assert J.is_url("https://x/y") and not J.is_url("file:///etc/passwd") and not J.is_url("/a")


def test_plain_http_is_for_private_addresses_only_and_the_proxy_variables_are_not_used(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from tess_shell.modules import netfetch as N

    for host in ("127.0.0.1", "10.1.2.3", "192.168.4.202", "172.16.0.9", "169.254.1.1", "::1"):
        assert N.private_host(host), host
    for host in ("8.8.8.8", "93.184.216.34", "2001:4860:4860::8888"):
        assert not N.private_host(host), host
    with monkeypatch.context() as patch:  # the lookup only: a connect needs the real one
        patch.setattr(N.socket, "getaddrinfo", lambda *a, **k: [(0, 0, 0, "", ("10.0.0.5", 0))])
        assert N.private_host("status.home.arpa")
        patch.setattr(N.socket, "getaddrinfo", lambda *a, **k: [(0, 0, 0, "", ("1.1.1.1", 0))])
        assert not N.private_host("example.org")  # a name that points outside is not private
    with pytest.raises(J.SourceError, match="private addresses only"):
        J.fetch("http://8.8.8.8/status.json")
    monkeypatch.setenv("http_proxy", "http://127.0.0.1:9")
    monkeypatch.setenv("https_proxy", "http://127.0.0.1:9")
    with server({"/ok": (200, b"{}", {"Content-Type": "application/json"})}) as base:
        assert J.fetch(base + "/ok") == {}  # straight to the host, whatever the environment says


# -- the module ----------------------------------------------------------------------------------

LOOP = Loop()


def field(params: str, extra: str = "") -> Any:
    return running(f"Monitor {{ {params} }} {extra}", call_soon=LOOP.call_soon)


def keys(w: Any) -> list[str]:
    return [u for u in w.uses if u.startswith("Monitor@")]


def values(w: Any, index: int = 0) -> dict[str, Any]:
    return dict(w.store.values.get(keys(w)[index], {}))


def wait(w: Any, predicate: Any, seconds: float = 6.0) -> bool:
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        LOOP.drain()
        w.flush()
        w.advance(16)
        if predicate():
            return True
        time.sleep(0.01)
    return False


def test_a_field_reads_a_number_from_a_file_and_follows_it(tmp_path: Path) -> None:
    f = tmp_path / "s.json"
    f.write_text(json.dumps(STATUS))
    with field(
        f'Source: "{f}", Source_Path: "/memory/used_percent", Label: "Memory", Unit: "%", '
        "Interval: 1"
    ) as w:
        assert wait(w, lambda: values(w).get("status") == "OK"), values(w)
        v = values(w)
        assert v["value"] == str(round(STATUS["memory"]["used_percent"], 1)).rstrip("0").rstrip(".")
        assert v["name"].startswith("Memory: ") and v["reason"] == ""
        assert w.of_use("Monitor", "Box_Ok").get("visible") is True
        assert w.of_use("Monitor", "Box_Info").get("visible") is False
        assert w.of_use("Monitor", "Root").get("role") == "group"
        f.write_text(json.dumps({**STATUS, "memory": {**STATUS["memory"], "used_percent": 50.0}}))
        assert wait(w, lambda: values(w).get("value") == "50"), values(w)
        w.host.stop_all()


def test_a_source_that_is_gone_is_offline_with_a_dash_and_a_reason(tmp_path: Path) -> None:
    f = tmp_path / "s.json"
    f.write_text(json.dumps(FORGEJO))
    with field(f'Source: "{f}", Source_Path: "/queue_length", Label: "Queue", Interval: 1') as w:
        assert wait(w, lambda: values(w).get("status") == "OK")
        f.unlink()
        assert wait(w, lambda: values(w).get("status") == "OFFLINE"), values(w)
        v = values(w)
        assert (v["value"], v["name"]) == (J.DASH, "Queue: no value, offline")
        assert v["reason"].startswith("No data from Queue for ")
        assert w.of_use("Monitor", "Box_Info").get("visible") is True
        assert w.of_use("Monitor", "Value_Info").get("text") == J.DASH
        f.write_text(json.dumps(FORGEJO))
        assert wait(w, lambda: values(w).get("status") == "OK"), values(w)  # the recovery
        w.host.stop_all()


def test_a_boolean_a_string_and_a_timestamp_of_the_forgejo_payload(tmp_path: Path) -> None:
    payload = {**FORGEJO, "generated_at": int(time.time()) - 125}
    f = tmp_path / "f.json"
    f.write_text(json.dumps(payload))
    calls = "\n".join(
        [
            f'Monitor {{ Source: "{f}", Source_Path: "/forgejo_up", True_Text: "up", '
            'False_Text: "down", Label: "Forgejo" }',
            f'Monitor {{ Source: "{f}", Source_Path: "/state", Label: "State" }}',
            f'Monitor {{ Source: "{f}", Source_Path: "/generated_at", Format: AGE, '
            'Label: "Updated" }',
            f'Monitor {{ Source: "{f}", Source_Path: "/last_run/state", Label: "Last CI" }}',
            f'Monitor {{ Source: "{f}", Source_Path: "/nope", Label: "Missing" }}',
        ]
    )
    with running(calls, call_soon=LOOP.call_soon) as w:
        assert wait(w, lambda: all(values(w, i).get("status") == "OK" for i in range(5)))
        got = [values(w, i)["value"] for i in range(5)]
        assert got[:4] == ["up", FORGEJO["state"], "2 min ago", FORGEJO["last_run"]["state"]]
        assert got[4] == J.DASH and values(w, 4)["name"] == "Missing: no value"  # OK but empty
        assert w.host.loaded["Monitor"].instance._pollers.keys() == {
            str(f)
        }  # one source, one poller
        w.host.stop_all()


@pytest.mark.parametrize(
    ("params", "word"),
    [
        ('Source: ""', "Source is empty"),
        ('Source: "/x", Source_Path: "cpu"', "JSON pointer"),
        ('Source: "/x", Format: "ROMAN"', "Format"),
        ('Source: "/x", Interval: 0.1', "Interval"),
        ('Source: "/x", Stale_After_Ms: -1', "Stale_After_Ms"),
    ],
)
def test_a_bad_field_is_reported_at_load(params: str, word: str) -> None:
    with field(params) as w:
        assert [f.message for f in w.problems if word in f.message], w.problems
        w.host.stop_all()


# -- check ---------------------------------------------------------------------------------------


def test_check_says_where_each_monitor_reads_from(tmp_path: Path) -> None:
    from tess_shell.config.settings import load_settings
    from tess_shell.monitor_sources import monitor_notes
    from tess_shell.scanner import scan
    from tests.shell_samples import BODY, write_example

    body = BODY.replace(
        'Text { Text: "14:05", Font_Size: 14, Foreground: "#ffffff" }',
        'Monitor { Source: "http://homelab.lan:9100/status.json", Source_Path: "/cpu/percent", '
        'Interval: 15 } Monitor { Source: "/var/lib/stats.json", Source_Path: "/up" }',
    )
    write_example(tmp_path, body)
    settings, _ = load_settings(tmp_path)
    assert settings is not None
    notes = monitor_notes(scan(settings, tmp_path).shells)
    assert [(n.severity, n.rule) for n in notes] == [("info", "monitor-source")] * 2
    assert "reads the URL http://homelab.lan:9100/status.json every 15 s" in notes[0].message
    assert "reads the file /var/lib/stats.json every 10 s" in notes[1].message
