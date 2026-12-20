"""Serve the local allowlist while the installed release is current."""

import json
from pathlib import Path
import sys
import time

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import cloud_link
from dispatch import payload
from background import ProcessSample


def run(root, config):
    folder = Path(__file__).resolve().parent
    delay = 6
    last = None
    stamp = 0
    sample = ProcessSample()
    while payload(root) == folder:
        state = "paused"
        try:
            scope = cloud_link.scope(config)
            key = cloud_link.token(config) if scope else None
            if scope and key:
                result = cloud_link.poll_once(
                    cloud_link.BASE,
                    key,
                    scope,
                    timeout=10,
                    active=lambda: (
                        payload(root) == folder
                        and cloud_link.scope(config) == scope
                        and cloud_link.token(config) == key
                    ),
                )
                state = result.get("status", "idle")
        except Exception:
            state = "offline"
        delay = cloud_link.poll_delay(state, delay)
        now = int(time.time())
        if state != last or now - stamp >= 60:
            tmp = root / "poll.tmp"
            tmp.write_text(json.dumps({"ts": now, "status": state, "performance": sample.take()}), encoding="utf8")
            tmp.replace(root / "poll.json")
            stamp, last = now, state
        time.sleep(delay)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]))
