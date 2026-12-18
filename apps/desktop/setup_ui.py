"""Local configuration editor. No shell command parsing or automatic service launch."""
import json
from pathlib import Path
import re
import sys
import tkinter as tk
from tkinter import filedialog, messagebox

from apple_ui import (
    FONT_FAMILY,
    MONO_FAMILY,
    THEMES,
    GlassCard,
    PillButton,
    apply_window_glass,
    make_entry,
    sc,
)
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


def diagnose_http(config):
    from dida_client import DidaHttpClient, load_dida_token
    try:
        token = load_dida_token(config)
        if not token:
            if config.get("didaTokenFile") or config.get("useExistingDidaDpapi") is True:
                print("滴答：已配置直连，未能读取凭据", flush=True)
                return False
            print("滴答：未配置，可使用消息预览与搜索", flush=True)
            return True
        tools = DidaHttpClient(token, timeout=12).initialize()
        if not TaskReader.required.issubset(tools):
            print("滴答：HTTP 握手成功，缺少只读对账工具", flush=True)
            return False
        projects = config.get("projects")
        if not isinstance(projects, list) or not projects or not all(
            isinstance(item, str) and item.strip() for item in projects
        ):
            print("滴答：HTTP 握手成功，需配置项目 ID 才能对账", flush=True)
            return False
        print("滴答：HTTP 握手成功，只读对账工具齐全，未读取任务", flush=True)
        return True
    except Exception:
        # Never include credential paths, response bodies or tokens in the UI.
        print("滴答：直连检查失败，请检查凭据、网络及服务响应", flush=True)
        return False


