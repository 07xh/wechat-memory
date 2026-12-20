"""Desktop console for the read-only commands."""
from datetime import datetime
import json
from pathlib import Path
import queue
import re
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from tkinter.scrolledtext import ScrolledText

from apple_ui import (
    FONT_FAMILY,
    MONO_FAMILY,
    THEMES,
    GlassCard,
    PillButton,
    StatusPill,
    apply_window_glass,
    configure_ttk_styles,
    draw_rounded_rect,
    enable_hidpi,
    make_entry,
    sc,
)
from background import events_path
from binding import open_console, cloud_status, dida_status, DEFAULT_CFG
from cloud_link import start_remote, managed, poll_health
from reader_ui import open_reader
from setup_ui import editor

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


import group_names

class Console:
    def __init__(self, root):
        self.root = root
        self.theme_name = "dark"
        self.palette = THEMES[self.theme_name]
        p = self.palette

        root.title("微信记忆  ·  本地工作台")
        win_w = min(sc(root, 1140), max(960, root.winfo_screenwidth() - 80))
        win_h = min(sc(root, 720), max(620, root.winfo_screenheight() - 90))
        root.geometry(f"{win_w}x{win_h}")
        root.minsize(min(sc(root, 960), win_w), min(sc(root, 600), win_h))
        root.configure(bg=p["bg"])
        root.option_add("*Font", f"{{{FONT_FAMILY}}} 10")
        configure_ttk_styles(root, p)

        self.config = Path.home() / "wechat-memory-local.json"
        self.bus = queue.Queue()
        self.busy = False
        self.marker = None
        self.state = tk.StringVar(value="就绪")
        self.name = tk.StringVar()
        self.binding = tk.StringVar(value="等待检测绑定")
        self.dida = tk.StringVar(value="等待检测滴答")
        self.responses = queue.Queue()
        self.generation = 0
        self.page = None
        self.more = None

        self._cards = []
        self._buttons = []
        self._themed_frames = []
        self._themed_labels = []
        self._entry_wraps = []

        gap = sc(root, 14)
        sm = sc(root, 8)
        xs = sc(root, 6)

        # Root shell: Sidebar + Main Workspace
        self.shell = tk.Frame(root, bg=p["bg"])
        self.shell.pack(fill="both", expand=True, padx=gap, pady=gap)
        self._themed_frames.append((self.shell, "bg"))

        # --- LEFT FROSTED SIDEBAR ---
        self.sidebar_card = GlassCard(self.shell, p, pad=(14, 14), bg_key="sidebar", width=264)
        self.sidebar_card.pack(side="left", fill="y", padx=(0, gap))
        self.sidebar_card.pack_propagate(False)
        self._cards.append(self.sidebar_card)
        sb = self.sidebar_card.inner

        # Brand Header
        brand_row = tk.Frame(sb, bg=p["sidebar"])
        brand_row.pack(fill="x", pady=(0, gap))
        self._themed_frames.append((brand_row, "sidebar"))

        icon_sz = sc(root, 38)
        self.brand_icon = tk.Canvas(brand_row, width=icon_sz, height=icon_sz, bg=p["sidebar"], highlightthickness=0, bd=0)
        self.brand_icon.pack(side="left", padx=(0, sc(root, 10)))
        self._draw_brand_icon()

        brand_text = tk.Frame(brand_row, bg=p["sidebar"])
        brand_text.pack(side="left", fill="x", expand=True)
        self._themed_frames.append((brand_text, "sidebar"))
        self._add_label(brand_text, text="微信记忆", bg_key="sidebar", fg_key="text", font=(FONT_FAMILY, 13, "bold")).pack(anchor="w")
        self._add_label(brand_text, text="Local Control Studio", bg_key="sidebar", fg_key="muted", font=(FONT_FAMILY, 8)).pack(anchor="w")

        wrap_w = sc(root, 206)

        # Cloud & Binding Section
        self._add_label(sb, text="连接与托管状态", bg_key="sidebar", fg_key="muted", font=(FONT_FAMILY, 8, "bold")).pack(anchor="w", pady=(0, xs))
        bind_card = GlassCard(sb, p, pad=(10, 10), bg_key="card_alt")
        bind_card.pack(fill="x", pady=(0, sc(root, 12)))
        self._cards.append(bind_card)
        bi = bind_card.inner

        self._add_label(bi, textvariable=self.binding, bg_key="card_alt", fg_key="text", font=(FONT_FAMILY, 9), wraplength=wrap_w, justify="left").pack(anchor="w")
        self._add_label(bi, textvariable=self.dida, bg_key="card_alt", fg_key="text_sec", font=(FONT_FAMILY, 8), wraplength=wrap_w, justify="left").pack(anchor="w", pady=(sc(root, 4), sm))

        bind_btns = tk.Frame(bi, bg=p["card_alt"])
        bind_btns.pack(fill="x")
        self._themed_frames.append((bind_btns, "card_alt"))
        bind_btns.columnconfigure(0, weight=1, uniform="b")
        bind_btns.columnconfigure(1, weight=1, uniform="b")
        self._add_button(bind_btns, "刷新绑定", self.verify, variant="glass", height=28, font_size=8, parent_bg_key="card_alt").grid(row=0, column=0, sticky="ew", padx=(0, xs // 2))
        self.login_button = self._add_button(
            bind_btns, "一键登录云端", self.login,
            variant="accent", height=28, font_size=8, bold=True, parent_bg_key="card_alt",
        )
        self.login_button.grid(row=0, column=1, sticky="ew", padx=(xs // 2, 0))

        self._add_button(bind_btns, "同步群名", self.refresh_names, variant="glass", height=28,
                         font_size=8, parent_bg_key="card_alt").grid(row=1,column=0,columnspan=2,sticky="ew",pady=(xs,0))

        # Config Section
        self._add_label(sb, text="本机配置", bg_key="sidebar", fg_key="muted", font=(FONT_FAMILY, 8, "bold")).pack(anchor="w", pady=(0, xs))
        cfg_card = GlassCard(sb, p, pad=(10, 10), bg_key="card_alt")
        cfg_card.pack(fill="x", pady=(0, sc(root, 12)))
        self._cards.append(cfg_card)
        ci = cfg_card.inner

        self._add_label(ci, textvariable=self.name, bg_key="card_alt", fg_key="text", font=(MONO_FAMILY, 9), wraplength=wrap_w, justify="left").pack(anchor="w", pady=(0, sm))
        cfg_row1 = tk.Frame(ci, bg=p["card_alt"])
        cfg_row1.pack(fill="x", pady=(0, xs))
        self._themed_frames.append((cfg_row1, "card_alt"))
        cfg_row1.columnconfigure(0, weight=1, uniform="c")
        cfg_row1.columnconfigure(1, weight=1, uniform="c")
        self._add_button(cfg_row1, "选择配置", self.choose, variant="glass", height=28, font_size=8, parent_bg_key="card_alt").grid(row=0, column=0, sticky="ew", padx=(0, xs // 2))
        self._add_button(cfg_row1, "新建配置", lambda: editor(self), variant="glass", height=28, font_size=8, parent_bg_key="card_alt").grid(row=0, column=1, sticky="ew", padx=(xs // 2, 0))
        self._add_button(ci, "检查连接与工具", lambda: self.start("check"), variant="glass", height=28, font_size=8, parent_bg_key="card_alt").pack(fill="x")

        # Quick Operations Section
        self._add_label(sb, text="只读工作流", bg_key="sidebar", fg_key="muted", font=(FONT_FAMILY, 8, "bold")).pack(anchor="w", pady=(0, xs))
        for label, cmd in [
            ("运行演示", "demo"),
            ("消息预览", "preview"),
            ("滴答对账", "audit"),
            ("通知复核", "plan"),
            ("调度状态", "status"),
        ]:
            self._add_button(
                sb, label, lambda c=cmd: self.start(c),
                variant="nav", height=32, font_size=9, parent_bg_key="sidebar", align="left",
            ).pack(fill="x", pady=sc(root, 2))

        sched_row = tk.Frame(sb, bg=p["sidebar"])
        sched_row.pack(fill="x", side="bottom", pady=(sm, 0))
        self._themed_frames.append((sched_row, "sidebar"))
        sched_row.columnconfigure(0, weight=1, uniform="s")
        sched_row.columnconfigure(1, weight=1, uniform="s")
        self._add_button(sched_row, "启用调度", lambda: self.start("Install"), variant="glass", height=30, font_size=8, parent_bg_key="sidebar").grid(row=0, column=0, sticky="ew", padx=(0, xs // 2))
        self._add_button(sched_row, "停用调度", lambda: self.start("Remove"), variant="danger", height=30, font_size=8, parent_bg_key="sidebar").grid(row=0, column=1, sticky="ew", padx=(xs // 2, 0))

        # --- RIGHT MAIN WORKSPACE ---
        self.main_area = tk.Frame(self.shell, bg=p["bg"])
        self.main_area.pack(side="left", fill="both", expand=True)
        self._themed_frames.append((self.main_area, "bg"))

        # Top Header Bar
        header = tk.Frame(self.main_area, bg=p["bg"])
        header.pack(fill="x", pady=(0, sc(root, 12)))
        self._themed_frames.append((header, "bg"))

        hdr_left = tk.Frame(header, bg=p["bg"])
        hdr_left.pack(side="left")
        self._themed_frames.append((hdr_left, "bg"))
        self._add_label(hdr_left, text="本地工作台", bg_key="bg", fg_key="text", font=(FONT_FAMILY, 16, "bold")).pack(anchor="w")
        self._add_label(hdr_left, text="只读安全模式 · 实时检索群消息与滴答对账", bg_key="bg", fg_key="muted", font=(FONT_FAMILY, 9)).pack(anchor="w")

        hdr_right = tk.Frame(header, bg=p["bg"])
        hdr_right.pack(side="right", anchor="center")
        self._themed_frames.append((hdr_right, "bg"))

        self._add_button(hdr_right, "应用更新", self.open_updates, variant="glass",
                         height=32, font_size=9, parent_bg_key="bg").pack(side="right", padx=(sm, 0))
        self.theme_btn = self._add_button(
            hdr_right, "浅色外观", self.toggle_theme,
            variant="glass", height=32, font_size=9, parent_bg_key="bg",
        )
        self.theme_btn.pack(side="right")

        self._add_button(
            hdr_right, "消息阅读器", lambda: open_reader(self),
            variant="primary", height=32, font_size=9, bold=True, parent_bg_key="bg",
        ).pack(side="right", padx=(0, sm))

        self.status_pill = StatusPill(hdr_right, self.state, p, parent_bg=p["bg"], height=32)
        self.status_pill.pack(side="right", padx=(0, sm))

        # Interactive Query Glass Card
        query_card = GlassCard(self.main_area, p, pad=(14, 12), bg_key="card")
        query_card.pack(fill="x", pady=(0, sc(root, 12)))
        self._cards.append(query_card)
        qi = query_card.inner

        q_row1 = tk.Frame(qi, bg=p["card"])
        q_row1.pack(fill="x", pady=(0, sc(root, 10)))
        self._themed_frames.append((q_row1, "card"))

        self.group = ttk.Combobox(q_row1, state="readonly", width=15, style="Glass.TCombobox")
        self.group.pack(side="left", padx=(0, sm))

        self._add_button(
            q_row1, "查最近 24 小时", lambda: self.start("search"),
            variant="primary", height=32, font_size=9, bold=True, parent_bg_key="card",
        ).pack(side="right")

        kw_wrap, self.keyword = make_entry(q_row1, p)
        kw_wrap.pack(side="left", fill="x", expand=True, padx=(0, sm))
        self.keyword.bind("<Return>", lambda _: self.start("search"))
        self._entry_wraps.append((kw_wrap, self.keyword))

        q_row2 = tk.Frame(qi, bg=p["card"])
        q_row2.pack(fill="x")
        self._themed_frames.append((q_row2, "card"))
        for label, cmd in [
            ("最近消息", "messages"),
            ("更早消息", "older"),
            ("查群成员", "members"),
            ("群消息统计", "stats"),
            ("跨群搜索", "search-groups"),
            ("下一页", "next"),
        ]:
            self._add_button(
                q_row2, label, lambda c=cmd: self.start(c),
                variant="glass", height=30, font_size=8, parent_bg_key="card",
            ).pack(side="left", padx=(0, xs))

        # Terminal Glass Card
        term_card = GlassCard(self.main_area, p, pad=(14, 12), bg_key="card")
        term_card.pack(fill="both", expand=True)
        self._cards.append(term_card)
        ti = term_card.inner

        term_bar = tk.Frame(ti, bg=p["card"])
        term_bar.pack(fill="x", pady=(0, sc(root, 10)))
        self._themed_frames.append((term_bar, "card"))

        self.term_dots = tk.Canvas(term_bar, width=sc(root, 52), height=sc(root, 18), bg=p["card"], highlightthickness=0, bd=0)
        self.term_dots.pack(side="left", padx=(0, sm))
        self._draw_term_dots()

        self._add_label(term_bar, text="运行终端  ·  只读", bg_key="card", fg_key="text_sec", font=(FONT_FAMILY, 9, "bold")).pack(side="left")

        self._add_button(term_bar, "清屏", self.clear, variant="glass", height=28, font_size=8, parent_bg_key="card").pack(side="right")
        self._add_button(term_bar, "搜日志", self.find_log, variant="glass", height=28, font_size=8, parent_bg_key="card").pack(side="right", padx=(0, xs))

        lf_wrap, self.log_filter = make_entry(term_bar, p, width=16)
        lf_wrap.pack(side="right", padx=(0, xs))
        self.log_filter.bind("<Return>", lambda _: self.find_log())
        self._entry_wraps.append((lf_wrap, self.log_filter))

        self.log_frame = tk.Frame(ti, bg=p["divider"], bd=0, highlightthickness=0)
        self.log_frame.pack(fill="both", expand=True)
        self._themed_frames.append((self.log_frame, "divider"))

        self.log = ScrolledText(
            self.log_frame,
            wrap="word",
            bg=p["terminal_bg"],
            fg=p["terminal_fg"],
            insertbackground=p["terminal_fg"],
            selectbackground=p["blue"],
            selectforeground="#ffffff",
            padx=sc(root, 14),
            pady=sc(root, 12),
            font=(MONO_FAMILY, 10),
            state="disabled",
            relief="flat",
            bd=0,
        )
        self.log.pack(fill="both", expand=True, padx=1, pady=1)
        self._configure_log_tags()

        self.remote_stop = threading.Event()
        self.refresh()
        self.poll()
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.after(20, lambda: apply_window_glass(self.root, self.theme_name))

    def _draw_brand_icon(self):
        c = self.brand_icon
        p = self.palette
        w = int(c["width"])
        c.configure(bg=p["sidebar"])
        c.delete("all")
        draw_rounded_rect(c, 1, 1, w - 1, w - 1, int(w * 0.3), fill=p["accent"], outline=p["accent_hover"], width=1)
        cx, cy = w / 2, w / 2
        dx, dy = w * 0.25, w * 0.13
        c.create_polygon(cx, cy - dy * 1.9, cx + dx, cy - dy * 0.7, cx, cy + dy * 0.5, cx - dx, cy - dy * 0.7, fill="", outline="#ffffff", width=max(1.5, w * 0.05))
        c.create_line(cx - dx, cy + dy * 0.3, cx, cy + dy * 1.4, cx + dx, cy + dy * 0.3, fill="#ffffff", width=max(1.5, w * 0.05))
        c.create_line(cx - dx, cy + dy * 1.2, cx, cy + dy * 2.3, cx + dx, cy + dy * 1.2, fill="#ffffff", width=max(1.5, w * 0.05))

    def _draw_term_dots(self):
        c = self.term_dots
        h = int(c["height"])
        d = max(8, int(h * 0.62))
        y0 = (h - d) / 2
        step = int(d * 1.55)
        c.configure(bg=self.palette["card"])
        c.delete("all")
        for idx, col in enumerate(("#ff5f56", "#ffbd2e", "#27c93f")):
            x = 4 + idx * step
            c.create_oval(x, y0, x + d, y0 + d, fill=col, outline="")

    def _configure_log_tags(self):
        p = self.palette
        self.log.tag_config("ts", foreground=p["terminal_ts"])
        self.log.tag_config("ok", foreground=p["ok"])
        self.log.tag_config("err", foreground=p["err"])
        self.log.tag_config("match", background=p["match_bg"], foreground=p["match_fg"])

    def _add_label(self, parent, bg_key, fg_key, **kwargs):
        lbl = tk.Label(parent, bg=self.palette[bg_key], fg=self.palette[fg_key], **kwargs)
        self._themed_labels.append((lbl, bg_key, fg_key))
        return lbl

    def _add_button(self, parent, text, command, variant="glass", height=32, width=None, font_size=9, bold=False, parent_bg_key="card", align="center"):
        btn = PillButton(
            parent, text=text, command=command, palette=self.palette,
            variant=variant, height=height, width=width, font_size=font_size,
            bold=bold, parent_bg=self.palette[parent_bg_key], align=align,
        )
        self._buttons.append((btn, parent_bg_key))
        return btn

    def open_updates(self):
        if self.busy:
            messagebox.showinfo("应用更新", "请先等待当前操作完成。")
            return
        self.busy = True
        self.state.set("应用更新")

        def worker():
            try:
                from updater import launch
                launch()
            except (ImportError, OSError, subprocess.SubprocessError):
                self.bus.put((1, "应用更新"))
            else:
                self.bus.put((0, "应用更新"))
        threading.Thread(target=worker, daemon=True).start()

    def toggle_theme(self):
        self.theme_name = "light" if self.theme_name == "dark" else "dark"
        self.palette = THEMES[self.theme_name]
        p = self.palette
        self.root.configure(bg=p["bg"])
        configure_ttk_styles(self.root, p)
        apply_window_glass(self.root, self.theme_name)
        for frame, bg_key in self._themed_frames:
            frame.configure(bg=p[bg_key])
        for card in self._cards:
            card.apply_theme(p)
        for lbl, bg_key, fg_key in self._themed_labels:
            lbl.configure(bg=p[bg_key], fg=p[fg_key])
        for btn, parent_bg_key in self._buttons:
            btn.apply_theme(p, parent_bg=p[parent_bg_key])
        for wrap, entry in self._entry_wraps:
            wrap.configure(bg=p["input_border"])
            entry.configure(bg=p["input_bg"], fg=p["text"], insertbackground=p["text"], selectbackground=p["blue"])
        self.status_pill.apply_theme(p, parent_bg=p["bg"])
        self.log.configure(bg=p["terminal_bg"], fg=p["terminal_fg"], insertbackground=p["terminal_fg"], selectbackground=p["blue"])
        self._configure_log_tags()
        self._draw_brand_icon()
        self._draw_term_dots()
        self.theme_btn.set_text("深色外观" if self.theme_name == "light" else "浅色外观")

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
        self.login_button.set_state(False)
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
            if kind == "directory":
                self.busy = False
                if result:
                    self.refresh()
                    self.write(f"已同步 {result} 个群名。")
                else:
                    self.write("未能同步全部群名，请检查本机微信与云端授权。")
                continue
            if kind == "login":
                self.login_button.set_state(True)
                self.write("已打开云端管理页，请在浏览器确认登录状态。" if result else "登录未完成，请检查网络和本机管理员授权。")
                continue
            if gen == self.generation:
                getattr(self, kind).set(result)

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
        self.log.tag_config("match", background=self.palette["match_bg"], foreground=self.palette["match_fg"])

    def write(self, text):
        self.log.configure(state="normal")
        stamp = datetime.now().strftime("%H:%M:%S  ")
        self.log.insert("end", stamp, "ts")
        tag = None
        is_error = (
            bool(re.search(r"失败\s+[1-9]\d*\s*群", text))
            or any(k in text for k in ("部分失败", "未全部完成", "运行异常", "退出码", "无法启动"))
            or ("失败" in text and "失败 0 群" not in text)
        )
        if is_error:
            tag = "err"
        elif any(k in text for k in ("执行完成", "握手成功", "已保存")) or ("完成" in text and "失败 0 群" in text):
            tag = "ok"
        self.log.insert("end", text + "\n", tag if tag else ())
        if int(self.log.index("end").split(".")[0]) > 3500:
            self.log.delete("1.0", "1000.0")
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

    def group_alias(self):
        i = self.group.current()
        return self.aliases[i] if i >= 0 else ""

    def refresh_names(self):
        if not managed(self.config) or self.busy:
            self.write("请在本机默认配置空闲时同步群名。")
            return
        if not messagebox.askyesno("同步群名", "将授权群名、代号和后续同步统计发送至私有云端？不包含群 ID 或消息正文。"):
            return
        self.busy = True
        def worker():
            try:
                count = group_names.publish(self.config)
            except Exception:
                count = 0
            self.responses.put((None, "directory", count))
        threading.Thread(target=worker, daemon=True).start()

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
            self.aliases = names
            self.group["values"] = group_names.display_names(self.config,data["groups"])
            self.group.current(0)
            self.remote_stop = start_remote(self.config, self.bus.put)
            self.write("已加载授权群。请仅使用本人维护的配置，配置可启动本机程序。")
        except Exception:
            self.write("未加载有效配置。可先运行演示，无需登录。")

    def start(self, cmd):
        if self.busy:
            return
        paging = cmd == "next"
        if paging:
            if not self.more or self.more[1:3] != (self.group_alias(), self.keyword.get().strip()):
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
            if not messagebox.askyesno("计划任务", "确认更新本用户的静默对账计划？" if cmd == "Install" else "确认停用本用户的微信记忆对账计划？"):
                return
            args = [
                "powershell.exe", "-NoProfile", "-NonInteractive", "-File",
                str(BASE / "schedule.ps1"), "-Action", cmd, "-Config", str(self.config),
            ]
        elif cmd == "check":
            if not messagebox.askyesno("检查连接", "将启动所选配置中的程序并检查工具列表。仅继续使用本人信任的配置。"):
                return
            self.verify()
            args += [str(BASE / "setup_ui.py"), str(self.config)]
        elif cmd == "demo":
            args.append(str(BASE / "demo.py"))
        elif cmd == "status":
            args += [str(BASE / "scheduled.py"), str(self.config), "--status"]
        else:
            args += [str(BASE / "connect.py"), "messages" if cmd == "older" else cmd, str(self.config)]
            if cmd in ("members", "stats", "search-groups"):
                term = self.keyword.get().strip()
                if not self.group_alias() or (cmd == "search-groups" and not term):
                    self.write("请选择群，跨群搜索需输入关键词。")
                    return
                self.params = (cmd, self.group_alias(), term, offset, end)
                args += ["--group=" + self.group_alias(), "--keyword=" + term, "--end", str(end), "--offset", str(offset)]
                self.more = None
            if cmd in ("messages", "older"):
                group = self.group_alias()
                if not group or (cmd == "older" and (not self.page or self.page[0] != group)):
                    self.write("请先选择群读取最近消息，或当前时间范围已读完。")
                    return
                self.request_group = group
                args += ["--group=" + group, "--hours", "72"]
                if cmd == "older":
                    args += ["--end", str(self.page[1]), "--offset", str(self.page[2])]
                else:
                    self.page = None
            if cmd == "search":
                if not self.keyword.get().strip() or not self.group_alias():
                    self.write("请选择群并输入关键词。")
                    return
                args += ["--group=" + self.group_alias(), "--keyword=" + self.keyword.get()]
        self.busy = True
        self.state.set("运行中")
        self.write("开始执行  " + cmd)
        threading.Thread(target=self.worker, args=(args, cmd), daemon=True).start()

    def worker(self, args, cmd):
        try:
            with subprocess.Popen(
                args, creationflags=HIDDEN, stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, encoding="utf8", errors="replace",
            ) as proc:
                for line in proc.stdout:
                    if cmd in ("Install", "Remove"):
                        continue
                    try:
                        data = json.loads(line)
                        if cmd in ("members", "search-groups") and data.get("下一页") is not None:
                            self.bus.put({"following": data["下一页"]})
                        if cmd in ("messages", "older"):
                            self.bus.put({"page": data["更早偏移"], "end": data["截止时间戳"]})
                            line = "\n".join(
                                f"{r['时间']}  {r['发送人']}  [{r['类型']}]\n{r['内容']}"
                                + ("\n  ↳ " + r["引用"] if r.get("引用") else "")
                                for r in data["消息"]
                            ) or "最近 72 小时没有消息"
                        else:
                            line = json.dumps(data, ensure_ascii=False, indent=2)
                    except ValueError:
                        pass
                    self.bus.put(line.rstrip()[:40000])
                code = proc.wait()
            self.bus.put((code, cmd))
        except OSError:
            self.bus.put("无法启动，请检查 Python 或 PowerShell。")
            self.bus.put((1, cmd))

    def poll(self):
        self.receive_status()
        while not self.bus.empty():
            event = self.bus.get()
            if isinstance(event, dict) and "following" in event:
                self.more = (*self.params[:3], event["following"], self.params[4])
            elif isinstance(event, dict):
                self.page = (self.request_group, event["end"], event["page"]) if event["page"] is not None else None
            elif isinstance(event, tuple):
                code, cmd = event
                self.busy = False
                self.state.set("就绪")
                self.write("执行完成" if not code else f"{cmd} 未全部完成，退出码 {code}")
            else:
                self.write(event)
        self.root.after(120 if self.busy else 450, self.poll)

    def monitor(self):
        if managed(self.config):
            health = poll_health(Path(__file__).resolve().parents[3], int(datetime.now().timestamp()))
            if health != getattr(self, "_poll_health", None):
                self.write(f"独立后台 · {health}")
                self._poll_health = health
        else:
            self._poll_health = None
        try:
            path = events_path(self.config)
            stamp = path.stat().st_mtime_ns
            if stamp != self.marker:
                lines = path.read_text(encoding="utf8").splitlines()
                history = lines[-5:] if self.marker is None else lines[-1:]
                for line in history:
                    e = json.loads(line)
                    when = datetime.fromtimestamp(e["ts"]).strftime("%m-%d %H:%M")
                    counts = (f"  本轮候选 {e['candidates']}，待复核 {e['review']}"
                              if "candidates" in e and "review" in e else "")
                    self.write(
                        f"后台 {when}  {LABELS.get(e['status'], '未知')}  检查 {e.get('checked', 0)} 群，失败 {e.get('failed', 0)} 群{counts}"
                    )
                self.marker = stamp
        except (OSError, ValueError, KeyError, TypeError, OverflowError):
            pass
        self.root.after(3000, self.monitor)


def main():
    from service_manager import DEFAULT_HOME, SingleInstanceGuard
    enable_hidpi()
    guard = SingleInstanceGuard(DEFAULT_HOME / "desktop.lock")
    if not guard.acquire():
        root = tk.Tk()
        root.withdraw()
        messagebox.showinfo("微信记忆", "已有另一个微信记忆工作台实例正在运行。")
        root.destroy()
        return
    try:
        if "--tk" not in sys.argv:
            from web_console import launch_studio
            launch_studio()
            return
        root = tk.Tk()
        app = Console(root)
        app.monitor()
        root.mainloop()
    finally:
        guard.release()


if __name__ == "__main__":
    main()
