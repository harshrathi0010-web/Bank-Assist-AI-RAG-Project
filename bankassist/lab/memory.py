"""Best-effort host memory sampling for the sequential training benchmark."""

import sys
from pathlib import Path
from threading import Event, Thread
from typing import NamedTuple

# Conservative experiment settings for a CPU laptop. Never reserve RAM or alter OS settings.
START_MIB = 3072
RESERVE_MIB = 768


class Memory(NamedTuple):
    total: int
    available: int


def _windows() -> Memory:
    import ctypes

    class Status(ctypes.Structure):
        # MEMORYSTATUSEX has two DWORDs followed by seven DWORDLONGs.
        _fields_ = [
            ("length", ctypes.c_uint32),
            ("load", ctypes.c_uint32),
            ("total", ctypes.c_uint64),
            ("available", ctypes.c_uint64),
            ("other", ctypes.c_uint64 * 5),
        ]

    status = Status()
    status.length = ctypes.sizeof(status)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
        raise OSError("Memory sample unavailable")
    return Memory(status.total // 2**20, status.available // 2**20)


def read() -> Memory | None:
    """Physical memory in MiB for the whole machine, including unrelated applications."""
    try:
        if sys.platform == "win32":
            sample = _windows()
        elif sys.platform.startswith("linux"):
            values = {}
            for line in Path("/proc/meminfo").read_text(encoding="ascii").splitlines():
                if line.startswith(("MemTotal:", "MemAvailable:")):
                    name, size, unit = line.split()
                    if unit != "kB":
                        return None
                    values[name] = int(size) // 1024
            sample = Memory(values["MemTotal:"], values["MemAvailable:"])
        else:
            return None
        if sample.total > 0 and 0 <= sample.available <= sample.total:
            return sample
    except (OSError, ValueError, KeyError, AttributeError):
        pass
    return None


class Monitor:
    """Sample the host during a pass. A short spike between samples can be missed."""

    def __init__(self):
        self.start = None
        self.low = None
        self.count = 0
        self.stopped = Event()
        self.worker = Thread(target=self._poll, daemon=True)

    def _sample(self):
        sample = read()
        if sample is not None:
            if self.count == 0:
                self.start = sample.available
            self.count += 1
            if self.low is None or sample.available < self.low.available:
                self.low = sample

    def _poll(self):
        while not self.stopped.wait(0.25):
            self._sample()

    def __enter__(self):
        self._sample()
        self.worker.start()
        return self

    def __exit__(self, *_):
        self.stopped.set()
        self.worker.join()
        self._sample()

    def summary(self):
        return {
            "samples": self.count,
            "start_available_mib": self.start,
            "min_available_mib": self.low.available if self.low else None,
            "peak_used_mib": self.low.total - self.low.available if self.low else None,
        }
