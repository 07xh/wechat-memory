"""Native-feel Apple Liquid-Glass desktop studio powered by stdlib HTTP + Edge app mode."""
from datetime import datetime
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import sys
import threading
import time
import webbrowser

from background import events_path
from binding import DEFAULT_CFG, cloud_status, dida_status, open_console
from cloud_link import managed, start_remote
from connect import LocalClient, start
from messages import TYPES, browse
from resources import resources

BASE = Path(__file__).resolve().parent
PYTHON = Path(sys.executable).with_name("python.exe") if sys.platform == "win32" else Path(sys.executable)
HIDDEN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
LABELS = {
    "ok": "完成",
    "partial": "部分失败",
    "failed": "失败",
    "cached": "本轮已检查",
    "catching_up": "补查中",
    "error": "运行异常",
}


class StudioState:
    def __init__(self, config_path=None):
        self.lock = threading.RLock()
        self.config = Path(config_path) if config_path else (Path.home() / "wechat-memory-local.json")
        self.busy = False
        self.state = "就绪"
        self.binding = "等待检测绑定"
        self.dida = "等待检测滴答"
        self.groups = []
        self.logs = []
        self.log_seq = 0
        self.generation = 0
        self.marker = None
        self.page = None
        self.more = None
        self.params = None
        self.request_group = None
        self.remote_stop = threading.Event()
        self.last_heartbeat = time.monotonic()
        self.stop_event = threading.Event()
        self._reader_lock = threading.Lock()
        self._reader_state = {"scope": None, "rows": [], "more": None, "next": None}
        self.refresh()
        threading.Thread(target=self._monitor_loop, daemon=True).start()

    def write(self, text):
        ts = datetime.now().strftime("%H:%M:%S")
        is_error = (
            bool(re.search(r"失败\s+[1-9]\d*\s*群", text))
            or any(k in text for k in ("部分失败", "未全部完成", "运行异常", "退出码", "无法启动"))
            or ("失败" in text and "失败 0 群" not in text)
        )
        level = "err" if is_error else (
            "ok" if (
                any(k in text for k in ("执行完成", "握手成功", "已保存", "已打开云端"))
                or ("完成" in text and "失败 0 群" in text)
            ) else "info"
        )
        with self.lock:
            self.log_seq += 1
            self.logs.append({"seq": self.log_seq, "ts": ts, "text": text, "level": level})
            if len(self.logs) > 2000:
                self.logs = self.logs[-1500:]

    def clear_logs(self):
        with self.lock:
            self.logs.clear()

    def verify(self):
        with self.lock:
            self.generation += 1
            gen = self.generation
            cfg = self.config
            if not managed(cfg):
                self.binding = "未启用托管绑定"
                self.dida = "请检查连接"
                return
            self.binding = "正在验证 Cloudflare…"
            self.dida = "正在验证滴答…"

        def probe(attr, fn):
            try:
                result = fn()
            except Exception:
                result = "配置不可用"
            with self.lock:
                if gen == self.generation:
                    setattr(self, attr, result)

        threading.Thread(target=probe, args=("binding", cloud_status), daemon=True).start()
        threading.Thread(
            target=probe,
            args=("dida", lambda: dida_status(json.loads(DEFAULT_CFG.read_text(encoding="utf-8-sig")))),
            daemon=True,
        ).start()

    def refresh(self):
        with self.lock:
            self.remote_stop.set()
            self.more = None
            self.page = None
            self.groups = []
            cfg = self.config
        self.verify()
        try:
            data = json.loads(cfg.read_text(encoding="utf-8-sig"))
            names = list(data["groups"])
            with self.lock:
                self.groups = names
                if not managed(cfg):
                    self.remote_stop = start_remote(cfg, self.write)
            self.write("已加载群代号。请仅使用本人维护的配置，配置可启动本机程序。")
        except Exception:
            self.write("未加载有效配置。可先运行演示，无需登录。")

    def login_cloud(self):
        cfg = self.config

        def launch():
            try:
                ok = open_console(cfg)
            except Exception:
                ok = False
            self.write("已打开云端管理页，请在浏览器确认登录状态。" if ok else "登录未完成，请检查网络和本机管理员授权。")

        threading.Thread(target=launch, daemon=True).start()
        return {"ok": True}

    def open_updates(self):
        with self.lock:
            if self.busy:
                return {"ok": False, "error": "请先等待当前操作完成。"}
            self.busy = True
            self.state = "应用更新"

        def worker():
            try:
                from updater import launch
                launch()
            except (ImportError, OSError, subprocess.SubprocessError):
                self.write("无法启动更新窗口，请检查安装目录。")
            finally:
                with self.lock:
                    self.busy = False
                    self.state = "就绪"
        threading.Thread(target=worker, daemon=True).start()
        return {"ok": True}

    def choose_config_dialog(self):
        if self.busy:
            return {"ok": False, "error": "当前有操作正在运行，请稍候。"}
        try:
            picker = (
                "import tkinter as tk; from tkinter import filedialog; "
                "r = tk.Tk(); r.withdraw(); r.attributes('-topmost', True); "
                "p = filedialog.askopenfilename(parent=r, filetypes=[('JSON', '*.json')]); "
                "r.destroy(); print(p or '')"
            )
            proc = subprocess.run(
                [str(PYTHON), "-I", "-c", picker],
                capture_output=True, text=True, encoding="utf-8", errors="replace",
                timeout=120, creationflags=HIDDEN,
            )
            if proc.returncode != 0:
                return {"ok": False, "error": "无法打开系统文件选择框。"}
            path = proc.stdout.strip()
        except Exception:
            return {"ok": False, "error": "无法打开系统文件选择框。"}
        if not path:
            return {"ok": True, "changed": False}
        with self.lock:
            self.config = Path(path)
            self.marker = None
        self.clear_logs()
        self.refresh()
        return {"ok": True, "changed": True, "configName": self.config.name}

    ALLOWED_COMMANDS = frozenset({
        "demo", "check", "status", "Install", "Remove",
        "preview", "audit", "plan", "messages", "older",
        "search", "members", "stats", "search-groups", "next",
    })

    def start_command(self, cmd, group="", keyword=""):
        if not isinstance(cmd, str) or cmd not in self.ALLOWED_COMMANDS:
            return {"ok": False, "error": "不支持的操作命令。"}
        with self.lock:
            if self.busy:
                return {"ok": False, "error": "已有只读任务正在执行，请等待完成。"}
            paging = cmd == "next"
            if paging:
                if not self.more or self.more[1:3] != (group, keyword.strip()):
                    self.write("没有下一页，或筛选条件已变化。")
                    return {"ok": False, "error": "没有下一页，或筛选条件已变化。"}
                cmd, _, _, offset, end = self.more
            else:
                offset, end = 0, int(time.time())
                self.more = None

            cfg = self.config
            if cmd != "demo" and cmd != "Remove" and not cfg.is_file():
                self.write("请先选择本机配置文件。")
                return {"ok": False, "error": "请先选择本机配置文件。"}

            if cmd in ("Install", "Remove") and managed(cfg):
                action = "Enable-ScheduledTask" if cmd == "Install" else "Disable-ScheduledTask"
                script = (
                    "$ErrorActionPreference='Stop'; $n='WechatMemory-ReadOnlyAudit-'"
                    "+[Security.Principal.WindowsIdentity]::GetCurrent().User.Value; "
                    + action + " -TaskName $n | Out-Null"
                )
                self.busy = True
                self.state = "运行中"
                args = ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script]
                threading.Thread(target=self._worker, args=(args, cmd), daemon=True).start()
                return {"ok": True}

            if cmd in ("Install", "audit", "plan"):
                try:
                    data = json.loads(cfg.read_text(encoding="utf-8-sig"))
                    configured = data.get("ticktick") or data.get("didaTokenFile") or data.get("useExistingDidaDpapi") is True
                    preview_only = cmd == "Install" and data.get("syncMode", "audit") == "audit" and not configured
                    if cmd == "Install" and data.get("syncMode") == "sync_live":
                        self.write("静默对账按钮不启用生产写入，请使用只读配置。")
                        return {"ok": False, "error": "静默对账按钮不启用生产写入，请使用只读配置。"}
                    if not preview_only and (not configured or not data.get("projects")):
                        self.write("请先配置滴答服务和项目 ID。读取模式可以使用消息预览和搜索。")
                        return {"ok": False, "error": "请先配置滴答服务和项目 ID。"}
                except (OSError, ValueError, AttributeError):
                    self.write("无法读取所选配置。")
                    return {"ok": False, "error": "无法读取所选配置。"}

            args = [str(PYTHON), "-u", "-X", "utf8"]
            if cmd in ("Install", "Remove"):
                args = [
                    "powershell.exe", "-NoProfile", "-NonInteractive", "-File",
                    str(BASE / "schedule.ps1"), "-Action", cmd, "-Config", str(cfg),
                ]
            elif cmd == "check":
                self.verify()
                args += [str(BASE / "setup_ui.py"), str(cfg)]
            elif cmd == "demo":
                args.append(str(BASE / "demo.py"))
            elif cmd == "status":
                args += [str(BASE / "scheduled.py"), str(cfg), "--status"]
            else:
                args += [str(BASE / "connect.py"), "messages" if cmd == "older" else cmd, str(cfg)]
                if cmd in ("members", "stats", "search-groups"):
                    term = keyword.strip()
                    if not group or (cmd == "search-groups" and not term):
                        self.write("请选择群，跨群搜索需输入关键词。")
                        return {"ok": False, "error": "请选择群，跨群搜索需输入关键词。"}
                    self.params = (cmd, group, term, offset, end)
                    args += ["--group=" + group, "--keyword=" + term, "--end", str(end), "--offset", str(offset)]
                    self.more = None
                if cmd in ("messages", "older"):
                    if not group or (cmd == "older" and (not self.page or self.page[0] != group)):
                        self.write("请先选择群读取最近消息，或当前时间范围已读完。")
                        return {"ok": False, "error": "请先选择群读取最近消息，或当前时间范围已读完。"}
                    self.request_group = group
                    args += ["--group=" + group, "--hours", "72"]
                    if cmd == "older":
                        args += ["--end", str(self.page[1]), "--offset", str(self.page[2])]
                    else:
                        self.page = None
                if cmd == "search":
                    if not keyword.strip() or not group:
                        self.write("请选择群并输入关键词。")
                        return {"ok": False, "error": "请选择群并输入关键词。"}
                    args += ["--group=" + group, "--keyword=" + keyword]

            self.busy = True
            self.state = "运行中"
        self.write("开始执行  " + cmd)
        threading.Thread(target=self._worker, args=(args, cmd), daemon=True).start()
        return {"ok": True}

    def _worker(self, args, cmd):
        try:
            from connect import sanitized_env
            env = sanitized_env() if cmd in ("Install", "Remove") else None
            with subprocess.Popen(
                args, creationflags=HIDDEN, stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, encoding="utf8", errors="replace", env=env,
            ) as proc:
                for line in proc.stdout:
                    if cmd in ("Install", "Remove"):
                        continue
                    try:
                        data = json.loads(line)
                        if cmd in ("members", "search-groups") and data.get("下一页") is not None:
                            with self.lock:
                                if self.params:
                                    self.more = (*self.params[:3], data["下一页"], self.params[4])
                        if cmd in ("messages", "older"):
                            with self.lock:
                                self.page = (
                                    (self.request_group, data["截止时间戳"], data["更早偏移"])
                                    if data["更早偏移"] is not None else None
                                )
                            line = "\n".join(
                                f"{r['时间']}  {r['发送人']}  [{r['类型']}]\n{r['内容']}"
                                + ("\n  ↳ " + r["引用"] if r.get("引用") else "")
                                for r in data["消息"]
                            ) or "最近 72 小时没有消息"
                        else:
                            line = json.dumps(data, ensure_ascii=False, indent=2)
                    except ValueError:
                        pass
                    self.write(line.rstrip()[:40000])
                code = proc.wait()
        except OSError:
            self.write("无法启动，请检查 Python 或 PowerShell。")
            code = 1
        with self.lock:
            self.busy = False
            self.state = "就绪"
        self.write("执行完成" if not code else f"{cmd} 未全部完成，退出码 {code}")

    def reader_action(self, payload):
        with self._reader_lock:
            try:
                cfg = json.loads(self.config.read_text(encoding="utf-8-sig"))
                groups = cfg["groups"]
                if not isinstance(groups, dict) or not groups or "reader" not in cfg:
                    return {"ok": False, "error": "请先选择有效的本地配置。"}
            except (OSError, ValueError, TypeError, KeyError):
                return {"ok": False, "error": "请先选择有效的本地配置。"}

            op = payload.get("op", "read")
            group_alias = payload.get("group", "")
            try:
                days = int(payload.get("days", 1) or 1)
            except (ValueError, TypeError):
                return {"ok": False, "error": "天数格式无效。"}
            if not 1 <= days <= 365:
                return {"ok": False, "error": "天数范围无效（1-365）。"}
            kind_label = payload.get("kind", "全部")
            keyword = str(payload.get("keyword", "")).strip()
            row_idx = payload.get("rowIndex")

            if group_alias not in groups:
                return {"ok": False, "error": "请选择有效的授权群聊。"}
            category = TYPES.get(kind_label, TYPES["全部"])
            offset = 0
            row = None

            if op in ("read", "voice"):
                end = int(time.time())
                if op == "voice":
                    category = TYPES["语音"]
                    keyword = ""
                scope = (groups[group_alias], end - days * 86400, end, category, keyword)
            else:
                scope = self._reader_state["scope"]
                if not scope or (scope[0], scope[3], scope[4]) != (groups[group_alias], category, keyword) or (scope[2] - scope[1]) != days * 86400:
                    return {"ok": False, "error": "筛选条件已变化，请先点击「读取 / 搜索」。"}
                if op == "older":
                    offset = self._reader_state["more"]
                    if offset is None:
                        return {"ok": False, "error": "没有更早一页。关键词搜索最多显示上游返回的 30 条结果。"}
                else:
                    try:
                        idx = int(row_idx)
                    except (ValueError, TypeError):
                        return {"ok": False, "error": "请先选择一条消息。"}
                    if not (0 <= idx < len(self._reader_state["rows"])):
                        return {"ok": False, "error": "请先选择一条消息。"}
                    row = self._reader_state["rows"][idx]
                    if op == "file":
                        if row[2] != "file":
                            return {"ok": False, "error": "请选择文件消息。"}
                        offset = self._reader_state["next"] or 0

            chat, begin, end, cat, q = scope
            try:
                with LocalClient(start(cfg["reader"]), set(groups.values()), 90) as client:
                    if op == "file":
                        res = resources(client, chat, begin, end, "file", f"{row[0]}-{row[1]}", cfg.get("attachmentRoot"), offset)
                        self._reader_state["next"] = res.get("next_offset")
                        return {
                            "ok": True,
                            "op": "file",
                            "text": res.get("text") or str(res),
                            "hasNext": bool(self._reader_state["next"]),
                        }
                    rows, more = browse(client, chat, begin, end, cat, q, offset, row[:2] if op == "context" else None, op == "voice")
                    self._reader_state = {"scope": scope, "rows": rows, "more": more, "next": None}
                    formatted = [
                        {
                            "index": i,
                            "time": datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M"),
                            "type": typ,
                            "sender": sender,
                            "preview": body.split("\n")[0][:100],
                            "body": body,
                        }
                        for i, (ts, _ident, typ, sender, body) in enumerate(rows)
                    ]
                    return {"ok": True, "op": op, "rows": formatted, "hasMore": bool(more)}
            except Exception:
                return {"ok": False, "error": "读取失败。请检查连接、群授权、工具支持及时间范围。"}

    def _monitor_loop(self):
        while not self.stop_event.is_set():
            try:
                path = events_path(self.config)
                stamp = path.stat().st_mtime_ns
                if stamp != self.marker:
                    lines = path.read_text(encoding="utf8").splitlines()
                    history = lines[-5:] if self.marker is None else lines[-1:]
                    for line in history:
                        e = json.loads(line)
                        when = datetime.fromtimestamp(e["ts"]).strftime("%m-%d %H:%M")
                        self.write(
                            f"后台 {when}  {LABELS.get(e['status'], '未知')}  检查 {e.get('checked', 0)} 群，失败 {e.get('failed', 0)} 群"
                        )
                    self.marker = stamp
            except (OSError, ValueError, KeyError, TypeError, OverflowError):
                pass
            self.stop_event.wait(3.0)

    def snapshot(self, since=0):
        with self.lock:
            count = min(len(self.logs), max(0, self.log_seq - since))
            delta = self.logs[-count:] if count else []
            return {
                "configName": self.config.name,
                "groups": list(self.groups),
                "busy": self.busy,
                "state": self.state,
                "binding": self.binding,
                "dida": self.dida,
                "hasMore": self.more is not None,
                "hasOlder": self.page is not None,
                "logSeq": self.log_seq,
                "logs": delta,
                "types": list(TYPES.keys()),
            }

    def close(self):
        self.stop_event.set()
        self.remote_stop.set()