def diagnose(config):
    failed = False
    for key, label, cls in (("reader", "微信读取", LocalClient), ("ticktick", "滴答", TaskReader)):
        if key == "ticktick" and not config.get(key):
            if not diagnose_http(config):
                failed = True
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
    theme_name = getattr(app, "theme_name", "dark")
    p = THEMES[theme_name]

    win = tk.Toplevel(app.root)
    win.title("微信记忆  ·  新建本地配置")
    win.configure(bg=p["bg"])
    win.transient(app.root)
    win.grab_set()
    win.minsize(sc(win, 700), sc(win, 520))
    win.after(20, lambda: apply_window_glass(win, theme_name))

    outer = tk.Frame(win, bg=p["bg"])
    outer.pack(fill="both", expand=True, padx=16, pady=16)

    tk.Label(
        outer,
        text="新建本地配置",
        bg=p["bg"],
        fg=p["text"],
        font=(FONT_FAMILY, 14, "bold"),
        anchor="w",
    ).pack(fill="x")
    tk.Label(
        outer,
        text="选择本人信任的本机程序。参数每行一个，不加引号，不填密码或令牌。",
        bg=p["bg"],
        fg=p["muted"],
        font=(FONT_FAMILY, 9),
        anchor="w",
    ).pack(fill="x", pady=(2, 12))

    card = GlassCard(outer, p, pad=(16, 14), bg_key="card")
    card.pack(fill="both", expand=True)
    form = card.inner
    form.columnconfigure(1, weight=1)

    entries = {}
    fields = [
        ("reader", "微信读取程序"),
        ("reader_args", "启动参数"),
        ("groups", "群代号=群ID"),
        ("ticktick", "滴答程序（可选）"),
        ("ticktick_args", "启动参数"),
        ("projects", "项目 ID（每行一个）"),
        ("attachmentRoot", "附件目录（可选）"),
    ]

    def browse(key):
        choice = (
            filedialog.askdirectory(parent=win)
            if key == "attachmentRoot"
            else filedialog.askopenfilename(parent=win)
        )
        if choice:
            entries[key].delete(0, "end")
            entries[key].insert(0, choice)

    for i, (key, label) in enumerate(fields):
        tk.Label(
            form,
            text=label,
            bg=p["card"],
            fg=p["text_sec"],
            font=(FONT_FAMILY, 9, "bold"),
            anchor="w",
        ).grid(row=i, column=0, padx=(0, 12), pady=6, sticky="nw")
        if key in ("reader", "ticktick", "attachmentRoot"):
            wrap, widget = make_entry(form, p, width=48)
            wrap.grid(row=i, column=1, sticky="ew", pady=5)
            PillButton(
                form, text="浏览", command=lambda k=key: browse(k),
                palette=p, variant="glass", height=30, width=82, font_size=8, parent_bg=p["card"],
            ).grid(row=i, column=2, padx=(10, 0), pady=5)
        else:
            t_wrap = tk.Frame(form, bg=p["input_border"], bd=0)
            widget = tk.Text(
                t_wrap,
                height=3 if key == "groups" else 2,
                width=48,
                wrap="none",
                bg=p["input_bg"],
                fg=p["text"],
                insertbackground=p["text"],
                selectbackground=p["blue"],
                selectforeground="#ffffff",
                font=(MONO_FAMILY, 9),
                relief="flat",
                bd=0,
                padx=8,
                pady=6,
            )
            widget.pack(fill="both", expand=True, padx=1, pady=1)
            t_wrap.grid(row=i, column=1, sticky="ew", pady=5)
        entries[key] = widget

    def autodetect():
        from service_manager import build_upstream_command, migrate_existing_keys_if_needed
        try:
            migrate_existing_keys_if_needed()
            cmd = build_upstream_command()
            entries["reader"].delete(0, "end")
            entries["reader"].insert(0, cmd[0])
            entries["reader_args"].delete("1.0", "end")
            entries["reader_args"].insert("1.0", "\n".join(cmd[1:]))
            messagebox.showinfo(
                "自动检测成功",
                "已填入本机 wechat-readonly-mcp 服务路径与参数，现在可直接点击「选择群聊」。",
                parent=win,
            )
        except FileNotFoundError as exc:
            messagebox.showerror("未检测到上游服务", str(exc), parent=win)

    PillButton(
        form, text="自动检测", command=autodetect,
        palette=p, variant="accent", height=30, width=82, font_size=8, bold=True, parent_bg=p["card"],
    ).grid(row=1, column=2, padx=(10, 0), pady=5, sticky="n")
    PillButton(
        form, text="选择群聊", command=lambda: choose_groups(win, entries, theme_name),
        palette=p, variant="glass", height=30, width=82, font_size=8, parent_bg=p["card"],
    ).grid(row=2, column=2, padx=(10, 0), pady=5, sticky="n")

    def save():
        try:
            data = config_from(
                {
                    k: w.get("1.0", "end-1c") if isinstance(w, tk.Text) else w.get()
                    for k, w in entries.items()
                }
            )
            dest = filedialog.asksaveasfilename(
                parent=win,
                initialdir=str(Path.home()),
                initialfile="wechat-memory-local.json",
                defaultextension=".json",
            )
            if not dest:
                return
            with Path(dest).open("x", encoding="utf8") as stream:
                json.dump(data, stream, ensure_ascii=False, indent=2)
        except ValueError as exc:
            return messagebox.showerror("检查配置", str(exc), parent=win)
        except OSError:
            return messagebox.showerror("未保存", "请使用可写目录和新文件名，不会覆盖旧配置。", parent=win)
        app.config = Path(dest)
        app.marker = None
        win.destroy()
        app.clear()
        app.refresh()
        app.write("配置已保存。点击「检查连接」验证服务工具，未启用调度。")

    foot = tk.Frame(outer, bg=p["bg"])
    foot.pack(fill="x", pady=(12, 0))
    PillButton(
        foot, text="保存并加载", command=save,
        palette=p, variant="primary", height=34, width=116, font_size=9, bold=True, parent_bg=p["bg"],
    ).pack(side="right")
    PillButton(
        foot, text="取消", command=win.destroy,
        palette=p, variant="glass", height=34, width=78, font_size=9, parent_bg=p["bg"],
    ).pack(side="right", padx=(0, 8))
    return win


if __name__ == "__main__":
    try:
        from cloud_link import managed
        path = Path(sys.argv[1])
        code = diagnose(json.loads(path.read_text(encoding="utf-8-sig")))
        if managed(path):
            from binding import cloud_status
            status = cloud_status()
            print(status, flush=True)
            if "已绑定" not in status:
                code = 1
        sys.exit(code)
    except (OSError, ValueError, AttributeError, TypeError):
        sys.exit("配置文件不可用")


