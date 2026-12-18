"""Apple-inspired glassmorphism UI kit for the pure-stdlib Tkinter desktop app."""
import ctypes
import math
import sys
import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk

FONT_FAMILY = "Microsoft YaHei UI" if sys.platform == "win32" else "PingFang SC"
MONO_FAMILY = "Cascadia Code" if sys.platform == "win32" else "Menlo"

THEMES = {
    "dark": {
        "name": "dark",
        "bg": "#070b14",
        "sidebar": "#101726",
        "card": "#131c2e",
        "card_alt": "#0e1626",
        "card_hover": "#19243b",
        "glass_border": "#26334c",
        "specular": "#344666",
        "divider": "#1d283d",
        "input_bg": "#0b111f",
        "input_border": "#2a3852",
        "input_focus": "#0a84ff",
        "terminal_bg": "#070c16",
        "terminal_fg": "#e2ecf8",
        "terminal_ts": "#64748b",
        "text": "#f5f7fb",
        "text_sec": "#cbd5e1",
        "muted": "#8b9bb4",
        "accent": "#30d158",
        "accent_hover": "#3ee067",
        "accent_press": "#24b548",
        "accent_fg": "#03220f",
        "blue": "#0a84ff",
        "blue_hover": "#3699ff",
        "blue_press": "#006ee6",
        "blue_fg": "#ffffff",
        "ok": "#30d158",
        "warn": "#ffd60a",
        "err": "#ff453a",
        "danger_bg": "#321921",
        "danger_hover": "#ff453a",
        "danger_fg": "#ff6961",
        "danger_hover_fg": "#ffffff",
        "pill_bg": "#1a253a",
        "pill_hover": "#243350",
        "pill_press": "#141d2e",
        "pill_border": "#2c3c58",
        "tree_stripe": "#0f1726",
        "tree_sel": "#1b3a60",
        "match_bg": "#f59e0b",
        "match_fg": "#070b14",
    },
    "light": {
        "name": "light",
        "bg": "#eef2f8",
        "sidebar": "#f8fafd",
        "card": "#ffffff",
        "card_alt": "#f4f7fc",
        "card_hover": "#edf2f9",
        "glass_border": "#d6e0ec",
        "specular": "#ffffff",
        "divider": "#e3eaf3",
        "input_bg": "#f3f6fb",
        "input_border": "#cbd5e1",
        "input_focus": "#007aff",
        "terminal_bg": "#0d1422",
        "terminal_fg": "#e2ecf8",
        "terminal_ts": "#7c90ab",
        "text": "#0b1220",
        "text_sec": "#3b475c",
        "muted": "#64748b",
        "accent": "#00a86b",
        "accent_hover": "#00be79",
        "accent_press": "#008f5b",
        "accent_fg": "#ffffff",
        "blue": "#007aff",
        "blue_hover": "#1a88ff",
        "blue_press": "#0063cc",
        "blue_fg": "#ffffff",
        "ok": "#059669",
        "warn": "#d97706",
        "err": "#e11d48",
        "danger_bg": "#fdecef",
        "danger_hover": "#e11d48",
        "danger_fg": "#e11d48",
        "danger_hover_fg": "#ffffff",
        "pill_bg": "#eef3f9",
        "pill_hover": "#e1eaf4",
        "pill_press": "#d3e0ef",
        "pill_border": "#cfdbe9",
        "tree_stripe": "#f7faff",
        "tree_sel": "#dbeafe",
        "match_bg": "#f59e0b",
        "match_fg": "#0b1220",
    },
}


def enable_hidpi():
    """Enable sharp HiDPI rendering on Windows before creating Tk root."""
    if sys.platform != "win32":
        return
    try:
        ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
    except Exception:
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass


def ui_scale(widget):
    """Return current DPI scale factor relative to 96 DPI (clamped 1.0..2.5)."""
    try:
        dpi = float(widget.winfo_fpixels("1i"))
        return max(1.0, min(2.5, dpi / 96.0))
    except Exception:
        return 1.0


def sc(widget, px):
    """Scale a logical pixel measurement by the display DPI factor."""
    return max(1, int(round(px * ui_scale(widget))))


def _hex_to_colorref(hex_color):
    h = hex_color.lstrip("#")
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return r | (g << 8) | (b << 16)