def render_studio_html():
    return r"""<!doctype html>
<html lang="zh-CN" data-theme="dark">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>微信记忆 · 本地工作台</title>
<script>try{const t=localStorage.getItem('wm_theme');document.documentElement.dataset.theme=['dark','light'].includes(t)?t:matchMedia('(prefers-color-scheme: dark)').matches?'dark':'light'}catch{}</script>
<style>
  :root {
    color-scheme: light;
    --bg: #eef2f8;
    --glass: rgba(255, 255, 255, 0.66);
    --glass-strong: rgba(255, 255, 255, 0.84);
    --glass-subtle: rgba(255, 255, 255, 0.46);
    --glass-hover: rgba(255, 255, 255, 0.90);
    --glass-border: rgba(255, 255, 255, 0.78);
    --specular: inset 0 1px 0 rgba(255, 255, 255, 0.92), inset 0 -1px 0 rgba(15, 23, 42, 0.03);
    --surface: #ffffff;
    --surface-hover: rgba(15, 23, 42, 0.038);
    --bg-subtle: rgba(15, 23, 42, 0.045);
    --text: #0b1220;
    --text-secondary: #3b475c;
    --muted: #64748b;
    --border: rgba(15, 23, 42, 0.08);
    --border-strong: rgba(15, 23, 42, 0.15);
    --accent: #00a86b;
    --accent-hover: #008f5b;
    --accent-fg: #ffffff;
    --accent-glow: rgba(0, 168, 107, 0.24);
    --accent-soft: rgba(0, 168, 107, 0.12);
    --blue: #007aff;
    --blue-soft: rgba(0, 122, 255, 0.12);
    --ok: #059669;
    --ok-soft: rgba(5, 150, 105, 0.12);
    --warn: #d97706;
    --warn-soft: rgba(217, 119, 6, 0.13);
    --err: #e11d48;
    --err-soft: rgba(225, 29, 72, 0.11);
    --terminal-bg: rgba(12, 18, 30, 0.92);
    --terminal-fg: #e2ecf8;
    --terminal-ts: #7c90ab;
    --shadow-sm: 0 2px 10px rgba(15, 23, 42, 0.045), 0 1px 2px rgba(15, 23, 42, 0.03);
    --shadow-md: 0 14px 36px rgba(15, 23, 42, 0.08), 0 2px 8px rgba(15, 23, 42, 0.04);
    --shadow-lg: 0 24px 64px rgba(15, 23, 42, 0.14);
    --ring: 0 0 0 3px rgba(0, 122, 255, 0.30);
    --radius-sm: 11px;
    --radius-md: 18px;
    --radius-lg: 24px;
    --sidebar-w: 266px;
    --spring: cubic-bezier(0.22, 1, 0.36, 1);
    --font-sans: -apple-system, BlinkMacSystemFont, "SF Pro Display", "SF Pro Text", "PingFang SC", "Microsoft YaHei UI", sans-serif;
    --font-mono: ui-monospace, "SF Mono", "Cascadia Code", Consolas, monospace;
    --orb-1: rgba(0, 122, 255, 0.16);
    --orb-2: rgba(0, 168, 107, 0.14);
    --orb-3: rgba(175, 82, 222, 0.11);
  }

  [data-theme="dark"] {
    color-scheme: dark;
    --bg: #070b14;
    --glass: rgba(18, 25, 40, 0.64);
    --glass-strong: rgba(24, 33, 52, 0.80);
    --glass-subtle: rgba(255, 255, 255, 0.045);
    --glass-hover: rgba(255, 255, 255, 0.085);
    --glass-border: rgba(255, 255, 255, 0.11);
    --specular: inset 0 1px 0 rgba(255, 255, 255, 0.15), inset 0 -1px 0 rgba(0, 0, 0, 0.25);
    --surface: #141c2c;
    --surface-hover: rgba(255, 255, 255, 0.055);
    --bg-subtle: rgba(255, 255, 255, 0.045);
    --text: #f5f7fb;
    --text-secondary: #cbd5e1;
    --muted: #8b9bb4;
    --border: rgba(255, 255, 255, 0.085);
    --border-strong: rgba(255, 255, 255, 0.16);
    --accent: #30d158;
    --accent-hover: #28bd4d;
    --accent-fg: #03220f;
    --accent-glow: rgba(48, 209, 88, 0.28);
    --accent-soft: rgba(48, 209, 88, 0.15);
    --blue: #0a84ff;
    --blue-soft: rgba(10, 132, 255, 0.16);
    --ok: #30d158;
    --ok-soft: rgba(48, 209, 88, 0.15);
    --warn: #ffd60a;
    --warn-soft: rgba(255, 214, 10, 0.15);
    --err: #ff453a;
    --err-soft: rgba(255, 69, 58, 0.16);
    --terminal-bg: rgba(7, 11, 20, 0.82);
    --terminal-fg: #e2ecf8;
    --terminal-ts: #64748b;
    --shadow-sm: 0 2px 12px rgba(0, 0, 0, 0.28);
    --shadow-md: 0 18px 44px rgba(0, 0, 0, 0.42), 0 4px 12px rgba(0, 0, 0, 0.24);
    --shadow-lg: 0 30px 76px rgba(0, 0, 0, 0.60);
    --ring: 0 0 0 3px rgba(10, 132, 255, 0.42);
    --orb-1: rgba(10, 132, 255, 0.20);
    --orb-2: rgba(48, 209, 88, 0.15);
    --orb-3: rgba(191, 90, 242, 0.14);
  }

  * { box-sizing: border-box; }
  html, body { height: 100%; }
  body {
    margin: 0;
    font-family: var(--font-sans);
    font-size: 14px;
    line-height: 1.5;
    background: var(--bg);
    color: var(--text);
    -webkit-font-smoothing: antialiased;
    overflow: hidden;
    transition: background-color 300ms var(--spring), color 220ms ease;
  }

  .ambient { position: fixed; inset: 0; z-index: 0; pointer-events: none; overflow: hidden; }
  .orb { position: absolute; border-radius: 50%; filter: blur(88px); will-change: transform; }
  .orb-1 { width: 520px; height: 520px; top: -150px; left: -100px; background: radial-gradient(circle, var(--orb-1), transparent 70%); animation: driftA 22s ease-in-out infinite alternate; }
  .orb-2 { width: 480px; height: 480px; top: 15%; right: -120px; background: radial-gradient(circle, var(--orb-2), transparent 70%); animation: driftB 26s ease-in-out infinite alternate; }
  .orb-3 { width: 440px; height: 440px; bottom: -140px; left: 32%; background: radial-gradient(circle, var(--orb-3), transparent 70%); animation: driftC 30s ease-in-out infinite alternate; }
  @keyframes driftA { from { transform: translate3d(0,0,0) scale(1); } to { transform: translate3d(44px,32px,0) scale(1.07); } }
  @keyframes driftB { from { transform: translate3d(0,0,0) scale(1); } to { transform: translate3d(-40px,36px,0) scale(1.06); } }
  @keyframes driftC { from { transform: translate3d(0,0,0) scale(1); } to { transform: translate3d(32px,-28px,0) scale(1.08); } }

  button, input, select { font: inherit; color: inherit; }
  :focus-visible { outline: none; box-shadow: var(--ring); }
  ::-webkit-scrollbar { width: 7px; height: 7px; }
  ::-webkit-scrollbar-track { background: transparent; }
  ::-webkit-scrollbar-thumb { background: var(--border-strong); border-radius: 999px; }

  .shell {
    position: relative;
    z-index: 1;
    display: grid;
    grid-template-columns: calc(var(--sidebar-w) + 14px) minmax(0, 1fr);
    height: 100vh;
  }

  .sidebar {
    margin: 14px 0 14px 14px;
    height: calc(100vh - 28px);
    background: var(--glass);
    backdrop-filter: blur(28px) saturate(185%);
    -webkit-backdrop-filter: blur(28px) saturate(185%);
    border: 1px solid var(--glass-border);
    border-radius: var(--radius-lg);
    box-shadow: var(--shadow-md), var(--specular);
    padding: 18px 14px 14px;
    display: flex;
    flex-direction: column;
    gap: 16px;
    overflow-y: auto;
  }

  .brand { display: flex; align-items: center; gap: 12px; padding: 2px 6px; }
  .brand-mark {
    width: 38px; height: 38px; border-radius: 12px;
    background: linear-gradient(145deg, var(--accent), color-mix(in srgb, var(--blue) 60%, var(--accent)));
    color: #fff; display: grid; place-items: center; flex-shrink: 0;
    box-shadow: 0 6px 18px var(--accent-glow), inset 0 1px 0 rgba(255,255,255,0.35);
  }
  .brand-title { font-size: 16px; font-weight: 700; letter-spacing: -0.02em; line-height: 1.2; }
  .brand-sub { font-size: 11px; color: var(--muted); margin-top: 2px; }

  .nav { display: flex; flex-direction: column; gap: 5px; }
  .nav-btn {
    display: flex; align-items: center; gap: 10px; width: 100%;
    padding: 10px 13px; border: 1px solid transparent; border-radius: 13px;
    background: transparent; color: var(--text-secondary);
    cursor: pointer; text-align: left; font-weight: 500;
    transition: all 200ms var(--spring);
  }
  .nav-btn:hover { background: var(--glass-hover); color: var(--text); transform: translateX(2px); }
  .nav-btn:active { transform: scale(0.98); }
  .nav-btn.active {
    background: var(--glass-strong); color: var(--text);
    border-color: var(--glass-border); font-weight: 600;
    box-shadow: var(--shadow-sm), var(--specular);
  }
  .nav-btn.active svg { color: var(--accent); }

  .sb-card {
    padding: 12px; border-radius: 16px;
    background: var(--glass-subtle); border: 1px solid var(--border);
    box-shadow: var(--specular); display: flex; flex-direction: column; gap: 8px;
  }
  .sb-label { font-size: 11px; font-weight: 600; color: var(--muted); text-transform: uppercase; letter-spacing: 0.04em; }
  .sb-text { font-size: 12.5px; color: var(--text); line-height: 1.45; word-break: break-word; }
  .sb-sub { font-size: 11.5px; color: var(--muted); line-height: 1.4; }
  .sb-row { display: grid; grid-template-columns: 1fr 1fr; gap: 6px; }

  .main-wrap {
    display: flex; flex-direction: column; min-width: 0; height: 100vh;
    padding: 14px 16px 14px 14px; gap: 14px;
  }

  .topbar {
    display: flex; align-items: center; justify-content: space-between; gap: 12px;
    padding: 12px 18px; border-radius: var(--radius-md);
    background: var(--glass); backdrop-filter: blur(26px) saturate(185%);
    -webkit-backdrop-filter: blur(26px) saturate(185%);
    border: 1px solid var(--glass-border); box-shadow: var(--shadow-sm), var(--specular);
    flex-shrink: 0;
  }
  .page-title { margin: 0; font-size: 17px; font-weight: 700; letter-spacing: -0.02em; }
  .page-sub { font-size: 12px; color: var(--muted); margin-top: 1px; }
  .toolbar { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }

  .status-pill {
    display: inline-flex; align-items: center; gap: 8px;
    height: 34px; padding: 0 13px; border-radius: 999px;
    background: var(--glass-strong); border: 1px solid var(--glass-border);
    font-size: 12.5px; font-weight: 600; box-shadow: var(--shadow-sm);
  }
  .dot { width: 8px; height: 8px; border-radius: 50%; background: var(--ok); box-shadow: 0 0 0 3px var(--ok-soft); animation: pulse 2.2s ease-in-out infinite; }
  .dot.busy { background: var(--blue); box-shadow: 0 0 0 3px var(--blue-soft); }
  @keyframes pulse { 0%,100% { transform: scale(1); opacity: 1; } 50% { transform: scale(1.22); opacity: 0.78; } }

  .btn {
    display: inline-flex; align-items: center; justify-content: center; gap: 6px;
    height: 34px; padding: 0 15px; border-radius: 999px; border: 1px solid transparent;
    background: linear-gradient(180deg, color-mix(in srgb, var(--accent) 92%, #ffffff), var(--accent));
    color: var(--accent-fg); font-size: 12.5px; font-weight: 600; cursor: pointer; white-space: nowrap;
    box-shadow: 0 4px 14px var(--accent-glow), inset 0 1px 0 rgba(255,255,255,0.35);
    transition: transform 200ms var(--spring), box-shadow 200ms ease, filter 180ms ease, background 180ms ease;
  }
  .btn:hover:not(:disabled) { filter: brightness(1.05); transform: translateY(-1px); }
  .btn:active:not(:disabled) { transform: scale(0.96); }
  .btn:disabled { opacity: 0.5; cursor: not-allowed; }
  .btn-blue {
    background: linear-gradient(180deg, color-mix(in srgb, var(--blue) 88%, #ffffff), var(--blue));
    color: #ffffff; box-shadow: 0 4px 14px var(--blue-soft), inset 0 1px 0 rgba(255,255,255,0.3);
  }
  .btn-secondary {
    background: var(--glass-strong); color: var(--text);
    border-color: var(--glass-border); box-shadow: var(--shadow-sm), var(--specular);
  }
  .btn-secondary:hover:not(:disabled) { background: var(--glass-hover); border-color: var(--border-strong); }
  .btn-danger {
    background: var(--err-soft); color: var(--err);
    border-color: color-mix(in srgb, var(--err) 32%, transparent); box-shadow: none;
  }
  .btn-danger:hover:not(:disabled) { background: var(--err); color: #ffffff; }
  .btn-sm { height: 30px; padding: 0 11px; font-size: 12px; }
  .btn-icon { width: 34px; padding: 0; }

  .input, .select {
    height: 34px; padding: 0 13px; border-radius: var(--radius-sm);
    border: 1px solid var(--border-strong); background: var(--glass-subtle);
    color: var(--text); font-size: 13px;
    transition: border-color 180ms ease, background 180ms ease, box-shadow 180ms ease;
  }
  .input:focus, .select:focus { border-color: var(--blue); background: var(--glass-strong); box-shadow: var(--ring); outline: none; }
  select option { background: var(--surface); color: var(--text); }

  .view { display: none; flex: 1; min-height: 0; flex-direction: column; gap: 14px; }
  .view.active { display: flex; animation: viewIn 300ms var(--spring) both; }
  @keyframes viewIn { from { opacity: 0; transform: translateY(8px) scale(0.994); } to { opacity: 1; transform: translateY(0) scale(1); } }

  .card {
    background: var(--glass); backdrop-filter: blur(26px) saturate(185%);
    -webkit-backdrop-filter: blur(26px) saturate(185%);
    border: 1px solid var(--glass-border); border-radius: var(--radius-md);
    box-shadow: var(--shadow-sm), var(--specular); overflow: hidden;
    display: flex; flex-direction: column;
  }
  .card-head {
    display: flex; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap;
    padding: 12px 16px; border-bottom: 1px solid var(--border); background: var(--glass-subtle);
  }
  .card-body { padding: 14px 16px; }
  .query-row { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
  .query-row + .query-row { margin-top: 10px; }

  .term-dots { display: inline-flex; gap: 6px; margin-right: 6px; }
  .term-dots i { width: 10px; height: 10px; border-radius: 50%; display: block; }
  .terminal {
    flex: 1; min-height: 0; overflow-y: auto; padding: 14px 16px;
    background: var(--terminal-bg); color: var(--terminal-fg);
    font-family: var(--font-mono); font-size: 12.5px; line-height: 1.65;
    white-space: pre-wrap; word-break: break-word;
  }
  .log-line { margin-bottom: 2px; }
  .log-ts { color: var(--terminal-ts); margin-right: 10px; user-select: none; }
  .log-ok { color: #30d158; }
  .log-err { color: #ff6961; }
  mark { background: #f59e0b; color: #070b14; border-radius: 3px; padding: 0 2px; }

  /* Workflow Grid */
  .wf-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(220px, 1fr)); gap: 14px; overflow-y: auto; padding-bottom: 10px; }
  .wf-card {
    padding: 18px; border-radius: var(--radius-md);
    background: var(--glass); backdrop-filter: blur(24px) saturate(180%);
    border: 1px solid var(--glass-border); box-shadow: var(--shadow-sm), var(--specular);
    display: flex; flex-direction: column; gap: 10px;
    transition: transform 240ms var(--spring), box-shadow 240ms ease, background 200ms ease;
  }
  .wf-card:hover { transform: translateY(-3px); background: var(--glass-strong); box-shadow: var(--shadow-md), var(--specular); }
  .wf-title { font-size: 15px; font-weight: 600; }
  .wf-desc { font-size: 12.5px; color: var(--muted); flex: 1; }

  /* Reader Split */
  .reader-split { flex: 1; min-height: 0; display: grid; grid-template-rows: 1.2fr 1fr; gap: 12px; }
  .table-scroll { flex: 1; min-height: 0; overflow: auto; }
  table { width: 100%; border-collapse: collapse; font-size: 13px; }
  th { position: sticky; top: 0; text-align: left; padding: 10px 14px; font-size: 11px; font-weight: 600; color: var(--muted); background: var(--glass-strong); border-bottom: 1px solid var(--border); }
  td { padding: 10px 14px; border-bottom: 1px solid var(--border); cursor: pointer; }
  tbody tr:hover { background: var(--surface-hover); }
  tbody tr.selected { background: var(--blue-soft); }
  .mono { font-family: var(--font-mono); font-size: 12px; font-variant-numeric: tabular-nums; }

  .toast-wrap { position: fixed; right: 20px; bottom: 20px; z-index: 60; display: flex; flex-direction: column; gap: 8px; }
  .toast {
    padding: 11px 16px; border-radius: 14px;
    background: var(--glass-strong); backdrop-filter: blur(26px) saturate(190%);
    border: 1px solid var(--glass-border); box-shadow: var(--shadow-lg), var(--specular);
    font-size: 13px; font-weight: 500; animation: viewIn 260ms var(--spring) both;
  }
</style>
</head>
<body>
<div class="ambient" aria-hidden="true">
  <div class="orb orb-1"></div>
  <div class="orb orb-2"></div>
  <div class="orb orb-3"></div>
</div>

<div class="shell">
  <aside class="sidebar">
    <div class="brand">
      <div class="brand-mark">
        <svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><path d="M12 2L2 7l10 5 10-5-10-5z"/><path d="M2 17l10 5 10-5"/><path d="M2 12l10 5 10-5"/></svg>
      </div>
      <div>
        <div class="brand-title">微信记忆</div>
        <div class="brand-sub">Local Glass Studio</div>
      </div>
    </div>

    <nav class="nav">
      <button class="nav-btn active" data-view="console" onclick="switchView('console')">
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><polyline points="4 17 10 11 4 5"/><line x1="12" y1="19" x2="20" y2="19"/></svg>
        <span>工作台与终端</span>
      </button>
      <button class="nav-btn" data-view="reader" onclick="switchView('reader')">
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/></svg>
        <span>消息阅读器</span>
      </button>
      <button class="nav-btn" data-view="workflows" onclick="switchView('workflows')">
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/></svg>
        <span>只读工作流与调度</span>
      </button>
    </nav>

    <div class="sb-card">
      <div class="sb-label">云端与托管状态</div>
      <div class="sb-text" id="sb-binding">等待检测绑定</div>
      <div class="sb-sub" id="sb-dida">等待检测滴答</div>
      <div class="sb-row">
        <button class="btn btn-secondary btn-sm" type="button" onclick="verifyBinding()">刷新绑定</button>
        <button class="btn btn-blue btn-sm" type="button" onclick="loginCloud()">一键登录云端</button>
      </div>
    </div>

    <div class="sb-card" style="margin-top:auto">
      <div class="sb-label">本机配置</div>
      <div class="sb-text mono" id="sb-config">-</div>
      <div class="sb-row">
        <button class="btn btn-secondary btn-sm" type="button" onclick="chooseConfig()">选择配置</button>
        <button class="btn btn-secondary btn-sm" type="button" onclick="runCmd('check')">检查连接</button>
      </div>
    </div>
  </aside>

  <div class="main-wrap">
    <header class="topbar">
      <div>
        <h1 class="page-title" id="view-title">本地工作台</h1>
        <div class="page-sub" id="view-sub">只读安全模式 · 实时检索群消息、滴答对账与后台状态</div>
      </div>
      <div class="toolbar">
        <div class="status-pill"><span class="dot" id="state-dot"></span><span id="state-label">就绪</span></div>
        <button class="btn btn-secondary btn-sm" type="button" onclick="openUpdates()">应用更新</button>
        <button class="btn btn-sm" type="button" onclick="switchView('reader')">消息阅读器</button>
        <button class="btn btn-secondary btn-icon" type="button" onclick="toggleTheme()" title="切换深浅色">
          <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="5"/><line x1="12" y1="1" x2="12" y2="3"/><line x1="12" y1="21" x2="12" y2="23"/><line x1="4.22" y1="4.22" x2="5.64" y2="5.64"/><line x1="18.36" y1="18.36" x2="19.78" y2="19.78"/><line x1="1" y1="12" x2="3" y2="12"/><line x1="21" y1="12" x2="23" y2="12"/><line x1="4.22" y1="19.78" x2="5.64" y2="18.36"/><line x1="18.36" y1="5.64" x2="19.78" y2="4.22"/></svg>
        </button>
      </div>
    </header>

    <!-- VIEW 1: CONSOLE -->
    <section class="view active" id="view-console">
      <div class="card" style="flex-shrink:0">
        <div class="card-body">
          <div class="query-row">
            <select id="group-sel" class="select" style="min-width:150px"></select>
            <input id="kw-input" class="input" style="flex:1;min-width:180px;border-radius:999px" placeholder="输入关键词搜索最近 24 小时或跨群消息...">
            <button class="btn" type="button" onclick="runCmd('search')">查最近 24 小时</button>
          </div>
          <div class="query-row">
            <button class="btn btn-secondary btn-sm" type="button" onclick="runCmd('messages')">最近消息</button>
            <button class="btn btn-secondary btn-sm" type="button" onclick="runCmd('older')">更早消息</button>
            <button class="btn btn-secondary btn-sm" type="button" onclick="runCmd('members')">查群成员</button>
            <button class="btn btn-secondary btn-sm" type="button" onclick="runCmd('stats')">群消息统计</button>
            <button class="btn btn-secondary btn-sm" type="button" onclick="runCmd('search-groups')">跨群搜索</button>
            <button class="btn btn-secondary btn-sm" type="button" onclick="runCmd('next')">下一页</button>
            <button class="btn btn-secondary btn-sm" type="button" style="margin-left:auto" onclick="runCmd('demo')">运行演示</button>
          </div>
        </div>
      </div>

      <div class="card" style="flex:1;min-height:0">
        <div class="card-head">
          <div style="display:flex;align-items:center">
            <span class="term-dots"><i style="background:#ff5f56"></i><i style="background:#ffbd2e"></i><i style="background:#27c93f"></i></span>
            <strong style="font-size:13.5px">运行终端 · 只读</strong>
          </div>
          <div style="display:flex;align-items:center;gap:8px">
            <input id="log-filter" class="input" style="height:30px;width:190px;border-radius:999px" placeholder="高亮筛选日志..." oninput="renderLogs()">
            <button class="btn btn-secondary btn-sm" type="button" onclick="clearLogs()">清屏</button>
          </div>
        </div>
        <div class="terminal" id="terminal"></div>
      </div>
    </section>

    <!-- VIEW 2: READER -->
    <section class="view" id="view-reader">
      <div class="card" style="flex-shrink:0">
        <div class="card-body">
          <div class="query-row">
            <select id="rd-group" class="select" style="min-width:140px"></select>
            <select id="rd-span" class="select">
              <option value="1">24 小时</option><option value="3">3 天</option><option value="7">7 天</option>
              <option value="30">30 天</option><option value="90">90 天</option><option value="365">365 天</option>
            </select>
            <select id="rd-kind" class="select"></select>
            <input id="rd-kw" class="input" style="flex:1;min-width:160px;border-radius:999px" placeholder="关键词留空可浏览全部消息...">
            <button class="btn" id="rd-go" type="button" onclick="readerRun('read')">读取 / 搜索</button>
          </div>
        </div>
      </div>

      <div class="reader-split">
        <div class="card" style="min-height:0">
          <div class="card-head">
            <span id="rd-status" style="font-size:12.5px;color:var(--muted)">选择群与时间范围后点击「读取 / 搜索」，双击消息可查看上下文。</span>
            <div style="display:flex;gap:6px">
              <button class="btn btn-secondary btn-sm" type="button" onclick="readerRun('older')">更早消息</button>
              <button class="btn btn-secondary btn-sm" type="button" onclick="readerRun('context')">查看上下文</button>
              <button class="btn btn-secondary btn-sm" type="button" onclick="readerRun('file')">文件预览</button>
              <button class="btn btn-secondary btn-sm" type="button" onclick="readerRun('voice')">转写语音</button>
            </div>
          </div>
          <div class="table-scroll">
            <table>
              <thead><tr><th style="width:145px">时间</th><th style="width:82px">类型</th><th style="width:130px">发送人</th><th>内容预览</th></tr></thead>
              <tbody id="rd-body"><tr><td colspan="4" style="text-align:center;color:var(--muted);padding:34px">暂无消息</td></tr></tbody>
            </table>
          </div>
        </div>
        <div class="card" style="min-height:0">
          <div class="card-head"><strong style="font-size:13px">消息详情</strong></div>
          <div class="terminal" id="rd-detail" style="font-family:var(--font-sans);font-size:13.5px">点击上方任意消息查看完整正文或上下文。</div>
        </div>
      </div>
    </section>

    <!-- VIEW 3: WORKFLOWS -->
    <section class="view" id="view-workflows">
      <div class="wf-grid">
        <div class="wf-card"><div class="wf-title">运行演示</div><div class="wf-desc">无需登录与配置，快速验证本地只读解析链路。</div><button class="btn btn-sm" onclick="runAndShow('demo')">立即运行</button></div>
        <div class="wf-card"><div class="wf-title">消息预览</div><div class="wf-desc">汇总各授权群近期重要消息与候选通知。</div><button class="btn btn-secondary btn-sm" onclick="runAndShow('preview')">执行预览</button></div>
        <div class="wf-card"><div class="wf-title">滴答对账</div><div class="wf-desc">只读比对群通知与滴答清单已有任务，不修改任务。</div><button class="btn btn-secondary btn-sm" onclick="runAndShow('audit')">开始对账</button></div>
        <div class="wf-card"><div class="wf-title">通知复核</div><div class="wf-desc">生成待人工确认的群通知复核计划。</div><button class="btn btn-secondary btn-sm" onclick="runAndShow('plan')">生成复核</button></div>
        <div class="wf-card"><div class="wf-title">调度状态</div><div class="wf-desc">查看 Windows 后台只读对账计划任务与上次执行状态。</div><button class="btn btn-secondary btn-sm" onclick="runAndShow('status')">查看状态</button></div>
        <div class="wf-card"><div class="wf-title">检查连接与工具</div><div class="wf-desc">验证本机微信读取、滴答连接与 Cloudflare 绑定状态。</div><button class="btn btn-secondary btn-sm" onclick="runAndShow('check')">开始检查</button></div>
        <div class="wf-card"><div class="wf-title">启用静默调度</div><div class="wf-desc">启用或恢复后台定时只读同步计划任务。</div><button class="btn btn-blue btn-sm" onclick="confirmSchedule('Install')">启用调度</button></div>
        <div class="wf-card"><div class="wf-title">停用静默调度</div><div class="wf-desc">暂停或停用后台只读同步计划任务（云端查询独立运行）。</div><button class="btn btn-danger btn-sm" onclick="confirmSchedule('Remove')">停用调度</button></div>
      </div>
    </section>
  </div>
</div>

<div class="toast-wrap" id="toast-wrap"></div>

<script>
const TOK = new URLSearchParams(location.hash.slice(1)).get('tok') || '';
if (location.hash) history.replaceState(null, '', location.pathname);
const root = document.documentElement;
let logSeq = 0, allLogs = [], rdRows = [], rdSelected = null, groupsKey = '', typesReady = false;

function toggleTheme() {
  const next = root.dataset.theme === 'dark' ? 'light' : 'dark';
  root.dataset.theme = next;
  try { localStorage.setItem('wm_theme', next); } catch {}
}

function toast(msg) {
  const w = document.getElementById('toast-wrap');
  const el = document.createElement('div');
  el.className = 'toast';
  el.textContent = msg;
  w.appendChild(el);
  setTimeout(() => { el.style.opacity = '0'; el.style.transition = 'opacity 220ms'; setTimeout(() => el.remove(), 240); }, 3000);
}

function esc(s) { return String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])); }

const META = {
  console: ['本地工作台', '只读安全模式 · 实时检索群消息、滴答对账与后台状态'],
  reader: ['消息阅读器', '按群聊、时间范围与消息类型浏览正文、上下文与语音转写'],
  workflows: ['只读工作流与调度', '一键执行演示、预览、滴答对账、通知复核与后台任务管理'],
};

function switchView(name) {
  document.querySelectorAll('.view').forEach(v => v.classList.toggle('active', v.id === 'view-' + name));
  document.querySelectorAll('.nav-btn').forEach(b => b.classList.toggle('active', b.dataset.view === name));
  const [t, s] = META[name] || META.console;
  document.getElementById('view-title').textContent = t;
  document.getElementById('view-sub').textContent = s;
}

async function api(path, body = null) {
  const res = await fetch(path, {
    signal: body === null && typeof AbortSignal.timeout === 'function' ? AbortSignal.timeout(6000) : undefined,
    method: body === null ? 'GET' : 'POST',
    headers: { 'X-WM-Token': TOK, 'Content-Type': 'application/json' },
    body: body === null ? undefined : JSON.stringify(body),
  });
  const result = await res.json();
  if (body !== null) wakePoll();
  return result;
}

function renderLogs() {
  const box = document.getElementById('terminal');
  const q = document.getElementById('log-filter').value.trim();
  const re = q ? new RegExp('(' + q.replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + ')', 'gi') : null;
  const nearBottom = box.scrollHeight - box.scrollTop - box.clientHeight < 60;
  box.innerHTML = allLogs.map(item => {
    let txt = esc(item.text);
    if (re) txt = txt.replace(re, '<mark>$1</mark>');
    const cls = item.level === 'ok' ? 'log-ok' : (item.level === 'err' ? 'log-err' : '');
    return '<div class="log-line"><span class="log-ts">' + esc(item.ts) + '</span><span class="' + cls + '">' + txt + '</span></div>';
  }).join('');
  if (nearBottom) box.scrollTop = box.scrollHeight;
}

let pollTimer, polling = false, pendingWake = false, idleDelay = 350;
function wakePoll() {
  idleDelay = 350;
  if (polling) { pendingWake = true; return; }
  clearTimeout(pollTimer);
  pollTimer = setTimeout(poll, 0);
}
document.addEventListener('visibilitychange', wakePoll);
async function poll() {
  polling = true;
  try {
    const s = await api('/api/state?since=' + logSeq);
    idleDelay = s.busy || s.logs.length ? 350 : Math.min(2500, idleDelay * 2);
    document.getElementById('sb-binding').textContent = s.binding;
    document.getElementById('sb-dida').textContent = s.dida;
    document.getElementById('sb-config').textContent = s.configName;
    document.getElementById('state-label').textContent = s.state;
    document.getElementById('state-dot').className = 'dot' + (s.busy ? ' busy' : '');
    const gk = s.groups.join('\u0000');
    if (gk !== groupsKey) {
      groupsKey = gk;
      const opts = s.groups.map(g => '<option value="' + esc(g) + '">' + esc(g) + '</option>').join('') || '<option value="">未加载群</option>';
      document.getElementById('group-sel').innerHTML = opts;
      document.getElementById('rd-group').innerHTML = opts;
    }
    if (!typesReady && s.types && s.types.length) {
      typesReady = true;
      document.getElementById('rd-kind').innerHTML = s.types.map(t => '<option value="' + esc(t) + '">' + esc(t) + '</option>').join('');
    }
    if (s.logs && s.logs.length) {
      allLogs.push(...s.logs);
      if (allLogs.length > 2000) allLogs = allLogs.slice(-1500);
      logSeq = s.logSeq;
      renderLogs();
    }
  } catch { idleDelay = Math.min(5000, idleDelay * 2); }
  polling = false;
  pollTimer = setTimeout(poll, pendingWake ? 0 : document.hidden ? 5000 : idleDelay);
  pendingWake = false;
}

async function runCmd(cmd) {
  const r = await api('/api/run', {
    cmd,
    group: document.getElementById('group-sel').value,
    keyword: document.getElementById('kw-input').value,
  });
  if (!r.ok && r.error) toast(r.error);
}
function runAndShow(cmd) { switchView('console'); runCmd(cmd); }
function confirmSchedule(cmd) {
  if (confirm(cmd === 'Install' ? '确认启用或恢复微信与滴答静默同步计划？' : '确认暂停或停用微信与滴答静默同步计划？')) {
    runAndShow(cmd);
  }
}
async function openUpdates() {
  const r = await api('/api/updates', {});
  if (!r.ok) toast(r.error);
}
async function verifyBinding() { await api('/api/verify', {}); toast('正在刷新绑定状态…'); }
async function loginCloud() { await api('/api/login', {}); toast('正在打开云端管理页…'); }
async function chooseConfig() {
  const r = await api('/api/choose-config', {});
  if (r.ok && r.changed) { allLogs = []; logSeq = 0; renderLogs(); toast('已切换配置：' + r.configName); }
  else if (!r.ok && r.error) toast(r.error);
}
async function clearLogs() { await api('/api/clear', {}); allLogs = []; renderLogs(); }

async function readerRun(op) {
  const btn = document.getElementById('rd-go');
  const st = document.getElementById('rd-status');
  btn.disabled = true;
  st.textContent = '正在读取本机服务…';
  try {
    const r = await api('/api/reader', {
      op,
      group: document.getElementById('rd-group').value,
      days: Number(document.getElementById('rd-span').value),
      kind: document.getElementById('rd-kind').value,
      keyword: document.getElementById('rd-kw').value,
      rowIndex: rdSelected,
    });
    if (!r.ok) { st.textContent = r.error || '读取失败'; toast(st.textContent); return; }
    if (r.op === 'file') {
      document.getElementById('rd-detail').textContent = r.text;
      st.textContent = r.hasNext ? '继续点击「文件预览」读取下一段' : '文件预览结束';
      return;
    }
    rdRows = r.rows || [];
    rdSelected = null;
    document.getElementById('rd-detail').textContent = rdRows.length ? '点击上方消息查看详情。' : '当前条件下没有消息。';
    document.getElementById('rd-body').innerHTML = rdRows.map(row =>
      '<tr data-idx="' + row.index + '" onclick="selectRow(' + row.index + ')" ondblclick="selectRow(' + row.index + ');readerRun(\'context\')">' +
      '<td class="mono">' + esc(row.time) + '</td><td>' + esc(row.type) + '</td><td>' + esc(row.sender) + '</td><td>' + esc(row.preview) + '</td></tr>'
    ).join('') || '<tr><td colspan="4" style="text-align:center;color:var(--muted);padding:34px">没有匹配消息</td></tr>';
    st.textContent = '本页 ' + rdRows.length + ' 条 · 新到旧' + (r.hasMore ? ' · 可继续读取更早消息' : '');
  } finally {
    btn.disabled = false;
  }
}

function selectRow(idx) {
  rdSelected = idx;
  document.querySelectorAll('#rd-body tr').forEach(tr => tr.classList.toggle('selected', Number(tr.dataset.idx) === idx));
  const row = rdRows[idx];
  if (row) document.getElementById('rd-detail').textContent = row.body;
}

document.getElementById('kw-input').addEventListener('keydown', e => { if (e.key === 'Enter') runCmd('search'); });
document.getElementById('rd-kw').addEventListener('keydown', e => { if (e.key === 'Enter') readerRun('read'); });
window.addEventListener('pagehide', () => {
  try { navigator.sendBeacon('/api/close?tok=' + encodeURIComponent(TOK)); } catch {}
});
poll();
</script>
</body>
</html>"""


