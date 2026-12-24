"""Windows user installation. No network, credential access or task registration."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile


def check(folder):
    raw = (folder / "manifest.json").read_bytes()
    manifest = json.loads(raw)
    if not manifest or set(manifest) != {p.name for p in (folder / "payload").iterdir() if p.name != "__pycache__"}:
        raise ValueError("文件清单不匹配")
    for name, digest in manifest.items():
        path = folder / "payload" / name
        if ((name != "upstream.lock" and not re.fullmatch(r"[a-z_]+[.](py|ps1|json)", name)) or path.is_symlink()
                or sha256(path.read_bytes()).hexdigest() != digest):
            raise ValueError("文件校验失败")
    return sha256(raw).hexdigest()


def _safe_env():
    blocked = ("TOKEN", "SECRET", "KEY", "PASSWORD", "COOKIE", "AUTH", "CREDENTIAL", "DPAPI")
    env = {}
    for k, v in os.environ.items():
        up = k.upper()
        if up.startswith(("WECHAT_", "DIDA", "TICKTICK", "PYTHON")) or any(b in up for b in blocked):
            continue
        env[k] = v
    env["PYTHONUTF8"] = "1"
    return env


def _acquire_update_lock(lock_path):
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(str(lock_path), os.O_CREAT | os.O_RDWR, 0o600)
    try:
        if sys.platform == "win32":
            import msvcrt
            os.lseek(fd, 0, os.SEEK_SET)
            msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        os.close(fd)
        raise RuntimeError("已有另一个安装或更新操作正在进行")
    return fd


def _release_update_lock(fd):
    if fd is None:
        return
    try:
        if sys.platform == "win32":
            import msvcrt
            os.lseek(fd, 0, os.SEEK_SET)
            msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            fcntl.flock(fd, fcntl.LOCK_UN)
    except OSError:
        pass
    try:
        os.close(fd)
    except OSError:
        pass


def smoke(folder):
    subprocess.run([sys.executable, "-E", "-s", "-B", "-X", "utf8", str(folder / "payload" / "demo.py")],
                   check=True, timeout=45, stdout=subprocess.DEVNULL, env=_safe_env())


def replace(path, content):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        tmp.write(content)
    try:
        os.replace(tmp.name, path)
    finally:
        Path(tmp.name).unlink(missing_ok=True)


def switch(entries):
    """Restore previous launchers if the final version switch fails."""
    originals = {path: path.read_bytes() if path.exists() else None for path, _ in entries}
    changed = []
    try:
        for path, content in entries:
            replace(path, content)
            changed.append(path)
    except OSError as exc:
        for path in reversed(changed):
            try:
                if originals[path] is None:
                    path.unlink(missing_ok=True)
                else:
                    replace(path, originals[path])
            except OSError as restore_error:
                exc.add_note(f"入口恢复失败 {path.name}: {restore_error}")
        raise


def change(source, root, rollback=False, *, _locked=False):
    lock_fd = None if _locked else _acquire_update_lock(root / "update.lock")
    try:
        versions = root / "versions"
        versions.mkdir(parents=True, exist_ok=True)
        state = root / "current.json"
        history = json.loads(state.read_bytes()) if state.exists() else []
        if not isinstance(history, list) or any(not re.fullmatch("[a-f0-9]{64}", n) for n in history):
            raise ValueError("版本记录异常")
        if rollback:
            if len(history) < 2:
                raise ValueError("没有可回退版本")
            key = history[1]
        else:
            key = check(source)
        target = versions / key
        if not rollback and not target.exists():
            with tempfile.TemporaryDirectory(dir=root) as tmp:
                stage = Path(tmp) / "release"
                shutil.copytree(source / "payload", stage / "payload")
                shutil.copyfile(source / "manifest.json", stage / "manifest.json")
                if check(stage) != key:
                    raise ValueError("复制校验失败")
                stage.rename(target)
        if check(target) != key:
            raise ValueError("版本目录损坏")
        smoke(target)
        dispatch = target / "payload" / "dispatch.py"
        entries = []
        if dispatch.exists():
            entries.append((root / "dispatch.py", dispatch.read_bytes()))
        entries.append((root / "memory.py", (target / "payload" / "launcher.py").read_bytes()))
        entries.append((root / "WeChatMemory.pyw", (
            b'import sys,json,pathlib,re\n'
            b'r=pathlib.Path(__file__).resolve().parent\n'
            b'k=json.loads((r/"current.json").read_bytes())[0]\n'
            b'if not isinstance(k,str) or not re.fullmatch(r"[a-f0-9]{64}",k): raise SystemExit("invalid version")\n'
            b'sys.path.insert(0,str(r/"versions"/k/"payload"))\n'
            b'from window import main\nmain()\n'
        )))
        entries.append((state, json.dumps(([key] + [n for n in history if n != key])[:2]).encode()))
        switch(entries)
        return target / "payload"
    finally:
        _release_update_lock(lock_fd)


def cloud_job(root, folder, action):
    pythonw = Path(sys.executable).with_name("pythonw.exe")
    shell = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    subprocess.run([str(shell), "-NoProfile", "-NonInteractive", "-File", str(folder / "cloud_job.ps1"),
                    "-Action", action, "-Pythonw", str(pythonw)], check=True, cwd=root)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["install", "rollback", "repair", "status", "stop"])
    args = parser.parse_args()
    if sys.version_info < (3, 12):
        sys.exit("请安装 Python 3.12 或更高版本")
    root = Path(os.environ["LOCALAPPDATA"]) / "WeChatMemory"
    try:
        source = Path(__file__).resolve().parent
        if args.action in ("status", "stop"):
            check(source)
            cloud_job(root, source / "payload", args.action.title())
            sys.exit(0)
        if args.action == "repair":
            check(source)
            sys.path.insert(0, str(source / "payload"))
            from cloud_link import scope, DEFAULT_CFG
            if not scope(DEFAULT_CFG):
                sys.exit("远程查询未启用或授权群配置不匹配，未更改设置。")
            if not (Path.home() / ".wechat-memory/keys/device-token.dpapi").is_file():
                sys.exit("缺少本机设备绑定，请先完成配对。")
        current = change(source, root, args.action == "rollback")
        if args.action == "repair":
            print("已安装版本，正在配置独立后台任务。")
            cloud_job(root, current, "Install")
            sys.exit(0)
        print("当前版本目录", current)
        print("启动入口", root / "memory.py")
        print("未变更任务或个人配置。已迁移到 dispatch.py 的后台任务自动跟随版本。")
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        sys.exit("操作失败，请检查当前版本：" + str(exc))
