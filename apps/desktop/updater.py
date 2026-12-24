"""User-initiated Windows updates. No profile or device credentials needed."""
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from zipfile import ZipFile

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import install
from service_manager import SingleInstanceGuard

REPO = "07xh/wechat-memory"
ASSET = "WeChatMemory-Windows.zip"
LIMIT = 16 * 1024 * 1024
TAG = r"v(0|[1-9][0-9]{0,8})\.(0|[1-9][0-9]{0,8})\.(0|[1-9][0-9]{0,8})"
HERE = Path(__file__).resolve().parent


class UpdateError(Exception):
    pass


class Redirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        parts = urllib.parse.urlsplit(newurl)
        if parts.scheme != "https" or parts.netloc not in (
                "release-assets.githubusercontent.com", "objects.githubusercontent.com"):
            raise UpdateError("更新地址异常，已停止下载。")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch(url, limit):
    request = urllib.request.Request(url, headers={"User-Agent": "WeChatMemory-Updater"})
    with urllib.request.build_opener(Redirect()).open(request, timeout=20) as response:
        data = response.read(limit + 1)
    if len(data) > limit:
        raise UpdateError("下载超过大小限制。")
    return data


def version(tag):
    match = re.fullmatch(TAG, tag)
    if not match:
        raise UpdateError("版本号不符合正式发布格式。")
    return tuple(map(int, match.groups()))


def latest(current):
    try:
        info = json.loads(fetch(f"https://api.github.com/repos/{REPO}/releases/latest", 1024 * 1024))
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            raise UpdateError("未找到可访问的正式版，可选择本地 ZIP。") from exc
        raise
    tag = info["tag_name"]
    if info.get("draft") is not False or info.get("prerelease") is not False:
        raise UpdateError("仅接受正式版。")
    target = version(tag)
    if current and target <= version(current):
        raise UpdateError("当前已是最新正式版。")
    url = f"https://github.com/{REPO}/releases/download/{tag}/{ASSET}"
    for asset in info["assets"]:
        if (asset.get("browser_download_url") == url and asset.get("name") == ASSET
                and re.fullmatch("sha256:[a-f0-9]{64}", asset.get("digest") or "")
                and 0 < asset["size"] <= LIMIT):
            return tag, url, asset["digest"][7:]
    raise UpdateError("正式版缺少可校验的 Windows 安装包。")


def stage(data, folder, digest=None, tag=None):
    if len(data) > LIMIT or (digest and sha256(data).hexdigest() != digest):
        raise UpdateError("更新包大小或 SHA-256 校验失败。")
    with ZipFile(BytesIO(data)) as archive:
        entries = archive.infolist()
        if len(entries) > 256 or sum(i.file_size for i in entries) > LIMIT:
            raise UpdateError("解压后超过大小限制。")
        names = set()
        for entry in entries:
            name = entry.orig_filename
            if (name != entry.filename or name.casefold() in names or "\\" in name or ":" in name or name.startswith("/")
                    or ".." in name.split("/") or (entry.external_attr >> 16) & 0o170000 == 0o120000):
                raise UpdateError("压缩包路径无效。")
            names.add(name.casefold())
        if "manifest.json" not in archive.namelist():
            raise UpdateError("缺少更新清单，请选择完整的 Windows ZIP。")
        raw = archive.read("manifest.json")
        manifest = json.loads(raw)
        required = {"launcher.py", "window.py", "demo.py", "dispatch.py", "cloud_poll.py",
                    "web_console.py", "install.py", "updater.py", "version.json"}
        if not isinstance(manifest, dict) or not required.issubset(manifest):
            raise UpdateError("请选择包含更新组件的完整 Windows ZIP。")
        (folder / "manifest.json").write_bytes(raw)
        payload = folder / "payload"
        payload.mkdir()
        for name in manifest:
            if name != "upstream.lock" and not re.fullmatch(r"[a-z_]+\.(py|ps1|json)", name):
                raise UpdateError("清单文件名无效。")
            (payload / name).write_bytes(archive.read("payload/" + name))
    key = install.check(folder)
    if tag and json.loads((payload / "version.json").read_bytes())["tag"] != tag:
        raise UpdateError("更新包版本与发布记录不一致。")
    return key


