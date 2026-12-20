"""Serve the local allowlist while the installed release is current."""

import json
import os
import threading
import urllib.error
from pathlib import Path
import sys
import time

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import cloud_link
from dispatch import payload
from background import ProcessSample


def run(root, config):
    with (root / "poll.lock").open("a+b") as lock:
        if sys.platform == "win32":
            import msvcrt
            lock.seek(0)
            try:
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError:
                raise SystemExit(2)
        done = threading.Event()
        last_tick = [time.monotonic()]

        def watchdog():
            while not done.wait(30):
                if time.monotonic() - last_tick[0] > 210:
                    os._exit(3)  # The scheduler restarts an unresponsive poller.

        thread = threading.Thread(target=watchdog, name="poll-watchdog", daemon=True)
        thread.start()
        try:
            _poll(root, config, last_tick)
        finally:
            done.set()
            thread.join(timeout=1)


def _poll(root, config, last_tick):
    folder = Path(__file__).resolve().parent
    delay = 6
    last = None
    stamp = 0
    sample = ProcessSample()

    def heartbeat(state):
        nonlocal stamp, last

        now = int(time.time())
        if state != last or now < stamp or now - stamp >= 60:
            tmp = root / "poll.tmp"
            try:
                tmp.write_text(json.dumps({"ts": now, "status": state, "performance": sample.take()}), encoding="utf8")
                tmp.replace(root / "poll.json")
                stamp, last = now, state
            except OSError:
                pass  # A locked status file must not stop remote polling.

    idle_ticks = 0
    failures = 0
    while True:
        try:
            if payload(root) != folder:
                return
        except (OSError, ValueError, IndexError, TypeError, KeyError):
            # During a release switch never use a stale configuration for work.
            heartbeat("version_unavailable")
            time.sleep(5)
            continue
        if last is None:
            heartbeat("starting")
        last_tick[0] = time.monotonic()
        state = "paused"
        try:
            scope = cloud_link.scope(config)
            key = cloud_link.token(config) if scope else None
            if scope and not key:
                state = "missing_token"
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
        except urllib.error.HTTPError as exc:
            state = "unauthorized" if exc.code in (401, 403) else "offline"
        except Exception:
            state = "offline"
        idle_ticks = min(10, idle_ticks + 1) if state == "idle" else 0
        failures = failures + 1 if state == "offline" else 0
        delay = (min(30, 2 ** min(failures, 5)) if failures else
                 10 if idle_ticks >= 10 else
                 60 if state in ("unauthorized", "missing_token", "paused")
                 else min(30, cloud_link.poll_delay(state, delay)))
        heartbeat(state)
        time.sleep(delay)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]))
