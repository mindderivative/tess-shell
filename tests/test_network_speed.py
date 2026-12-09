# ruff: noqa: E501
"""The Network_Speed meter (System Monitor Modules): the parsing, the rates and the texts as
functions, and the module against a fake ``/proc/net/dev`` (nothing reads the real one)."""

from __future__ import annotations

import math
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from tess_shell.modules import meter as M
from tess_shell.modules import sampling as S

NET = """Inter-|   Receive                                                |  Transmit
 face |bytes    packets errs drop fifo frame compressed multicast|bytes    packets errs drop fifo colls carrier compressed
    lo: 1000 10 0 0 0 0 0 0 1000 10 0 0 0 0 0 0
enp1s0: 5000 50 0 0 0 0 0 0 2000 20 0 0 0 0 0 0
 wlp2s0: 700 7 0 0 0 0 0 0 300 3 0 0 0 0 0 0
docker0: 9 1 0 0 0 0 0 0 9 1 0 0 0 0 0 0
"""


def test_the_counters_are_read_by_interface() -> None:
    table = S.parse_net_dev(NET)
    assert table["enp1s0"] == (5000, 2000) and table["lo"] == (1000, 1000)
    assert set(table) == {"lo", "enp1s0", "wlp2s0", "docker0"}
    assert S.parse_net_dev("garbage\nmore\nbad line") == {}


def test_only_interfaces_with_a_device_behind_them_are_physical(tmp_path: Path) -> None:
    for name, real in (("enp1s0", True), ("wlp2s0", True), ("docker0", False), ("lo", False)):
        (tmp_path / name).mkdir()
        if real:
            (tmp_path / name / "device").mkdir()
    names = ["lo", "enp1s0", "wlp2s0", "docker0"]
    assert S.physical_interfaces(names, str(tmp_path)) == ["enp1s0", "wlp2s0"]
    assert S.physical_interfaces(["lo", "x"], str(tmp_path / "none")) == ["x"]  # none has a device


def test_a_speed_is_never_negative_and_a_counter_that_went_down_is_dropped() -> None:
    assert S.speed(1000, 3000, 2.0) == 1000.0 and S.speed(5, 5, 1.0) == 0.0
    assert S.speed(3000, 100, 2.0) is None and S.speed(1, 2, 0) is None


def test_the_unit_follows_the_speed() -> None:
    assert [S.human_speed(v) for v in (0, 850, 1500, 45_000, 1_234_567, 100_000_000)] == [
        "0 B/s", "850 B/s", "1.5 KB/s", "45 KB/s", "1.2 MB/s", "100 MB/s",
    ]  # fmt: skip


# -- the module -----------------------------------------------------------------------------------


def load() -> Any:
    from tess_shell.shipped.Network_Speed import Network_Speed_Module as N

    return N


class Ctx:
    def __init__(self) -> None:
        self.sent: dict[str, Any] = {}
        self.said: list[str] = []
        self.log = SimpleNamespace(warning=lambda *a: None, debug=lambda *a: None)

    def send(self, key: str, value: Any, use: Any = None) -> None:
        self.sent[key] = value

    def announce(self, text: str, **kw: Any) -> None:
        self.said.append(text)


def use(**params: Any) -> Any:
    return SimpleNamespace(key="Network_Speed@1", params=params)


def meter(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, **params: Any) -> tuple[Any, Any, Path]:
    N = load()
    net = tmp_path / "net_dev"
    net.write_text(NET)
    sys_net = tmp_path / "sys_net"
    for name in ("enp1s0", "wlp2s0"):
        (sys_net / name / "device").mkdir(parents=True)
    (sys_net / "docker0").mkdir()
    monkeypatch.setattr(N, "NET_DEV", net)
    monkeypatch.setattr(N, "SYS_NET", str(sys_net))
    module = N.Network_Speed()
    module.ctx = Ctx()
    return module, use(**params), net


def advance(net: Path, monkeypatch: pytest.MonkeyPatch, now: float, rx: int, tx: int) -> None:
    N = load()
    text = NET.replace("enp1s0: 5000 50 0 0 0 0 0 0 2000", f"enp1s0: {rx} 50 0 0 0 0 0 0 {tx}")
    net.write_text(text)
    monkeypatch.setattr(N.time, "monotonic", lambda: now)


def test_the_first_reading_has_no_value_then_the_speed_of_the_physical_interfaces(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    module, u, net = meter(tmp_path, monkeypatch)
    advance(net, monkeypatch, 100.0, 5000, 2000)
    assert module.read(u) is None  # a rate needs two reads
    advance(
        net, monkeypatch, 102.0, 9000, 2600
    )  # wlp2s0 and docker0 did not move; lo is not counted
    assert module.read(u) == 2000.0  # download: 4000 bytes in 2 s
    shown, said, exact = module.value_texts(u, 2000.0)
    assert shown == "2 KB/s" and said == "download 2 KB per second" and exact == shown


def test_direction_up_and_both_and_a_named_interface(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    module, u, net = meter(tmp_path, monkeypatch, Direction="BOTH")
    advance(net, monkeypatch, 10.0, 5000, 2000)
    module.read(u)
    advance(net, monkeypatch, 12.0, 9000, 2600)
    assert module.read(u) == 2000.0  # the larger fills the bar
    assert module.value_texts(u, 2000.0)[0] == "\u2193 2 KB/s \u2191 300 B/s"
    up = use(Direction="UP")
    module._before.pop(up.key, None)
    advance(net, monkeypatch, 20.0, 9000, 2600)
    module.read(up)
    advance(net, monkeypatch, 22.0, 9000, 4600)
    assert module.read(up) == 1000.0
    wlan = use(Interface="wlp2s0")
    advance(net, monkeypatch, 30.0, 0, 0)
    module.read(wlan)
    assert module._before[wlan.key][1:] == (700, 300)  # only that interface counts
    assert module.read(use(Interface="nope")) is None  # an interface that is not there


def test_a_counter_that_went_down_gives_no_value_and_the_next_read_starts_again(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    module, u, net = meter(tmp_path, monkeypatch)
    advance(net, monkeypatch, 1.0, 50_000, 9000)
    module.read(u)
    advance(net, monkeypatch, 3.0, 100, 9000)  # reset
    assert module.read(u) is None
    advance(net, monkeypatch, 5.0, 4100, 9000)
    assert module.read(u) == 2000.0


def test_there_is_no_level_unless_one_is_set_and_the_value_text_is_the_speed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    module, _, _ = meter(tmp_path, monkeypatch)
    off = module.range_of(use())
    assert off.warn == math.inf and off.critical == math.inf
    big = M.derive("Network", 900_000_000.0, "B/s", off, texts=("900 MB/s", "x", "900 MB/s"))
    assert big["level"] == M.OK and big["value_text"] == "900 MB/s" and big["warn_mark"] == -1
    set_ = module.range_of(use(Warn_At=10_000_000, Critical_At=50_000_000))
    assert M.level_of(20_000_000, set_.warn, set_.critical) == M.WARNING
    assert module.range_of(use(Max=0)).maximum == 100.0  # an invalid Max falls back, as the others


def test_the_direction_is_checked() -> None:
    N = load()
    module = N.Network_Speed()
    with pytest.raises(ValueError, match="DOWN, UP or BOTH"):
        module.validate_use(use(Direction="SIDEWAYS"))
    module.validate_use(use(Direction="BOTH"))
