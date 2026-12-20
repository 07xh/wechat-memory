"""Build a clean Windows payload with no developer configuration."""
import hashlib
import json
from pathlib import Path
import shutil
import sys

FILES = """apple_ui.py web_console.py group_queries.py group_names.py reader_ui.py messages.py setup_ui.py window.py background.py launcher.py audit.py batch.py connect.py dashboard.py demo.py demo_provider.py example.json
local_client.py preview.py receipt.py resources.py review.py rules.py schedule.ps1 migrate_jobs.ps1
scheduled.py snapshot_run.py task_subject.py upstream.lock service_manager.py dida_client.py sync_policy.py dedup_store.py multimedia.py remote_worker.py cloud_link.py cloud_poll.py binding.py dispatch.py""".split()


def build(out):
    src = Path(__file__).resolve().parent
    out.mkdir(parents=True, exist_ok=False)
    payload = out / "payload"
    payload.mkdir()
    digest = {}
    for name in FILES:
        raw = ((src.parents[1] if name == "upstream.lock" else src) / name).read_bytes()
        (payload / name).write_bytes(raw)
        digest[name] = hashlib.sha256(raw).hexdigest()
    (out / "manifest.json").write_text(json.dumps(digest, sort_keys=True), encoding="utf8")
    shutil.copyfile(src / "install.py", out / "install.py")
    for filename in ("LICENSE", "README.md"):
        shutil.copyfile(src.parents[1] / filename, out / filename)
    (out / "WeChatMemory.pyw").write_text(
        'import sys, pathlib\nsys.path.insert(0,str(pathlib.Path(__file__).resolve().parent/"payload"))\nfrom window import main\nmain()\n', encoding="utf8")
    (out / "Install.cmd").write_bytes(b'@echo off\r\npython -X utf8 "%~dp0install.py" install\r\npause\r\n')
    (out / "Rollback.cmd").write_bytes(b'@echo off\r\npython -X utf8 "%~dp0install.py" rollback\r\npause\r\n')


if __name__ == "__main__":
    build(Path(sys.argv[1]))
