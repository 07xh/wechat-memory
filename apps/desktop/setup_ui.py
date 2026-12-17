"""Local configuration editor. No shell command parsing or automatic service launch."""
import json
from pathlib import Path
import re
import sys
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from connect import start, TaskReader
from local_client import LocalClient, ProviderError


def config_from(values):
    result = {"groups": {}}
    for key in ("reader", "ticktick"):
        exe = values.get(key, "").strip()
        args = values.get(key + "_args", "").splitlines()
        if key == "ticktick" and not exe and not args:
            continue
        path = Path(exe)
        if not path.is_absolute() or not path.is_file() or path.suffix.lower() in (".cmd", ".bat"):
            raise ValueError("请选择已安装的服务程序或解释器：" + key)
        result[key] = [exe, *args]
    groups = result["groups"]
    for line in values["groups"].splitlines():
        if not line.strip():
            continue
        alias, _, group = line.partition("=")
        alias, group = alias.strip(), group.strip()
        if not alias or alias in groups or group in groups.values() or not re.fullmatch(r"[A-Za-z0-9_-]{1,100}@chatroom", group):
            raise ValueError("每行填写唯一的 群代号=群ID，群 ID 以 @chatroom 结尾")
        groups[alias] = group
    if not 1 <= len(groups) <= 100:
        raise ValueError("请填写 1 至 100 个授权群")
    projects = [s.strip() for s in values.get("projects", "").splitlines() if s.strip()]
    if bool(projects) != ("ticktick" in result):
        raise ValueError("滴答服务与项目 ID 需同时填写，也可同时留空")
    if projects:
        result["projects"] = list(dict.fromkeys(projects))
    root = values.get("attachmentRoot", "").strip()
    if root:
        folder = Path(root)
        if not folder.is_absolute() or not folder.is_dir() or folder.resolve().parent == folder.resolve():
            raise ValueError("请选择专用附件目录")
        result["attachmentRoot"] = root
    return result


def diagnose(config):
    failed = False
    for key, label, cls in (("reader","微信读取",LocalClient), ("ticktick","滴答",TaskReader)):
        if key == "ticktick" and not config.get(key):
            print("滴答：未配置，可使用消息预览与搜索", flush=True)
            continue
        try:
            with cls(start(config[key]), set(), 12) as client:
                extra = ""
                if key == "reader":
                    extra = "；文件预览" + ("可用" if "wechat_read_file" in client.tools else "未提供")
                print(label + "：握手成功，必需工具齐全" + extra, flush=True)
        except FileNotFoundError:
            print(label + "：找不到程序，请检查路径", flush=True)
            failed = True
        except ProviderError as exc:
            print(label + "：" + str(exc), flush=True)
            failed = True
        except (KeyError, OSError, ValueError, TypeError, AttributeError):
            print(label + "：启动或协议格式异常，请检查程序、参数及标准输入输出模式", flush=True)
            failed = True
    return int(failed)


def editor(app):
    if app.busy:
        return
    win = tk.Toplevel(app.root)
    win.title("新建本地配置")
    win.transient(app.root)
    win.grab_set()
    win.columnconfigure(1, weight=1)
    ttk.Label(win, text="选择本人信任的本机程序。参数每行一个，不加引号，不填密码或令牌。").grid(
        row=0, column=0, columnspan=3, padx=16, pady=12, sticky="w")
    entries = {}
    fields = [("reader","微信读取程序"), ("reader_args","启动参数"), ("groups","群代号=群ID"),
              ("ticktick","滴答程序（可选）"), ("ticktick_args","启动参数"),
              ("projects","项目 ID（每行一个）"), ("attachmentRoot","附件目录（可选）")]
    def browse(key):
        choice = (filedialog.askdirectory(parent=win) if key == "attachmentRoot"
                  else filedialog.askopenfilename(parent=win))
        if choice:
            entries[key].delete(0,"end")
            entries[key].insert(0,choice)
    for i,(key,label) in enumerate(fields,1):
        ttk.Label(win,text=label).grid(row=i,column=0,padx=12,sticky="w")
        if key in ("reader","ticktick","attachmentRoot"):
            widget = ttk.Entry(win,width=48)
            ttk.Button(win,text="浏览",command=lambda k=key:browse(k)).grid(row=i,column=2,padx=8)
        else:
            widget = tk.Text(win,height=3 if key=="groups" else 2,width=48,wrap="none")
        widget.grid(row=i,column=1,sticky="ew",pady=5)
        entries[key] = widget
    def save():
        try:
            data = config_from({k:w.get("1.0","end-1c") if isinstance(w,tk.Text) else w.get()
                                for k,w in entries.items()})
            dest = filedialog.asksaveasfilename(parent=win, initialdir=str(Path.home()),
                initialfile="wechat-memory-local.json", defaultextension=".json")
            if not dest:
                return
            with Path(dest).open("x",encoding="utf8") as stream:
                json.dump(data,stream,ensure_ascii=False,indent=2)
        except ValueError as exc:
            return messagebox.showerror("检查配置",str(exc),parent=win)
        except OSError:
            return messagebox.showerror("未保存","请使用可写目录和新文件名，不会覆盖旧配置。",parent=win)
        app.config = Path(dest)
        app.marker = None
        win.destroy()
        app.clear()
        app.refresh()
        app.write("配置已保存。点击「检查连接」验证服务工具，未启用调度。")
    ttk.Button(win,text="保存并加载",command=save).grid(row=8,column=1,pady=14,sticky="e")
    return win


if __name__ == "__main__":
    try:
        sys.exit(diagnose(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8-sig"))))
    except (OSError, ValueError, AttributeError, TypeError):
        sys.exit("配置文件不可用")