def choose_groups(parent, entries, theme_name="dark"):
    import queue
    import threading
    from messages import discover

    p = THEMES[theme_name]
    exe = entries["reader"].get().strip()
    if not Path(exe).is_absolute() or not Path(exe).is_file():
        return messagebox.showerror("请选择程序", "请先选择本机读取服务程序。", parent=parent)
    cmd = [exe, *entries["reader_args"].get("1.0", "end-1c").splitlines()]
    if not messagebox.askyesno(
        "本机群列表",
        "启动所选程序并读取本机群会话？上游可能附带最近消息摘要，本窗口只保留群名和 ID。",
        parent=parent,
    ):
        return

    dlg = tk.Toplevel(parent)
    dlg.title("微信记忆  ·  选择要读取的群")
    dlg.configure(bg=p["bg"])
    dlg.transient(parent)
    dlg.grab_set()
    dlg.after(20, lambda: apply_window_glass(dlg, theme_name))

    wrap = tk.Frame(dlg, bg=p["bg"])
    wrap.pack(fill="both", expand=True, padx=14, pady=14)

    q_wrap, query = make_entry(wrap, p, width=42)
    q_wrap.pack(fill="x", pady=(0, 10))

    list_card = GlassCard(wrap, p, pad=(6, 6), bg_key="card")
    list_card.pack(fill="both", expand=True)
    box = tk.Listbox(
        list_card.inner,
        selectmode="extended",
        exportselection=False,
        width=56,
        height=15,
        bg=p["card"],
        fg=p["text"],
        selectbackground=p["blue"],
        selectforeground="#ffffff",
        relief="flat",
        bd=0,
        highlightthickness=0,
        font=(FONT_FAMILY, 9),
    )
    box.pack(fill="both", expand=True)

    rows = []
    status = tk.StringVar()
    tk.Label(wrap, textvariable=status, bg=p["bg"], fg=p["muted"], font=(FONT_FAMILY, 9)).pack(anchor="w", pady=(8, 8))

    def close():
        dlg.destroy()
        parent.grab_set()

    dlg.protocol("WM_DELETE_WINDOW", close)

    def add():
        target = entries["groups"]
        lines = target.get("1.0", "end-1c").splitlines()
        selected = {line.partition("=")[2].strip() for line in lines}
        used = {line.partition("=")[0].strip() for line in lines}
        number = 1
        for i in box.curselection():
            key = rows[i][0]
            if key in selected:
                continue
            while f"g{number}" in used:
                number += 1
            lines.append(f"g{number}={key}")
            number += 1
        target.delete("1.0", "end")
        target.insert("1.0", "\n".join(lines))
        close()

    def fetch():
        term = query.get().strip()
        bus = queue.Queue()
        rows.clear()
        box.delete(0, "end")
        status.set("正在读取群会话…")
        button.set_state(False)

        def worker():
            try:
                with LocalClient(start(cmd), set(), 30) as client:
                    bus.put(discover(client, term))
            except Exception:
                bus.put(None)

        def poll():
            if not dlg.winfo_exists():
                return
            if bus.empty():
                dlg.after(100, poll)
                return
            found = bus.get()
            button.set_state(True)
            if found is None:
                status.set("群列表不可用，请检查服务和账号，或手填群 ID")
                return
            rows.extend(found)
            for key, name in rows:
                box.insert("end", f"{name}   ·   {key}")
            status.set(f"返回 {len(rows)} 个群，可按住 Ctrl 多选")

        threading.Thread(target=worker, daemon=True).start()
        poll()

    btn_row = tk.Frame(wrap, bg=p["bg"])
    btn_row.pack(fill="x")
    button = PillButton(
        btn_row, text="按群名查找", command=fetch,
        palette=p, variant="glass", height=32, width=102, font_size=9, parent_bg=p["bg"],
    )
    button.pack(side="left")
    PillButton(
        btn_row, text="添加选中群", command=add,
        palette=p, variant="primary", height=32, width=106, font_size=9, bold=True, parent_bg=p["bg"],
    ).pack(side="right")
    fetch()