def apply_window_glass(win, theme_name="dark"):
    """Apply Windows 11 DWM immersive dark mode, rounded corners, and caption tint."""
    if sys.platform != "win32":
        return
    try:
        win.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(win.winfo_id()) or win.winfo_id()
        dwm = ctypes.windll.dwmapi
        palette = THEMES[theme_name]
        dark_val = ctypes.c_int(1 if theme_name == "dark" else 0)
        dwm.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(dark_val), ctypes.sizeof(dark_val))
        corner = ctypes.c_int(2)  # DWMWCP_ROUND
        dwm.DwmSetWindowAttribute(hwnd, 33, ctypes.byref(corner), ctypes.sizeof(corner))
        caption = ctypes.c_int(_hex_to_colorref(palette["bg"]))
        dwm.DwmSetWindowAttribute(hwnd, 35, ctypes.byref(caption), ctypes.sizeof(caption))
        border = ctypes.c_int(_hex_to_colorref(palette["glass_border"]))
        dwm.DwmSetWindowAttribute(hwnd, 34, ctypes.byref(border), ctypes.sizeof(border))
        backdrop = ctypes.c_int(2)  # DWMSBT_MAINWINDOW (Mica)
        dwm.DwmSetWindowAttribute(hwnd, 38, ctypes.byref(backdrop), ctypes.sizeof(backdrop))
    except Exception:
        pass


def hex_to_rgb(color):
    h = color.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def lerp_color(a, b, t):
    t = max(0.0, min(1.0, t))
    ra, ga, ba = hex_to_rgb(a)
    rb, gb, bb = hex_to_rgb(b)
    return "#{:02x}{:02x}{:02x}".format(
        int(ra + (rb - ra) * t),
        int(ga + (gb - ga) * t),
        int(ba + (bb - ba) * t),
    )


def draw_rounded_rect(canvas, x1, y1, x2, y2, r, **kwargs):
    r = max(2, min(r, (x2 - x1) / 2, (y2 - y1) / 2))
    points = [
        x1 + r, y1,
        x2 - r, y1,
        x2, y1,
        x2, y1 + r,
        x2, y2 - r,
        x2, y2,
        x2 - r, y2,
        x1 + r, y2,
        x1, y2,
        x1, y2 - r,
        x1, y1 + r,
        x1, y1,
    ]
    return canvas.create_polygon(points, smooth=True, splinesteps=16, **kwargs)


def configure_ttk_styles(root, palette):
    """Configure ttk widgets to match the Apple Glass dark/light palette."""
    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass

    p = palette
    s = ui_scale(root)
    pad_x = max(8, int(round(10 * s)))
    pad_y = max(5, int(round(6 * s)))
    row_h = max(28, int(round(32 * s)))

    style.configure("Glass.TFrame", background=p["bg"])
    style.configure(
        "Glass.TCombobox",
        fieldbackground=p["input_bg"],
        background=p["pill_bg"],
        foreground=p["text"],
        arrowcolor=p["text_sec"],
        bordercolor=p["input_border"],
        lightcolor=p["input_border"],
        darkcolor=p["input_border"],
        selectbackground=p["blue"],
        selectforeground="#ffffff",
        padding=(pad_x, pad_y),
    )
    style.map(
        "Glass.TCombobox",
        fieldbackground=[("readonly", p["input_bg"]), ("focus", p["card_hover"])],
        foreground=[("readonly", p["text"])],
        bordercolor=[("focus", p["input_focus"]), ("hover", p["muted"])],
    )
    root.option_add("*TCombobox*Listbox.background", p["card"])
    root.option_add("*TCombobox*Listbox.foreground", p["text"])
    root.option_add("*TCombobox*Listbox.selectBackground", p["blue"])
    root.option_add("*TCombobox*Listbox.selectForeground", "#ffffff")
    root.option_add("*TCombobox*Listbox.relief", "flat")

    style.configure(
        "Glass.TEntry",
        fieldbackground=p["input_bg"],
        foreground=p["text"],
        insertcolor=p["text"],
        bordercolor=p["input_border"],
        lightcolor=p["input_border"],
        darkcolor=p["input_border"],
        padding=(pad_x, pad_y),
    )
    style.map(
        "Glass.TEntry",
        bordercolor=[("focus", p["input_focus"]), ("hover", p["muted"])],
    )

    style.configure(
        "Glass.Treeview",
        background=p["card"],
        fieldbackground=p["card"],
        foreground=p["text"],
        bordercolor=p["glass_border"],
        lightcolor=p["glass_border"],
        darkcolor=p["glass_border"],
        rowheight=row_h,
        font=(FONT_FAMILY, 9),
    )
    style.map(
        "Glass.Treeview",
        background=[("selected", p["tree_sel"])],
        foreground=[("selected", p["text"])],
    )
    style.configure(
        "Glass.Treeview.Heading",
        background=p["card_alt"],
        foreground=p["muted"],
        bordercolor=p["divider"],
        lightcolor=p["divider"],
        darkcolor=p["divider"],
        relief="flat",
        padding=(pad_x, pad_y),
        font=(FONT_FAMILY, 9, "bold"),
    )
    style.map(
        "Glass.Treeview.Heading",
        background=[("active", p["card_hover"])],
        foreground=[("active", p["text"])],
    )

    style.configure(
        "Glass.Vertical.TScrollbar",
        background=p["pill_bg"],
        troughcolor=p["card"],
        bordercolor=p["card"],
        arrowcolor=p["muted"],
        relief="flat",
        width=max(10, int(round(11 * s))),
    )
    style.map("Glass.Vertical.TScrollbar", background=[("active", p["muted"])])
    style.configure("Glass.TPanedwindow", background=p["bg"])


