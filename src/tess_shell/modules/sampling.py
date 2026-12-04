"""What the CPU, Memory and Disk meters read: ``/proc/stat``, ``/proc/meminfo`` and ``statvfs``.

Pure parsing and arithmetic, no thread and no state but the previous CPU snapshot a caller keeps.
Linux only (the shell is).
"""

from __future__ import annotations

import os
from dataclasses import dataclass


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
