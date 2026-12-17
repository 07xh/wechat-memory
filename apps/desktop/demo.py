"""Run the two read-only paths against an isolated synthetic provider."""
from pathlib import Path
import subprocess
import sys
from local_client import LocalClient

GROUP = "demo@chatroom"
WINDOW = (GROUP, 1800000000, 1800000400)


def demo(mode="demo"):
    proc = subprocess.Popen([sys.executable, "-I", str(Path(__file__).with_name("demo_provider.py")), mode],
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    return LocalClient(proc, {GROUP})


if __name__ == "__main__":
    with demo() as client:
        print("查询结果", client.lookup(*WINDOW, "报告"))
        print("对账结果", client.reconcile(*WINDOW, [{"id": "demo", "title": "周五提交实验报告"}]))
