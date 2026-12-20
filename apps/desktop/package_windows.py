"""Build a clean Windows payload with no developer configuration."""
import hashlib
import json
import os
import re
from pathlib import Path
import shutil
import sys

FILES = """updater.py install.py apple_ui.py web_console.py group_queries.py group_names.py reader_ui.py messages.py setup_ui.py window.py background.py launcher.py audit.py batch.py connect.py dashboard.py demo.py demo_provider.py example.json
local_client.py preview.py receipt.py resources.py review.py rules.py schedule.ps1 cloud_job.ps1 migrate_jobs.ps1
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
    ref = os.getenv("GITHUB_REF", "")
    tag = ref.removeprefix("refs/tags/") if re.fullmatch(r"refs/tags/v[0-9]+[.][0-9]+[.][0-9]+", ref) else ""
    meta = json.dumps({"tag": tag, "commit": os.getenv("GITHUB_SHA", "")}).encode()
    (payload / "version.json").write_bytes(meta)
    digest["version.json"] = hashlib.sha256(meta).hexdigest()
    (out / "manifest.json").write_text(json.dumps(digest, sort_keys=True), encoding="utf8")
    shutil.copyfile(src / "install.py", out / "install.py")
    for filename in ("LICENSE", "README.md"):
        shutil.copyfile(src.parents[1] / filename, out / filename)
    (out / "WeChatMemory.pyw").write_text(
        'import sys, pathlib\nsys.path.insert(0,str(pathlib.Path(__file__).resolve().parent/"payload"))\nfrom window import main\nmain()\n', encoding="utf8")
    (out / "Install.cmd").write_bytes(b'@echo off\r\npython -X utf8 "%~dp0install.py" install\r\npause\r\n')
    (out / "使用说明.txt").write_text(
        "请完全解压后，关闭旧版微信记忆工作台，再双击 Repair-Background.cmd。需要 Windows、Python 3.12+ 和原来的设备配对。\n"
        "此操作安装此版本，更新或创建当前用户的 WeChatMemory-CloudReadOnly 登录任务并立即启动。不会创建或重新注册滴答同步任务。\n"
        "已有使用 dispatch.py 的任务会随本机安装版本更新。不会替换配置或修改允许查询的群。\n"
        "看到 Independent poller: idle 表示已连通。offline 会重试，missing_token 或 unauthorized 需要检查设备配对。\n"
        "Background-Status.cmd 查看状态。Stop-Background.cmd 停止并禁用任务。再次修复可启用。Rollback.cmd 单独回滚应用版本。\n"
        "安装后请从 %LOCALAPPDATA%\\WeChatMemory\\WeChatMemory.pyw 启动。应用更新支持正式版检查、可信 ZIP 导入和回退。\n"
        "电脑必须保持登录、联网、未休眠。微信需在线，微信记忆工作台不需要打开。\n", encoding="utf-8-sig")
    for name, action in [("Repair-Background", "repair"), ("Background-Status", "status"), ("Stop-Background", "stop")]:
        (out / (name + ".cmd")).write_bytes(
            (f'@echo off\r\npython -X utf8 "%~dp0install.py" {action}\r\npause\r\n').encode("ascii"))
    (out / "Rollback.cmd").write_bytes(b'@echo off\r\npython -X utf8 "%~dp0install.py" rollback\r\npause\r\n')


if __name__ == "__main__":
    build(Path(sys.argv[1]))
