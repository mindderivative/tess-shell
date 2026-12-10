"""What the CPU, Memory and Disk meters read: ``/proc/stat``, ``/proc/meminfo`` and ``statvfs``.

Pure parsing and arithmetic, no thread and no state but the previous CPU snapshot a caller keeps.
Linux only (the shell is).
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class CpuTimes:
    """The jiffies of one ``cpu`` line of ``/proc/stat``: ``busy`` and ``total`` (idle and iowait
    count as idle; guest time is already in user and nice)."""

    busy: int
    total: int


def parse_stat(text: str) -> tuple[CpuTimes, list[CpuTimes]]:
    """The total ``cpu`` line and the ``cpuN`` lines of ``/proc/stat``."""
    total: CpuTimes | None = None
    cores: list[CpuTimes] = []
    for line in text.splitlines():
        words = line.split()
        if not words or not words[0].startswith("cpu"):
            continue
        numbers = [int(w) for w in words[1:]]
        numbers += [0] * (8 - len(numbers))
        user, nice, system, idle, iowait, irq, softirq, steal = numbers[:8]
        idle_all = idle + iowait
        whole = user + nice + system + idle_all + irq + softirq + steal
        times = CpuTimes(whole - idle_all, whole)
        if words[0] == "cpu":
            total = times
        else:
            cores.append(times)
    if total is None:
        raise ValueError("no cpu line in /proc/stat")
    return total, cores


def cpu_percent(before: CpuTimes, now: CpuTimes) -> float | None:
    """The share of busy time between two snapshots, 0 to 100; ``None`` when no time passed."""
    span = now.total - before.total
    if span <= 0:
        return None
    return min(max(100.0 * (now.busy - before.busy) / span, 0.0), 100.0)


def parse_meminfo(text: str) -> dict[str, int]:
    """``/proc/meminfo`` as bytes by name (the file's kB are multiplied)."""
    out: dict[str, int] = {}
    for line in text.splitlines():
        name, _, rest = line.partition(":")
        words = rest.split()
        if not words:
            continue
        number = int(words[0])
        out[name.strip()] = number * 1024 if len(words) > 1 and words[1].lower() == "kb" else number
    return out


def memory_used(info: dict[str, int]) -> tuple[float, float]:
    """``(used, total)`` bytes: what ``MemAvailable`` says is not available (the kernel's own
    estimate of what a program could still get, as ``free`` shows it)."""
    total = info["MemTotal"]
    available = info.get("MemAvailable")
    if available is None:  # a kernel older than 3.14
        available = info.get("MemFree", 0) + info.get("Buffers", 0) + info.get("Cached", 0)
    return float(max(total - available, 0)), float(total)


def disk_used(path: str) -> tuple[float, float]:
    """``(used, total)`` bytes of the file system ``path`` is on, as ``df`` counts for a user
    (``f_bavail``: what a program that is not root can still write)."""
    st = os.statvfs(path)
    total = st.f_blocks * st.f_frsize
    free = st.f_bavail * st.f_frsize
    used = total - st.f_bfree * st.f_frsize
    if total + used - free <= 0:
        return 0.0, float(total)
    # df's "Use%": used / (used + available)
    return float(used), float(used + free)


def find_temperature(root: Path, sensor: str, channel: int) -> tuple[Path, str, str] | None:
    """The ``temp<channel>_input`` file of the hwmon chip named ``sensor`` under ``root``, with the
    chip's name and the channel's label (``""`` when it has none). The hwmon number changes between
    boots, so a chip is found by its ``name`` file. ``sensor`` empty: ``k10temp``, then
    ``coretemp``, then the first chip that has the channel."""
    chips: list[tuple[str, Path]] = []
    try:
        for chip in sorted(root.glob("hwmon*")):
            try:
                chips.append(((chip / "name").read_text(encoding="ascii").strip(), chip))
            except OSError:
                continue
    except OSError:
        return None
    order = [sensor] if sensor else ["k10temp", "coretemp"]
    candidates = [c for want in order for c in chips if c[0] == want]
    if not sensor:
        candidates += chips
    for name, chip in candidates:
        path = chip / f"temp{channel}_input"
        if path.is_file():
            try:
                label = (chip / f"temp{channel}_label").read_text(encoding="utf-8").strip()
            except OSError:
                label = ""
            return path, name, label
    return None


def find_gpu_busy(root: Path, card: str) -> Path | None:
    """The ``gpu_busy_percent`` file (AMD) of the card named ``card`` (``card1``), or of the first
    card that has one when ``card`` is empty, under ``root`` (``/sys/class/drm``)."""
    try:
        cards = sorted(p for p in root.glob("card[0-9]*") if p.name.isalnum())
    except OSError:
        return None
    for path in cards:
        if card and path.name != card:
            continue
        busy = path / "device" / "gpu_busy_percent"
        if busy.is_file():
            return busy
    return None


def celsius(milli: str) -> float:
    """The text of a ``temp*_input`` file (millidegrees Celsius) as degrees."""
    return int(milli.strip()) / 1000.0


def to_fahrenheit(degrees: float) -> float:
    return degrees * 9 / 5 + 32


def parse_net_dev(text: str) -> dict[str, tuple[int, int]]:
    """``/proc/net/dev``: by interface the bytes received and sent so far."""
    out: dict[str, tuple[int, int]] = {}
    for line in text.splitlines()[2:]:
        name, _, rest = line.partition(":")
        words = rest.split()
        if not rest or len(words) < 9:
            continue
        try:
            out[name.strip()] = (int(words[0]), int(words[8]))
        except ValueError:
            continue
    return out


def physical_interfaces(names: list[str], sys_net: str = "/sys/class/net") -> list[str]:
    """The interfaces that have a device behind them (not ``lo``, bridges, tunnels or other
    virtual ones); when none does, every interface but ``lo``."""
    real = [n for n in names if n != "lo" and os.path.exists(os.path.join(sys_net, n, "device"))]
    return real or [n for n in names if n != "lo"]


def speed(before: int, now: int, seconds: float) -> float | None:
    """Bytes a second between two counter readings; ``None`` when the counter went down (it wrapped
    or the interface was reset) or no time passed: such a sample is dropped, never negative."""
    if now < before or seconds <= 0:
        return None
    return (now - before) / seconds


def human_speed(value: float) -> str:
    """``0 B/s``, ``850 B/s``, ``1.2 MB/s``, ``45 MB/s``: decimal units, one decimal below 10."""
    return human_bytes(value).replace(" kB", " KB") + "/s"


def human_bytes(value: float) -> str:
    """``512 GB``, ``31.2 GB``, ``4 MB``: decimal units, one decimal below 10."""
    units = ("B", "kB", "MB", "GB", "TB", "PB")
    number = float(value)
    for unit in units:
        if number < 1000 or unit == units[-1]:
            text = f"{number:.1f}" if number < 10 and unit != "B" else f"{number:.0f}"
            if text.endswith(".0"):
                text = text[:-2]
            return f"{text} {unit}"
        number /= 1000
    raise AssertionError("unreachable")
