"""Scheduled pythonw entry. Keep only local status events."""
import json
from pathlib import Path
import sys
import time
from scheduled import run


def events_path(config):
    return config.with_suffix(config.suffix + ".events.jsonl")


def background(config):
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
            stream.write(json.dumps(dict(report, ts=now)) + "\n")
    return code


if __name__ == "__main__":
    sys.exit(background(Path(sys.argv[1])))