class GlassCard(tk.Frame):
    """Layered frosted-glass card with crisp hairline border and top specular sheen."""

    def __init__(self, parent, palette, pad=(14, 12), bg_key="card", **kwargs):
        self.palette = palette
        self.bg_key = bg_key
        s = ui_scale(parent)
        if "width" in kwargs and kwargs["width"]:
            kwargs["width"] = int(round(kwargs["width"] * s))
        super().__init__(
            parent,
            bg=palette["glass_border"],
            highlightthickness=0,
            bd=0,
            **kwargs,
        )
        self._outer = tk.Frame(self, bg=palette[bg_key], bd=0, highlightthickness=0)
        self._outer.pack(fill="both", expand=True, padx=1, pady=1)
        self._sheen = tk.Frame(self._outer, bg=palette["specular"], height=1, bd=0)
        self._sheen.pack(fill="x", side="top")
        self.inner = tk.Frame(self._outer, bg=palette[bg_key], bd=0, highlightthickness=0)
        self.inner.pack(
            fill="both",
            expand=True,
            padx=int(round(pad[0] * s)),
            pady=int(round(pad[1] * s)),
        )

    def apply_theme(self, palette):
        self.palette = palette
        bg = palette[self.bg_key]
        self.configure(bg=palette["glass_border"])
        self._outer.configure(bg=bg)
        self._sheen.configure(bg=palette["specular"])
        self.inner.configure(bg=bg)


