"""One JSON request to a fixed host, under the rules every network module of the shell follows
(Security Model > Network Modules): HTTPS only, a host the module's code names (never a URL from a
param or a response), no redirect, a 10 second limit for the whole request, a 256 KB limit on the
body, JSON only, standard library only. It blocks, so a module calls it from a worker thread.

The proxy variables of the environment (``https_proxy``) are NOT used: ``http.client`` ignores
them, so the request goes straight to the host (a shell behind a proxy sees no weather rather than
a request through a path the user did not choose here).

A failure is a :class:`FetchError` whose ``kind`` is what the module shows: ``NO_CONNECTION``,
``RATE_LIMITED``, ``HTTP`` or ``BAD_DATA``. The text of an error never holds the body."""

from __future__ import annotations

import http.client
import ipaddress
import json
import socket
import threading
import time
from collections.abc import Callable, Mapping
from typing import Any
from urllib.parse import urlencode, urlsplit

TIMEOUT = 10.0  # seconds for the whole request
MAX_BYTES = 256 * 1024
CHUNK = 16 * 1024
NO_CONNECTION, RATE_LIMITED, HTTP, BAD_DATA = "NO_CONNECTION", "RATE_LIMITED", "HTTP", "BAD_DATA"

Connect = Callable[..., Any]  # ``HTTPSConnection(host, timeout=...)`` and what a test puts there
WATCH_STEP = 0.2  # seconds between two looks of the deadline watch


def _watch(
    conn: Any,
    deadline: float,
    clock: Callable[[], float],
    done: threading.Event,
    held: list[Any],
) -> None:
    """The hard end of a request: ``http.client`` limits each socket operation, not the whole
    request, so a server that sends a byte every few seconds would hold it for ever. Once the
    deadline has passed the socket is shut down, which wakes a blocked read in the worker."""
    if done.wait(max(deadline - clock(), 0.0)):  # asleep until the deadline, not a poll
        return
    while True:
        # the connection lets go of its socket once the response is there (``will_close``): the
        # list holds it from the moment the request has been sent
        sock = held[0] if held else getattr(conn, "sock", None)
        if sock is not None:
            try:
                sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
        if done.wait(WATCH_STEP):  # the socket may not exist yet (a slow connect): look again
            return


class FetchError(Exception):
    def __init__(self, kind: str, detail: str = "") -> None:
        super().__init__(f"{kind}: {detail}" if detail else kind)
        self.kind = kind


def fetch_json(
    host: str,
    path: str,
    params: Mapping[str, str],
    *,
    connect: Connect = http.client.HTTPSConnection,
    timeout: float = TIMEOUT,
    limit: int = MAX_BYTES,
    clock: Callable[[], float] = time.monotonic,
) -> dict[str, Any]:
    """GET ``https://host/path?params`` and return the JSON object. Certificates are checked (the
    default context of ``HTTPSConnection``)."""
    data = _get(connect, host, f"{path}?{urlencode(params)}", timeout, limit, clock)
    if not isinstance(data, dict):
        raise FetchError(BAD_DATA, "not a JSON object")
    return data


def _is_json_type(kind: str) -> bool:
    return kind in ("application/json", "text/json") or kind.endswith("+json")


def _get(
    connect: Connect,
    host: str,
    target: str,
    timeout: float,
    limit: int,
    clock: Callable[[], float],
) -> Any:
    deadline = clock() + timeout
    done = threading.Event()
    held: list[Any] = []
    try:
        conn = connect(host, timeout=timeout)
        threading.Thread(
            target=_watch,
            args=(conn, deadline, clock, done, held),
            name="fetch-deadline",
            daemon=True,
        ).start()
        try:
            conn.request(
                "GET",
                target,
                headers={"Accept": "application/json", "User-Agent": "tesserae-shell"},
            )
            if getattr(conn, "sock", None) is not None:
                held.append(conn.sock)
            response = conn.getresponse()
            if clock() > deadline:  # cut by the watch: the headers are not complete
                raise FetchError(NO_CONNECTION, "timeout")
            status = int(response.status)
            if status == 429:
                raise FetchError(RATE_LIMITED, "status 429")
            if status != 200:  # a redirect is not followed: it is an error like any other
                raise FetchError(HTTP, f"status {status}")
            kind = str(response.getheader("Content-Type") or "").split(";")[0].strip().lower()
            if not _is_json_type(kind):
                raise FetchError(BAD_DATA, f"content type {kind or 'missing'}")
            body = bytearray()
            while len(body) <= limit:
                if clock() > deadline:
                    raise FetchError(NO_CONNECTION, "timeout")
                chunk = response.read(min(CHUNK, limit + 1 - len(body)))
                if not chunk:
                    break
                body.extend(chunk)
            if clock() > deadline:  # the watch shut the socket: what was read is not the answer
                raise FetchError(NO_CONNECTION, "timeout")
        finally:
            done.set()
            conn.close()
    except FetchError:
        raise
    except (OSError, http.client.HTTPException) as exc:  # no route, refused, TLS, timeout
        raise FetchError(NO_CONNECTION, type(exc).__name__) from None
    if len(body) > limit:
        raise FetchError(BAD_DATA, "the body is over the size limit")
    try:
        data = json.loads(bytes(body))
    except ValueError, RecursionError:  # not JSON, or nested so deep that it cannot be read
        raise FetchError(BAD_DATA, "not JSON") from None
    return data


def private_host(host: str) -> bool:
    """Is every address ``host`` names loopback, private or link-local? A name is looked up (this
    blocks: call it from a worker thread); a name that does not resolve is not private."""
    try:
        found = {ipaddress.ip_address(host)}
    except ValueError:
        try:
            infos = socket.getaddrinfo(host, None)
        except OSError:
            return False
        try:
            found = {ipaddress.ip_address(str(i[4][0]).split("%")[0]) for i in infos}
        except ValueError:
            return False
    return bool(found) and all(a.is_loopback or a.is_private or a.is_link_local for a in found)


def fetch_url(
    url: str,
    *,
    timeout: float = TIMEOUT,
    limit: int = MAX_BYTES,
    clock: Callable[[], float] = time.monotonic,
) -> Any:
    """The JSON document at ``url`` that the USER wrote (a Monitor source), under the same rules:
    no redirect, the deadline for the whole request, the size cap, a JSON content type, no proxy
    variables. ``https`` for any host; plain ``http`` only for a loopback, private or link-local
    address (a status endpoint on the machine or the LAN). Any JSON value is returned. Raises
    :class:`FetchError`; blocks, so call it from a worker thread."""
    parts = urlsplit(url)
    scheme = parts.scheme.lower()
    host = parts.hostname or ""
    if scheme not in ("http", "https") or not host:
        raise FetchError(HTTP, "only http and https addresses")
    if scheme == "http" and not private_host(host):
        raise FetchError(HTTP, "http is for private addresses only: use https")
    port = parts.port
    cls = http.client.HTTPSConnection if scheme == "https" else http.client.HTTPConnection

    def connect(_host: str, timeout: float) -> Any:
        return cls(host, port, timeout=timeout)

    target = (parts.path or "/") + (f"?{parts.query}" if parts.query else "")
    return _get(connect, host, target, timeout, limit, clock)
