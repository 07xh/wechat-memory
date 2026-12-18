"""Desktop console for the read-only commands."""
from datetime import datetime
import json
from pathlib import Path
import queue
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from tkinter.scrolledtext import ScrolledText

from background import events_path
from cloud_link import start_remote, managed
from binding import open_console, cloud_status, dida_status, DEFAULT_CFG
from setup_ui import editor
from reader_ui import open_reader

BASE = Path(__file__).resolve().parent
PYTHON = Path(sys.executable).with_name("python.exe") if sys.platform == "win32" else Path(sys.executable)
HIDDEN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
LABELS = {"ok":"完成", "partial":"部分失败", "failed":"失败", "cached":"本轮已检查",
          "catching_up":"补查中", "error":"运行异常"}


class Console:
    def __init__(self, root):
        self.root = root
        root.title("微信记忆  ·  本地工作台")
        root.geometry("920x640")
        root.minsize(760, 510)
        root.configure(bg="#eff3f7")
        root.option_add("*Font", "{Microsoft YaHei UI} 10")
        self.config = Path.home() / "wechat-memory-local.json"
        self.bus = queue.Queue()
        self.busy = False
        self.marker = None
        self.state = tk.StringVar(value="就绪")
        top = tk.Frame(root, bg="#153347", padx=22, pady=16)
        top.pack(fill="x")
        tk.Label(top, text="微信记忆", fg="white", bg="#153347",
                 font=("Microsoft YaHei UI", 17, "bold")).pack(side="left")
        tk.Label(top, textvariable=self.state, fg="#8de3cb", bg="#153347").pack(side="right")
        body = ttk.Frame(root, padding=16)
        body.pack(fill="both", expand=True)
        self.name = tk.StringVar()
        def line():
            frame = ttk.Frame(body)
            frame.pack(fill="x", pady=5)
            return frame

        self.binding = tk.StringVar()
        self.dida = tk.StringVar()
        self.responses = queue.Queue()
        self.generation = 0
        bar = line()
        ttk.Label(bar, textvariable=self.binding).pack(side="left")
        self.login_button = ttk.Button(bar, text="一键登录云端", command=self.login)
        self.login_button.pack(side="right")
        ttk.Button(bar, text="刷新绑定", command=self.verify).pack(side="right", padx=5)
        ttk.Label(bar, textvariable=self.dida).pack(side="left", padx=14)
        self.receive_status()
        bar = line()
        ttk.Label(bar, textvariable=self.name).pack(side="left")
        ttk.Button(bar, text="消息阅读", command=lambda:open_reader(self)).pack(side="right")
        ttk.Button(bar, text="检查连接", command=lambda:self.start("check")).pack(side="right")
        ttk.Button(bar, text="新建配置", command=lambda:editor(self)).pack(side="right")
        ttk.Button(bar, text="选择配置", command=self.choose).pack(side="right")
        bar = line()
        for label, cmd in [("运行演示","demo"),("消息预览","preview"),("滴答对账","audit"),
                           ("通知复核","plan"),("调度状态","status"),("启用静默调度","Install"),
                           ("停用调度","Remove")]:
            ttk.Button(bar, text=label, command=lambda c=cmd:self.start(c)).pack(side="left",padx=2)
        bar = line()
        self.group = ttk.Combobox(bar, state="readonly", width=18)
        self.group.pack(side="left")
        self.page = None
        ttk.Button(bar, text="最近消息", command=lambda:self.start("messages")).pack(side="left")
        ttk.Button(bar, text="更早消息", command=lambda:self.start("older")).pack(side="left")
        self.keyword = ttk.Entry(bar)
        self.keyword.pack(side="left", expand=True, fill="x", padx=8)
        self.keyword.bind("<Return>", lambda _:self.start("search"))
        ttk.Button(bar, text="查最近 24 小时", command=lambda:self.start("search")).pack(side="left")
        bar = line()
        for label,cmd in [("查群成员","members"),("群消息统计","stats"),("跨群搜索","search-groups"),("下一页","next")]:
            ttk.Button(bar,text=label,command=lambda c=cmd:self.start(c)).pack(side="left",padx=2)
        self.more = None
        ttk.Label(bar, text="运行终端   /   只读").pack(side="left")
        ttk.Button(bar, text="清屏", command=self.clear).pack(side="right")
        self.log_filter = ttk.Entry(bar, width=16)
        self.log_filter.pack(side="right", padx=4)
        self.log_filter.bind("<Return>", lambda _: self.find_log())
        ttk.Button(bar, text="搜日志", command=self.find_log).pack(side="right", padx=2)
        self.log = ScrolledText(body, wrap="word", bg="#102433", fg="#dceaf1", padx=14, pady=12,
                                font=("Microsoft YaHei UI", 10), state="disabled", relief="flat")
        self.log.pack(fill="both", expand=True)
        self.remote_stop = threading.Event()
        self.refresh()
        self.poll()
        root.protocol("WM_DELETE_WINDOW", self.close)

    def verify(self):
        self.generation += 1
        gen = self.generation
        if not managed(self.config):
            self.binding.set("未启用托管绑定")
            self.dida.set("请检查连接")
            return
        self.binding.set("正在验证 Cloudflare…")
        self.dida.set("正在验证滴答…")

        def probe(kind, fn):
            try:
                result = fn()
            except Exception:
                result = "配置不可用"
            self.responses.put((gen, kind, result))

        for kind, fn in [
            ("binding", cloud_status),
            (
                "dida",
                lambda: dida_status(
                    json.loads(DEFAULT_CFG.read_text(encoding="utf-8-sig"))
                ),
            ),
        ]:
            threading.Thread(target=probe, args=(kind, fn), daemon=True).start()

    def login(self):
        self.login_button.configure(state="disabled")
        config = self.config

        def launch():
            try:
                ok = open_console(config)
            except Exception:
                ok = False
            self.responses.put((None, "login", ok))

        threading.Thread(target=launch, daemon=True).start()

    def receive_status(self):
        while not self.responses.empty():
            gen, kind, result = self.responses.get()
            if kind == "login":
                self.login_button.configure(state="normal")
                self.write("已打开云端管理页，请在浏览器确认登录状态。" if result else "登录未完成，请检查网络和本机管理员授权。")
                continue
            if gen == self.generation:
                getattr(self, kind).set(result)
        self.root.after(200, self.receive_status)

    def close(self):
        if self.busy:
            messagebox.showinfo("运行中", "请等待本次只读操作完成后再关闭。")
        else:
            self.remote_stop.set()
            self.root.destroy()

    def clear(self):
        self.log.configure(state="normal")
        self.log.delete("1.0", "end")
        self.log.configure(state="disabled")

    def find_log(self):
        term = self.log_filter.get().strip()
        self.log.tag_remove("match", "1.0", "end")
        if not term:
            return
        pos = "1.0"
        hits = 0
        while True:
            pos = self.log.search(term, pos, stopindex="end", nocase=True)
            if not pos:
                break
            end = f"{pos}+{len(term)}c"
            self.log.tag_add("match", pos, end)
            if hits == 0:
                self.log.see(pos)
            hits += 1
            pos = end
        self.log.tag_config("match", background="#f59e0b", foreground="#102433")

    def write(self, text):
        self.log.configure(state="normal")
        self.log.insert("end", datetime.now().strftime("%H:%M:%S  ") + text + "\n")
        if int(self.log.index("end").split(".")[0]) > 3500:
            self.log.delete("1.0","1000.0")
        self.log.see("end")
        self.log.configure(state="disabled")

    def choose(self):
        if self.busy:
            return
        path = filedialog.askopenfilename(filetypes=[("JSON", "*.json")])
        if path:
            self.config = Path(path)
            self.marker = None
            self.clear()
            self.refresh()

    def refresh(self):
        self.remote_stop.set()
        self.more = None
        self.page = None
        self.verify()
        self.name.set(self.config.name)
        self.group.set("")
        self.group["values"] = ()
        try:
            data = json.loads(self.config.read_text(encoding="utf-8-sig"))
            names = list(data["groups"])
            self.group["values"] = names
            self.group.current(0)
            if not managed(self.config):
                self.remote_stop = start_remote(self.config, self.bus.put)
            self.write("已加载群代号。请仅使用本人维护的配置，配置可启动本机程序。")
        except Exception:
            self.write("未加载有效配置。可先运行演示，无需登录。")

    def start(self, cmd):
        if self.busy:
            return
        paging = cmd == "next"
        if paging:
            if not self.more or self.more[1:3] != (self.group.get(), self.keyword.get().strip()):
                self.write("没有下一页，或筛选条件已变化。")
                return
            cmd, _, _, offset, end = self.more
        else:
            import time
            offset, end = 0, int(time.time())
            self.more = None
        if cmd != "demo" and cmd != "Remove" and not self.config.is_file():
            self.write("请先选择本机配置文件。")
            return
        if cmd in ("Install", "Remove") and managed(self.config):
            action = (
                "Enable-ScheduledTask" if cmd == "Install" else "Disable-ScheduledTask"
            )
            message = "恢复" if cmd == "Install" else "暂停"
            if not messagebox.askyesno(
                "计划任务", message + "微信与滴答同步？云端查询单独运行。"
            ):
                return
            script = (
                "$ErrorActionPreference='Stop'; $n='WechatMemory-ReadOnlyAudit-'"
                "+[Security.Principal.WindowsIdentity]::GetCurrent().User.Value; "
                + action
                + " -TaskName $n | Out-Null"
            )
            self.busy = True
            self.state.set("运行中")
            args = [
                "powershell.exe",
                "-NoProfile",
                "-NonInteractive",
                "-Command",
                script,
            ]
            threading.Thread(target=self.worker, args=(args, cmd), daemon=True).start()
            return
        if cmd in ("Install", "audit", "plan"):
            try:
                data = json.loads(self.config.read_text(encoding="utf-8-sig"))
                configured = data.get("ticktick") or data.get("didaTokenFile") or data.get("useExistingDidaDpapi") is True
                preview_only = cmd == "Install" and data.get("syncMode", "audit") == "audit" and not configured
                if cmd == "Install" and data.get("syncMode") == "sync_live":
                    self.write("静默对账按钮不启用生产写入，请使用只读配置。")
                    return
                if not preview_only and (not configured or not data.get("projects")):
                    self.write("请先配置滴答服务和项目 ID。读取模式可以使用消息预览和搜索。")
                    return
            except (OSError, ValueError, AttributeError):
                self.write("无法读取所选配置。")
                return
        args = [str(PYTHON), "-u", "-X", "utf8"]
        if cmd in ("Install", "Remove"):
            if not messagebox.askyesno("计划任务", "确认更新本用户的静默对账计划？" if cmd=="Install" else "确认停用本用户的微信记忆对账计划？"):
                return
            args = ["powershell.exe", "-NoProfile", "-NonInteractive", "-File",
                    str(BASE/"schedule.ps1"), "-Action", cmd, "-Config", str(self.config)]
        elif cmd == "check":
            if not messagebox.askyesno("检查连接","将启动所选配置中的程序并检查工具列表。仅继续使用本人信任的配置。"):
                return
            self.verify()
            args += [str(BASE/"setup_ui.py"), str(self.config)]
        elif cmd == "demo":
            args.append(str(BASE/"demo.py"))
        elif cmd == "status":
            args += [str(BASE/"scheduled.py"), str(self.config), "--status"]
        else:
            args += [str(BASE/"connect.py"), "messages" if cmd == "older" else cmd, str(self.config)]
            if cmd in ("members","stats","search-groups"):
                term = self.keyword.get().strip()
                if not self.group.get() or (cmd=="search-groups" and not term):
                    self.write("请选择群，跨群搜索需输入关键词。")
                    return
                self.params = (cmd, self.group.get(), term, offset, end)
                args += ["--group="+self.group.get(),"--keyword="+term,"--end",str(end),"--offset",str(offset)]
                self.more = None
            if cmd in ("messages", "older"):
                group = self.group.get()
                if not group or (cmd == "older" and (not self.page or self.page[0] != group)):
                    self.write("请先选择群读取最近消息，或当前时间范围已读完。")
                    return
                self.request_group = group
                args += ["--group="+group, "--hours", "72"]
                if cmd == "older":
                    args += ["--end", str(self.page[1]), "--offset", str(self.page[2])]
                else:
                    self.page = None
            if cmd == "search":
                if not self.keyword.get().strip() or not self.group.get():
                    self.write("请选择群并输入关键词。")
                    return
                args += ["--group="+self.group.get(), "--keyword="+self.keyword.get()]
        self.busy = True
        self.state.set("运行中")
        self.write("开始执行  " + cmd)
        threading.Thread(target=self.worker, args=(args,cmd), daemon=True).start()

    def worker(self, args, cmd):
        try:
            with subprocess.Popen(args, creationflags=HIDDEN, stdin=subprocess.DEVNULL,
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                  text=True, encoding="utf8", errors="replace") as proc:
                for line in proc.stdout:
                    if cmd in ("Install", "Remove"):
                        continue
                    try:
                        data = json.loads(line)
                        if cmd in ("members","search-groups") and data.get("下一页") is not None:
                            self.bus.put({"following":data["下一页"]})
                        if cmd in ("messages", "older"):
                            self.bus.put({"page":data["更早偏移"], "end":data["截止时间戳"]})
                            line = "\n".join(
                                f"{r['时间']}  {r['发送人']}  [{r['类型']}]\n{r['内容']}" +
                                ("\n  ↳ " + r["引用"] if r.get("引用") else "")
                                for r in data["消息"]) or "最近 72 小时没有消息"
                        else:
                            line = json.dumps(data, ensure_ascii=False, indent=2)
                    except ValueError:
                        pass
                    self.bus.put(line.rstrip()[:40000])
                code = proc.wait()
            self.bus.put((code,cmd))
        except OSError:
            self.bus.put("无法启动，请检查 Python 或 PowerShell。")
            self.bus.put((1,cmd))

    def poll(self):
        while not self.bus.empty():
            event = self.bus.get()
            if isinstance(event, dict) and "following" in event:
                self.more = (*self.params[:3], event["following"], self.params[4])
            elif isinstance(event, dict):
                self.page = (self.request_group,event["end"],event["page"]) if event["page"] is not None else None
            elif isinstance(event, tuple):
                code,cmd = event
                self.busy = False
                self.state.set("就绪")
                self.write("执行完成" if not code else f"{cmd} 未全部完成，退出码 {code}")
            else:
                self.write(event)
        self.root.after(120,self.poll)

    def monitor(self):
        try:
            path = events_path(self.config)
            stamp = path.stat().st_mtime_ns
            if stamp != self.marker:
                lines = path.read_text(encoding="utf8").splitlines()
                history = lines[-5:] if self.marker is None else lines[-1:]
                for line in history:
                    e = json.loads(line)
                    when = datetime.fromtimestamp(e["ts"]).strftime("%m-%d %H:%M")
                    self.write(f"后台 {when}  {LABELS.get(e['status'],'未知')}  检查 {e.get('checked',0)} 群，失败 {e.get('failed',0)} 群")
                self.marker = stamp
        except (OSError, ValueError, KeyError, TypeError, OverflowError):
            pass
        self.root.after(3000,self.monitor)


def main():
    from service_manager import DEFAULT_HOME, SingleInstanceGuard
    guard = SingleInstanceGuard(DEFAULT_HOME / "desktop.lock")
    if not guard.acquire():
        root = tk.Tk()
        root.withdraw()
        messagebox.showinfo("微信记忆", "已有另一个微信记忆工作台实例正在运行。")
        root.destroy()
        return
    try:
        root = tk.Tk()
        app = Console(root)
        app.monitor()
        root.mainloop()
    finally:
        guard.release()


if __name__ == "__main__":
    main()