def _find_chromium():
    candidates = [
        Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Microsoft/Edge/Application/msedge.exe",
        Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Microsoft/Edge/Application/msedge.exe",
        Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Google/Chrome/Application/chrome.exe",
        Path(os.environ.get("LOCALAPPDATA", "")) / "Google/Chrome/Application/chrome.exe",
    ]
    for path in candidates:
        if path.is_file():
            return str(path)
    return shutil.which("msedge") or shutil.which("chrome")


def make_handler(studio, token):
    html_bytes = render_studio_html().encode("utf-8")

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, _fmt, *_args):
            return

        def _send(self, code, body, ctype="application/json; charset=utf-8"):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'",
            )
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _valid_host(self):
            host = (self.headers.get("Host") or "").strip().lower()
            port = self.server.server_address[1]
            return host in (f"127.0.0.1:{port}", f"localhost:{port}")

        def _authed(self):
            got = self.headers.get("X-WM-Token", "")
            return bool(got) and hmac.compare_digest(got, token)

        def _read_json(self):
            raw_len = self.headers.get("Content-Length", "0") or "0"
            try:
                length = int(raw_len)
            except ValueError as exc:
                raise ValueError("invalid_content_length") from exc
            if length < 0 or length > 65536:
                raise ValueError("invalid_content_length")
            raw = self.rfile.read(length) if length else b"{}"
            try:
                parsed = json.loads(raw.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                raise ValueError("invalid_json") from exc
            if not isinstance(parsed, dict):
                raise ValueError("invalid_json")
            return parsed

        def do_GET(self):
            if not self._valid_host():
                return self._send(403, b'{"ok":false,"error":"forbidden_host"}')
            if self.path == "/" or self.path.startswith("/?"):
                return self._send(200, html_bytes, "text/html; charset=utf-8")
            if self.path.startswith("/api/state"):
                if not self._authed():
                    return self._send(401, b'{"ok":false,"error":"unauthorized"}')
                studio.last_heartbeat = time.monotonic()
                since = 0
                if "since=" in self.path:
                    try:
                        since = int(self.path.split("since=", 1)[1].split("&", 1)[0])
                    except ValueError:
                        since = 0
                return self._send(200, json.dumps(studio.snapshot(since), ensure_ascii=False).encode("utf-8"))
            self._send(404, b'{"ok":false,"error":"not_found"}')

        def do_POST(self):
            if not self._valid_host():
                return self._send(403, b'{"ok":false,"error":"forbidden_host"}')
            if self.path.startswith("/api/close"):
                qtok = self.path.split("tok=", 1)[1].split("&", 1)[0] if "tok=" in self.path else ""
                if qtok and hmac.compare_digest(qtok, token):
                    studio.stop_event.set()
                    return self._send(200, b'{"ok":true}')
                return self._send(401, b'{"ok":false}')
            if not self._authed():
                return self._send(401, b'{"ok":false,"error":"unauthorized"}')
            studio.last_heartbeat = time.monotonic()
            try:
                data = self._read_json()
            except ValueError as exc:
                return self._send(400, json.dumps({"ok": False, "error": str(exc)}).encode("utf-8"))
            if self.path == "/api/verify":
                studio.verify()
                res = {"ok": True}
            elif self.path == "/api/updates":
                res = studio.open_updates()
            elif self.path == "/api/login":
                res = studio.login_cloud()
            elif self.path == "/api/clear":
                studio.clear_logs()
                res = {"ok": True}
            elif self.path == "/api/choose-config":
                res = studio.choose_config_dialog()
            elif self.path == "/api/run":
                res = studio.start_command(data.get("cmd", ""), data.get("group", ""), data.get("keyword", ""))
            elif self.path == "/api/reader":
                res = studio.reader_action(data)
            else:
                return self._send(404, b'{"ok":false,"error":"not_found"}')
            self._send(200, json.dumps(res, ensure_ascii=False).encode("utf-8"))

    return Handler


class _StudioServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def launch_studio(config_path=None):
    token = secrets.token_urlsafe(32)
    studio = StudioState(config_path)
    server = _StudioServer(("127.0.0.1", 0), make_handler(studio, token))
    port = server.server_address[1]
    url = f"http://127.0.0.1:{port}/#tok={token}"
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    browser = _find_chromium()
    try:
        if browser:
            subprocess.Popen(
                [
                    browser,
                    f"--app={url}",
                    "--window-size=1240,780",
                ],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            started = time.monotonic()
            connected = False
            while not studio.stop_event.wait(1.0):
                if studio.last_heartbeat > started + 0.5:
                    connected = True
                if connected and (time.monotonic() - studio.last_heartbeat > 90.0):
                    break
                if not connected and (time.monotonic() - started > 45.0):
                    break
        else:
            webbrowser.open(url)
            while not studio.stop_event.is_set() and (time.monotonic() - studio.last_heartbeat < 90.0):
                studio.stop_event.wait(1.0)
    finally:
        studio.close()
        server.shutdown()
        server.server_close()
