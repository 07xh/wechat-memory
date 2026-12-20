"""Scheduled pythonw entry. Keep only local status events."""
import json
from pathlib import Path
import sys
import time
from scheduled import run


class ProcessSample:
    """Process-only local counters. No command lines, file names or user data."""
    def __init__(self):
        self.start = time.monotonic()
        self.cpu = time.process_time()

    def take(self):
        now, cpu = time.monotonic(), time.process_time()
        elapsed = max(now - self.start, 1e-6)
        used = cpu - self.cpu
        self.start, self.cpu = now, cpu
        out = dict(elapsedMs=round(elapsed * 1000), cpuMs=round(used * 1000, 2),
                   cpuOneCorePct=round(100 * used / elapsed, 3))
        if sys.platform == "win32":
            try:
                import ctypes as ct
                kernel = ct.WinDLL("kernel32")
                kernel.GetCurrentProcess.restype = ct.c_void_p
                handle = ct.c_void_p(kernel.GetCurrentProcess())

                class Memory(ct.Structure):
                    _fields_ = [("size", ct.c_uint32), ("faults", ct.c_uint32),
                                ("peak", ct.c_size_t), ("working", ct.c_size_t),
                                ("other", ct.c_size_t * 6)]

                mem = Memory()
                mem.size = ct.sizeof(mem)
                if ct.WinDLL("psapi").GetProcessMemoryInfo(handle, ct.byref(mem), mem.size):
                    out.update(workingSetBytes=mem.working, peakWorkingSetBytes=mem.peak)
                io = (ct.c_uint64 * 6)()
                if kernel.GetProcessIoCounters(handle, ct.byref(io)):
                    out.update(totalReadBytes=io[3], totalWrittenBytes=io[4])
            except (OSError, AttributeError, TypeError, ValueError, ct.ArgumentError):
                pass
        return out


def events_path(config):
    return config.with_suffix(config.suffix + ".events.jsonl")


def background(config):
    sample = ProcessSample()
    now = int(time.time())
    try:
        report, code = run(config, now)
    except Exception:
        report, code = {"status": "error"}, 1
    if report["status"] != "quiet":
        path = events_path(config)
        if path.is_symlink() or (path.exists() and path.stat().st_nlink != 1):
            return 1
        if path.exists() and path.stat().st_size > 128000:
            path.replace(path.with_suffix(".previous"))
        with path.open("a", encoding="utf8") as stream:
            stream.write(json.dumps(dict(report, ts=now, performance=sample.take())) + "\n")
    return code


if __name__ == "__main__":
    sys.exit(background(Path(sys.argv[1])))
