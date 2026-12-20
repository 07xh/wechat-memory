"""Installed stable entry point. Resolve the active version for each group of polls."""

import json
from pathlib import Path
import re
import subprocess
import sys
import time


def payload(root):
    key = json.loads((root / "current.json").read_bytes())[0]
    if not isinstance(key, str) or not re.fullmatch("[a-f0-9]{64}", key):
        raise ValueError("Invalid installed version")
    return root / "versions" / key / "payload"


def main(root, mode, config):
    while True:
        folder = payload(root)
        if mode == "sync":
            sys.path.insert(0, str(folder))
            from background import background

            return background(config)
        if mode != "poll":
            raise ValueError("Unknown job")
        script = folder / "cloud_poll.py"
        if not script.is_file():
            time.sleep(60)
            continue
        # New releases run in the task process. Stopping the job cannot orphan a reader loop.
        if (folder / "cloud_job.ps1").is_file():
            sys.path.insert(0, str(folder))
            from cloud_poll import run
            run(root, config)
            # Let Task Scheduler restart using the new dispatcher after a version switch.
            return 4
        # The child exits when current.json changes, including during rollback.
        result = subprocess.run(
            [sys.executable, "-I", "-X", "utf8", str(script), str(root), str(config)],
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        if result.returncode:
            time.sleep(30)


if __name__ == "__main__":
    sys.exit(main(Path(__file__).resolve().parent, sys.argv[1], Path(sys.argv[2])))
