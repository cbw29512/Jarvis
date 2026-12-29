"""Independent best-effort capacity reporting. Missing measurements fail closed."""
import ctypes
import logging
import platform
import shutil
import subprocess
from pathlib import Path

LOG = logging.getLogger(__name__)


def free_ram_mib():
    try:
        if platform.system() == "Linux":
            for line in Path("/proc/meminfo").read_text().splitlines():
                if line.startswith("MemAvailable:"):
                    return int(line.split()[1]) // 1024
        if platform.system() == "Windows":
            class Memory(ctypes.Structure):
                _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [
                    (n, ctypes.c_ulonglong) for n in
                    ("total", "available", "page_total", "page_avail", "virtual_total",
                     "virtual_avail", "extended")]
            value = Memory()
            value.length = ctypes.sizeof(value)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(value)):
                return value.available // 1048576
        # No invented macOS available-memory metric. Require real gate evidence.
    except Exception as exc:
        LOG.warning("RAM probe failed: %s", type(exc).__name__)
    return None


def free_gpu_mib():
    try:
        binary = shutil.which("nvidia-smi")
        if binary:
            result = subprocess.run([binary, "--query-gpu=memory.free", "--format=csv,noheader,nounits"],
                                    check=True, capture_output=True, text=True, timeout=3)
            rows = result.stdout.splitlines()
            if len(rows) == 1:
                return int(rows[0].strip())
    except Exception as exc:
        LOG.warning("GPU probe failed: %s", type(exc).__name__)
    return None


def probe(gpu=False):
    return {"available": True, "ram_free_mib": free_ram_mib(),
            "gpu_free_mib": free_gpu_mib() if gpu else None}