class PillButton(tk.Canvas):
    """Smooth 60fps animated Apple capsule button with HiDPI font-measured sizing."""

    def __init__(
        self,
        parent,
        text,
        command=None,
        palette=None,
        variant="glass",
        height=32,
        width=None,
        radius=None,
        font_size=9,
        bold=False,
        parent_bg=None,
        align="center",
    ):
        self.palette = palette or THEMES["dark"]
        self.variant = variant
        self._text = text
        self._command = command
        self._align = align
        self._scale = ui_scale(parent)
        self._font = (FONT_FAMILY, font_size, "bold" if bold else "normal")
        self._tk_font = tkfont.Font(root=parent, font=self._font)
        self._enabled = True
        self._hover = False
        self._pressed = False
        self._anim_t = 0.0
        self._target_t = 0.0
        self._anim_job = None
        self._parent_bg = parent_bg

        scaled_h = max(int(round(height * self._scale)), self._tk_font.metrics("linespace") + int(round(12 * self._scale)))
        self._height = scaled_h
        self._radius = int(round(radius * self._scale)) if radius is not None else scaled_h // 2

        pad_x = int(round(26 * self._scale))
        measured_w = self._tk_font.measure(text) + pad_x
        if width is not None:
            final_w = max(int(round(width * self._scale)), measured_w)
        else:
            final_w = max(int(round(64 * self._scale)), measured_w)

        bg = parent_bg or self._resolve_parent_bg(parent)
        super().__init__(
            parent,
            width=final_w,
            height=scaled_h,
            bg=bg,
            highlightthickness=0,
            bd=0,
            cursor="hand2",
        )
        self._redraw()
        self.bind("<Configure>", lambda _e: self._redraw())
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<ButtonPress-1>", self._on_press)
        self.bind("<ButtonRelease-1>", self._on_release)

    def _resolve_parent_bg(self, parent):
        try:
            return parent.cget("bg")
        except Exception:
            return self.palette["card"]

    def _colors(self):
        p = self.palette
        if self.variant == "primary":
            return p["accent"], p["accent_hover"], p["accent_press"], p["accent_fg"], p["accent_hover"]
        if self.variant == "accent":
            return p["blue"], p["blue_hover"], p["blue_press"], p["blue_fg"], p["blue_hover"]
        if self.variant == "danger":
            return p["danger_bg"], p["danger_hover"], p["err"], p["danger_fg"], p["err"]
        if self.variant == "nav":
            return p["sidebar"], p["pill_hover"], p["pill_press"], p["text_sec"], p["sidebar"]
        return p["pill_bg"], p["pill_hover"], p["pill_press"], p["text"], p["pill_border"]

    def _redraw(self):
        self.delete("all")
        w = max(self.winfo_width(), int(self["width"]))
        h = max(self.winfo_height(), int(self["height"]))
        base, hov, prs, fg, border = self._colors()
        if not self._enabled:
            fill = self.palette["card_alt"]
            text_col = self.palette["muted"]
            outline = self.palette["divider"]
        elif self._pressed:
            fill = prs
            text_col = self.palette["danger_hover_fg"] if self.variant == "danger" else fg
            outline = border
        else:
            fill = lerp_color(base, hov, self._anim_t)
            if self.variant == "danger":
                text_col = lerp_color(fg, self.palette["danger_hover_fg"], self._anim_t)
            elif self.variant == "nav":
                text_col = lerp_color(self.palette["text_sec"], self.palette["text"], self._anim_t)
            else:
                text_col = fg
            outline = lerp_color(border, self.palette["glass_border"], self._anim_t) if self.variant == "nav" else border

        r = min(self._radius, (h - 2) // 2)
        draw_rounded_rect(self, 1, 1, w - 1, h - 1, r, fill=fill, outline=outline, width=1)
        if self._align == "left":
            self.create_text(int(round(14 * self._scale)), h / 2, anchor="w", text=self._text, fill=text_col, font=self._font)
        else:
            self.create_text(w / 2, h / 2, text=self._text, fill=text_col, font=self._font)

    def _step_anim(self):
        self._anim_job = None
        diff = self._target_t - self._anim_t
        if abs(diff) < 0.04:
            self._anim_t = self._target_t
            self._redraw()
            return
        self._anim_t += diff * 0.34
        self._redraw()
        self._anim_job = self.after(16, self._step_anim)

    def _animate_to(self, target):
        self._target_t = target
        if self._anim_job is None:
            self._anim_job = self.after(16, self._step_anim)

    def _on_enter(self, _e):
        if not self._enabled:
            return
        self._hover = True
        self._animate_to(1.0)

    def _on_leave(self, _e):
        self._hover = False
        self._pressed = False
        self._animate_to(0.0)

    def _on_press(self, _e):
        if not self._enabled:
            return
        self._pressed = True
        self._redraw()

    def _on_release(self, e):
        was_pressed = self._pressed
        self._pressed = False
        self._redraw()
        if was_pressed and self._enabled and self._command:
            if 0 <= e.x <= self.winfo_width() and 0 <= e.y <= self.winfo_height():
                self._command()

    def configure(self, cnf=None, **kw):
        if "state" in kw:
            st = kw.pop("state")
            self.set_state(st != "disabled")
        if cnf or kw:
            return super().configure(cnf, **kw)
        return None

    config = configure

    def set_text(self, text):
        self._text = text
        measured = self._tk_font.measure(text) + int(round(26 * self._scale))
        if measured > int(self["width"]):
            super().configure(width=measured)
        self._redraw()

    def set_state(self, enabled):
        self._enabled = bool(enabled)
        super().configure(cursor="hand2" if self._enabled else "arrow")
        self._redraw()

    def apply_theme(self, palette, parent_bg=None):
        self.palette = palette
        if parent_bg is not None:
            self._parent_bg = parent_bg
        super().configure(bg=self._parent_bg or self._resolve_parent_bg(self.master))
        self._redraw()


class StatusPill(tk.Canvas):
    """Animated frosted status pill with smoothly breathing live indicator dot."""

    def __init__(self, parent, textvariable, palette, parent_bg=None, height=32):
        self.palette = palette
        self.var = textvariable
        self._phase = 0.0
        self._scale = ui_scale(parent)
        self._parent_bg = parent_bg or palette["bg"]
        self._font = (FONT_FAMILY, 9, "bold")
        self._tk_font = tkfont.Font(root=parent, font=self._font)
        scaled_h = max(int(round(height * self._scale)), self._tk_font.metrics("linespace") + int(round(12 * self._scale)))
        w = self._measure_width(textvariable.get() or "运行中")
        super().__init__(
            parent,
            width=w,
            height=scaled_h,
            bg=self._parent_bg,
            highlightthickness=0,
            bd=0,
        )
        self.var.trace_add("write", lambda *_: self._on_text_change())
        self._draw()
        self._tick()

    def _measure_width(self, text):
        return max(
            int(round(92 * self._scale)),
            self._tk_font.measure(text) + int(round(44 * self._scale)),
        )

    def _on_text_change(self):
        if not self.winfo_exists():
            return
        self.configure(width=self._measure_width(self.var.get()))
        self._draw()

    def _dot_color(self):
        val = self.var.get()
        if "运行" in val or "验证" in val or "读取" in val:
            return self.palette["blue"]
        if "失败" in val or "异常" in val:
            return self.palette["err"]
        return self.palette["ok"]

    def _draw(self):
        if not self.winfo_exists():
            return
        self.delete("all")
        w = max(self.winfo_width(), int(self["width"]))
        h = max(self.winfo_height(), int(self["height"]))
        p = self.palette
        s = self._scale
        draw_rounded_rect(self, 1, 1, w - 1, h - 1, (h - 2) // 2, fill=p["card"], outline=p["glass_border"], width=1)
        dot_col = self._dot_color()
        pulse = (math.sin(self._phase) + 1.0) * 0.5
        halo_col = lerp_color(p["card"], dot_col, 0.22 + 0.30 * pulse)
        cx, cy = 16 * s, h / 2
        hr = (5.2 + 2.0 * pulse) * s
        dr = 3.5 * s
        self.create_oval(cx - hr, cy - hr, cx + hr, cy + hr, fill=halo_col, outline="")
        self.create_oval(cx - dr, cy - dr, cx + dr, cy + dr, fill=dot_col, outline="")
        self.create_text(28 * s, cy, anchor="w", text=self.var.get(), fill=p["text"], font=self._font)

    def _tick(self):
        if not self.winfo_exists():
            return
        self._phase = (self._phase + 0.16) % math.tau
        self._draw()
        self.after(55, self._tick)

    def apply_theme(self, palette, parent_bg=None):
        self.palette = palette
        if parent_bg is not None:
            self._parent_bg = parent_bg
        self.configure(bg=self._parent_bg)
        self._draw()


def make_entry(parent, palette, width=None, textvariable=None):
    """Create a sleek border-framed Apple-style text input."""
    s = ui_scale(parent)
    frame = tk.Frame(parent, bg=palette["input_border"], bd=0, highlightthickness=0)
    entry = tk.Entry(
        frame,
        bg=palette["input_bg"],
        fg=palette["text"],
        insertbackground=palette["text"],
        selectbackground=palette["blue"],
        selectforeground="#ffffff",
        relief="flat",
        bd=0,
        font=(FONT_FAMILY, 9),
        textvariable=textvariable,
        **(dict(width=width) if width is not None else {}),
    )
    entry.pack(
        fill="both",
        expand=True,
        padx=1,
        pady=1,
        ipady=max(4, int(round(5 * s))),
        ipadx=max(6, int(round(8 * s))),
    )
    entry.bind("<FocusIn>", lambda _e: frame.configure(bg=palette["input_focus"]))
    entry.bind("<FocusOut>", lambda _e: frame.configure(bg=palette["input_border"]))
    entry._wrapper = frame
    return frame, entry