def launch():
    subprocess.run([sys.executable, "-I", "-B", str(HERE / "updater.py")], check=True,
                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def main():
    import tkinter as tk
    from tkinter import messagebox, filedialog, ttk
    from concurrent.futures import ThreadPoolExecutor
    win = tk.Tk()
    win.title("微信记忆 · 应用更新")
    win.attributes("-topmost", True)
    root = Path(os.environ["LOCALAPPDATA"]) / "WeChatMemory"
    current = HERE.parent.name
    installed = HERE == (root / "versions" / current / "payload").resolve()
    info = json.loads((HERE / "version.json").read_bytes()) if (HERE / "version.json").exists() else {}
    tag = info.get("tag", "")
    label = tag or ("开发版 " + info.get("commit", "")[:8])
    status = tk.StringVar(value="仅在手动检查时连接 GitHub。")
    box = ttk.Frame(win, padding=20)
    box.pack(fill="both", expand=True)
    ttk.Label(box, text="微信记忆   " + label, font=("Microsoft YaHei UI", 13, "bold")).pack(anchor="w")
    ttk.Label(box, textvariable=status, wraplength=420).pack(anchor="w", pady=14)
    actions = ttk.Frame(box)
    actions.pack(fill="x")
    pool = ThreadPoolExecutor(1)
    busy = False

    def run(fn, done):
        nonlocal busy
        busy = True
        for b in actions.winfo_children():
            b.configure(state="disabled")
        future = pool.submit(fn)

        def poll():
            nonlocal busy
            if not future.done():
                win.after(120, poll)
                return
            busy = False
            for b in actions.winfo_children():
                b.configure(state="normal")
            try:
                result = future.result()
            except UpdateError as exc:
                status.set(str(exc))
            except OSError:
                status.set("更新失败，请检查网络、文件权限和磁盘空间。")
            except Exception:
                status.set("安装包、版本记录或启动测试异常。请检查安装目录。")
            else:
                done(result)
        win.after(120, poll)

    def apply(source=None, release=None):
        with SingleInstanceGuard(root / "update.lock"), tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            if release:
                target, url, digest = release
                key = stage(fetch(url, LIMIT), folder, digest, target)
            elif source:
                with open(source, "rb") as stream:
                    key = stage(stream.read(LIMIT + 1), folder)
            else:
                key = None
            history = json.loads((root / "current.json").read_bytes())
            if not history or history[0] != current:
                raise UpdateError("已切换版本，请先重新打开工作台。")
            if key == current:
                raise UpdateError("该版本已经安装。")
            if not key and len(history) < 2:
                raise UpdateError("没有可回退的历史版本。")
            return install.change(folder, root, rollback=key is None, _locked=True)

    def finished(path):
        messagebox.showinfo("切换成功", "版本 " + path.parent.name[:12] + " 已就绪。请关闭工作台，再从安装目录打开 WeChatMemory.pyw。", parent=win)
        win.destroy()

    def confirm(prompt, **kwargs):
        status.set("等待确认")
        if messagebox.askyesno("确认版本切换", prompt, parent=win, default="no"):
            status.set("正在校验和测试版本，请勿关闭…")
            run(lambda: apply(**kwargs), finished)
        else:
            status.set("已取消，当前版本保持不变。")

    def online():
        status.set("正在检查 GitHub 正式版…")
        run(lambda: latest(tag), lambda r: confirm("下载并安装 " + r[0] + "？开发版可能包含更新的改动。", release=r))

    def local():
        path = filedialog.askopenfilename(parent=win, filetypes=[("Windows ZIP", "*.zip")])
        if path:
            confirm("仅选择可信来源。校验清单不能证明本地包来源，安装时将运行包内代码。继续安装？\n" + path, source=path)

    for text, cb in [("检查更新", online), ("导入本地 ZIP", local),
                     ("回退上一版", lambda: confirm("回退到上一个已安装版本？"))]:
        ttk.Button(actions, text=text, command=cb).pack(side="left", padx=4)
    if not installed:
        status.set("请先运行 Install.cmd，再从安装目录打开 WeChatMemory.pyw。")
        for b in actions.winfo_children():
            b.configure(state="disabled")
    win.protocol("WM_DELETE_WINDOW", lambda: None if busy else win.destroy())
    win.mainloop()
    pool.shutdown()


if __name__ == "__main__":
    main()
