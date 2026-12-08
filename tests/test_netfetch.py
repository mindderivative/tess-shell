"""The request every network module makes (Security Model > Network Modules): one JSON object from
a fixed host, no redirect, a size cap, a time limit. A local server stands in for the host (the
tests never leave the machine); the connection class is the one seam."""

from __future__ import annotations

import http.client
import http.server
import threading
import time
from collections.abc import Callable, Iterator
from typing import Any

import pytest

from tess_shell.modules import netfetch as N


class Handler(http.server.BaseHTTPRequestHandler):
    reply: Callable[[Handler], None]
    seen: list[str] = []

    def do_GET(self) -> None:
        Handler.seen.append(self.path)
        Handler.reply(self)

    def log_message(self, *args: Any) -> None:
        pass


def send(h: Handler, status: int, body: bytes, kind: str = "application/json") -> None:
    h.send_response(status)
    h.send_header("Content-Type", kind)
    h.send_header("Content-Length", str(len(body)))
    h.end_headers()
    h.wfile.write(body)


@pytest.fixture
def server() -> Iterator[http.server.ThreadingHTTPServer]:
    Handler.seen = []
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        yield httpd
    finally:
        httpd.shutdown()
        httpd.server_close()


def get(server: Any, **kw: Any) -> dict[str, Any]:
    port = server.server_address[1]

    def connect(host: str, timeout: float) -> http.client.HTTPConnection:
        return http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)

    return N.fetch_json(
        "api.example.test", "/v1/x", {"a": "1", "b": "two words"}, connect=connect, **kw
    )


def kind_of(server: Any, **kw: Any) -> str:
    with pytest.raises(N.FetchError) as info:
        get(server, **kw)
    return info.value.kind


def test_a_json_object_is_returned_and_the_query_is_encoded(server: Any) -> None:
    Handler.reply = lambda h: send(h, 200, b'{"ok": [1, 2]}')
    assert get(server) == {"ok": [1, 2]}
    assert Handler.seen == ["/v1/x?a=1&b=two+words"]


def test_a_redirect_is_an_error_not_followed(server: Any) -> None:
    def reply(h: Handler) -> None:
        h.send_response(302)
        h.send_header("Location", "http://elsewhere.invalid/")
        h.send_header("Content-Length", "0")
        h.end_headers()

    Handler.reply = reply
    assert kind_of(server) == N.HTTP
    assert Handler.seen == ["/v1/x?a=1&b=two+words"]  # one request: nothing followed


def test_the_statuses_have_their_kinds(server: Any) -> None:
    Handler.reply = lambda h: send(h, 429, b"{}")
    assert kind_of(server) == N.RATE_LIMITED
    Handler.reply = lambda h: send(h, 400, b'{"error": true, "reason": "bad"}')
    assert kind_of(server) == N.HTTP


def test_a_body_over_the_cap_a_wrong_type_and_not_json_are_bad_data(server: Any) -> None:
    Handler.reply = lambda h: send(h, 200, b'{"a": "' + b"x" * 300 + b'"}')
    assert kind_of(server, limit=200) == N.BAD_DATA
    assert get(server, limit=400)["a"] == "x" * 300  # just under the cap is fine
    Handler.reply = lambda h: send(h, 200, b"<html></html>", "text/html")
    assert kind_of(server) == N.BAD_DATA
    Handler.reply = lambda h: send(h, 200, b"not json")
    assert kind_of(server) == N.BAD_DATA
    Handler.reply = lambda h: send(h, 200, b"[1, 2]")
    assert kind_of(server) == N.BAD_DATA


def test_no_answer_in_time_and_a_refused_connection_are_no_connection(server: Any) -> None:
    gate = threading.Event()

    def slow(h: Handler) -> None:
        gate.wait(5)

    Handler.reply = slow
    started = time.monotonic()
    assert kind_of(server, timeout=0.3) == N.NO_CONNECTION
    assert time.monotonic() - started < 3
    gate.set()
    port = server.server_address[1]
    server.shutdown()
    server.server_close()

    def refused(host: str, timeout: float) -> http.client.HTTPConnection:
        return http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)

    with pytest.raises(N.FetchError) as info:
        N.fetch_json("api.example.test", "/v1/x", {}, connect=refused)
    assert info.value.kind == N.NO_CONNECTION


def test_the_default_connection_is_https_with_the_default_context() -> None:
    assert N.fetch_json.__kwdefaults__["connect"] is http.client.HTTPSConnection


def test_a_server_that_trickles_bytes_is_cut_at_the_deadline_not_at_each_read(server: Any) -> None:
    """``http.client`` limits each socket read; the whole request must still end at the deadline,
    whether the bytes that trickle are the headers or the body."""

    def headers(h: Handler) -> None:
        h.wfile.write(b"HTTP/1.1 200 OK\r\n")
        for _ in range(40):
            h.wfile.write(b"X-A: b\r\n")
            h.wfile.flush()
            time.sleep(0.15)

    Handler.reply = headers
    started = time.monotonic()
    assert kind_of(server, timeout=0.6) == N.NO_CONNECTION
    assert time.monotonic() - started < 2.5

    def body(h: Handler) -> None:
        h.send_response(200)
        h.send_header("Content-Type", "application/json")
        h.send_header("Content-Length", "1000")
        h.end_headers()
        for _ in range(40):
            h.wfile.write(b" ")
            h.wfile.flush()
            time.sleep(0.15)

    Handler.reply = body
    started = time.monotonic()
    assert kind_of(server, timeout=0.6) == N.NO_CONNECTION
    assert time.monotonic() - started < 2.5


def test_a_deeply_nested_body_is_bad_data_not_an_exception(server: Any) -> None:
    Handler.reply = lambda h: send(h, 200, b"[" * 200_000)
    assert kind_of(server) == N.BAD_DATA
