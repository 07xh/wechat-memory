"""Stable entry point for the current local release."""
import json
from pathlib import Path
import re
import subprocess
import sys

root = Path(__file__).resolve().parent
key = json.loads((root / "current.json").read_bytes())[0]
if not re.fullmatch("[a-f0-9]{64}", key):
    sys.exit("版本记录异常")
folder = root / "versions" / key / "payload"
args = sys.argv[1:] or ["demo"]
commands = {"demo":"demo.py", "connect":"connect.py", "scheduled":"scheduled.py",
            "review":"review.py", "snapshot":"snapshot_run.py"}
if args[0] not in commands:
    sys.exit("可用命令：" + ", ".join(commands))
sys.exit(subprocess.call([sys.executable, "-B", "-X", "utf8", str(folder / commands[args[0]]), *args[1:]]))
