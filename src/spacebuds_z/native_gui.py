"""Pure-Python native dark OLED desktop GUI for oraimo SpaceBuds Z (zero browser / zero Chrome or Edge).

Uses Python's built-in tkinter/ttk (included with standard Python on Windows) with custom
canvas-drawn OLED widgets, non-blocking Bluetooth worker threads, and bilingual EN/AR UI.
"""

from __future__ import annotations

import ctypes
from importlib import resources
from pathlib import Path
import platform
import sys
import threading
import time
import tkinter as tk
from tkinter import ttk
from typing import Any, Callable

from .client import SpaceBudsClient, SpaceBudsError, discover_paired_devices
from .protocol import EQ_BAND_LABELS, EQ_PRESETS, KeyFunction, KeyType


# Dark OLED palette matching the SpaceBuds Z design system
BG = "#0A0C0F"
SURFACE = "#12161D"
ELEVATED = "#181E27"
HOVER = "#1E2633"
BORDER = "#242C3A"
BORDER_STRONG = "#323D50"
TEXT = "#EEF2F7"
MUTED = "#92A0B5"
ACCENT = "#C2FF2E"
ACCENT_DIM = "#212D14"
ACCENT_TEXT = "#0A0C0F"
INFO = "#38BDF8"
DANGER = "#FF5C6C"
DANGER_BG = "#2D161C"

FONT_SANS = "Segoe UI" if platform.system() == "Windows" else "DejaVu Sans"
FONT_MONO = "Consolas" if platform.system() == "Windows" else "DejaVu Sans Mono"

I18N: dict[str, dict[str, str]] = {
    "en": {
        "connect": "Connect",
        "disconnect": "Release",
        "connected": "Connected",
        "disconnected": "Disconnected",
        "tab_overview": "Controls",
        "tab_eq": "Equalizer",
        "tab_touch": "Touch",
        "tab_settings": "Device",
        "battery_title": "BATTERY TELEMETRY",
        "left": "Left",
        "right": "Right",
        "case": "Case",
        "charging": "Charging",
        "noise_control": "NOISE CONTROL",
        "anc_on": "ANC",
        "anc_off": "Off",
        "anc_trans": "Transparency",
        "earbud_vol_title": "EARBUDS INTERNAL VOLUME",
        "earbud_vol_sub": "Controls the earbuds' built-in amplifier directly via Bluetooth SPP.",
        "vol_max": "Max 100%",
        "game_mode": "Game Mode",
        "game_mode_sub": "Low-latency audio sync",
        "multipoint": "Dual Device (Multipoint)",
        "multipoint_sub": "Stay connected to PC and phone together",
        "find_buds": "Find My Earbuds",
        "find_buds_sub": "Boosts volume to 100% & restores on stop (remove from ears)",
        "ring_l": "L",
        "ring_both": "Both",
        "ring_r": "R",
        "connected_devices": "CONNECTED DEVICES",
        "no_mp_devices": "Connect to earbuds to view linked devices.",
        "eq_presets": "SOUND EFFECTS (EQ)",
        "eq_reset": "Reset Flat",
        "eq_apply": "Apply Custom EQ",
        "touch_left": "LEFT EARBUD GESTURES",
        "touch_right": "RIGHT EARBUD GESTURES",
        "bt_device": "BLUETOOTH TARGET",
        "scan_paired": "Scan Paired",
        "select_device": "Paired Device",
        "manual_mac": "Bluetooth MAC Address",
        "spp_hint": "Tip: SpaceBuds Z has one SPP control channel. Click Release here before opening the phone app.",
        "rename_title": "BLUETOOTH NAME",
        "rename_label": "Device Name (max 31 chars)",
        "save": "Save",
        "hardware_info": "HARDWARE INFO",
        "model": "Model",
        "protocol": "Protocol",
        "firmware": "Firmware",
        "main_bud": "Primary Bud",
        "mac_addr": "Classic MAC",
        "ep_connected": "Active",
        "ep_idle": "Saved",
        "ep_disconnect": "Disconnect",
        "ep_connect": "Connect",
        "g_single": "Single Tap",
        "g_double": "Double Tap",
        "g_triple": "Triple Tap",
        "g_long": "Long Press",
        "fn_0": "None (Disabled)",
        "fn_1": "Redial Last Call",
        "fn_2": "Voice Assistant",
        "fn_3": "Previous Track",
        "fn_4": "Next Track",
        "fn_5": "Volume Up",
        "fn_6": "Volume Down",
        "fn_7": "Play / Pause",
        "fn_8": "Game Mode",
        "fn_9": "Noise Control (ANC)",
    },
    "ar": {
        "connect": "اتصال",
        "disconnect": "فصل التحكم",
        "connected": "متصل",
        "disconnected": "غير متصل",
        "tab_overview": "التحكم",
        "tab_eq": "المعادل EQ",
        "tab_touch": "اللمس",
        "tab_settings": "الجهاز",
        "battery_title": "حالة البطارية",
        "left": "اليسار",
        "right": "اليمين",
        "case": "العلبة",
        "charging": "جاري الشحن",
        "noise_control": "عزل الضوضاء",
        "anc_on": "عزل ANC",
        "anc_off": "إيقاف",
        "anc_trans": "الشفافية",
        "earbud_vol_title": "مستوى صوت السماعة الداخلي",
        "earbud_vol_sub": "يتحكم مباشرة في مكبر الصوت الداخلي للسماعة عبر البلوتوث.",
        "vol_max": "أقصى صوت 100%",
        "game_mode": "وضع الألعاب",
        "game_mode_sub": "تقليل تأخير الصوت أثناء اللعب",
        "multipoint": "ربط جهازين (Multipoint)",
        "multipoint_sub": "الاتصال بالكمبيوتر والموبايل في نفس الوقت",
        "find_buds": "العثور على السماعة",
        "find_buds_sub": "يرفع الصوت لـ 100% ويرجّعه عند الإيقاف (انزعها أولاً)",
        "ring_l": "يسار",
        "ring_both": "الاثنين",
        "ring_r": "يمين",
        "connected_devices": "الأجهزة المرتبطة",
        "no_mp_devices": "اتصل بالسماعة لعرض الأجهزة المرتبطة.",
        "eq_presets": "تأثيرات الصوت (EQ)",
        "eq_reset": "تصفير",
        "eq_apply": "تطبيق التعديل",
        "touch_left": "إيماءات السماعة اليسار",
        "touch_right": "إيماءات السماعة اليمين",
        "bt_device": "جهاز البلوتوث",
        "scan_paired": "تحديث القائمة",
        "select_device": "الأجهزة المقترنة",
        "manual_mac": "عنوان MAC للبلوتوث",
        "spp_hint": "معلومة: السماعة بتقبل تطبيق تحكم واحد فقط في نفس الوقت. اضغط فصل التحكم قبل فتح تطبيق الموبايل.",
        "rename_title": "اسم البلوتوث",
        "rename_label": "اسم السماعة (بحد أقصى 31 حرف)",
        "save": "حفظ",
        "hardware_info": "معلومات الهاردوير",
        "model": "الموديل",
        "protocol": "البروتوكول",
        "firmware": "السوفتوير",
        "main_bud": "السماعة الأساسية",
        "mac_addr": "عنوان MAC",
        "ep_connected": "متصل",
        "ep_idle": "محفوظ",
        "ep_disconnect": "فصل",
        "ep_connect": "ربط",
        "g_single": "ضغطة واحدة",
        "g_double": "ضغطتان",
        "g_triple": "3 ضغطات",
        "g_long": "ضغطة مطولة",
        "fn_0": "معطل",
        "fn_1": "إعادة الاتصال",
        "fn_2": "المساعد الصوتي",
        "fn_3": "المقطع السابق",
        "fn_4": "المقطع التالي",
        "fn_5": "رفع الصوت",
        "fn_6": "خفض الصوت",
        "fn_7": "تشغيل / إيقاف",
        "fn_8": "وضع الألعاب",
        "fn_9": "تبديل عزل الضوضاء",
    },
}

KEY_FN_IDS = [0, 7, 4, 3, 5, 6, 9, 2, 8, 1]
GESTURES = [
    ("single", "left_single", "right_single"),
    ("double", "left_double", "right_double"),
    ("triple", "left_triple", "right_triple"),
    ("long", "left_long", "right_long"),
]


def _enable_windows_dark_titlebar(root: tk.Tk) -> None:
    if platform.system() != "Windows":
        return
    try:
        root.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(root.winfo_id())
        val = ctypes.c_int(1)
        for attr in (20, 19):  # DWMWA_USE_IMMERSIVE_DARK_MODE (Win11 / Win10)
            ctypes.windll.dwmapi.DwmSetWindowAttribute(
                hwnd, attr, ctypes.byref(val), ctypes.sizeof(val)
            )
    except Exception:
        pass


def _load_icon_bytes(name: str) -> bytes | None:
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        p = Path(meipass) / "spacebuds_z" / "web" / name
        if p.is_file():
            return p.read_bytes()
    local = Path(__file__).parent / "web" / name
    if local.is_file():
        return local.read_bytes()
    try:
        res = resources.files("spacebuds_z").joinpath("web", name)
        if res.is_file():
            return res.read_bytes()
    except Exception:
        pass
    return None


class ToggleSwitch(tk.Canvas):
    """Crisp OLED pill switch rendered on a Tkinter Canvas."""

    def __init__(self, parent: tk.Widget, command: Callable[[bool], None], bg: str = SURFACE) -> None:
        super().__init__(parent, width=48, height=26, bg=bg, highlightthickness=0, bd=0, cursor="hand2")
        self._checked = False
        self._enabled = True
        self._command = command
        self.bind("<Button-1>", self._on_click)
        self._redraw()

    def set(self, checked: bool) -> None:
        self._checked = bool(checked)
        self._redraw()

    def set_enabled(self, enabled: bool) -> None:
        self._enabled = bool(enabled)
        self.configure(cursor="hand2" if enabled else "arrow")
        self._redraw()

    def _on_click(self, _ev: Any) -> None:
        if not self._enabled:
            return
        self._checked = not self._checked
        self._redraw()
        self._command(self._checked)

    def _redraw(self) -> None:
        self.delete("all")
        track = ACCENT if (self._checked and self._enabled) else "#283140"
        knob = ACCENT_TEXT if (self._checked and self._enabled) else ("#DCE3EE" if self._enabled else "#6B778C")
        # Rounded pill via two circles + center rect
        self.create_oval(1, 1, 25, 25, fill=track, outline=track)
        self.create_oval(23, 1, 47, 25, fill=track, outline=track)
        self.create_rectangle(13, 1, 35, 25, fill=track, outline=track)
        kx = 25 if self._checked else 3
        self.create_oval(kx, 3, kx + 20, 23, fill=knob, outline=knob)


class VolumeSlider(tk.Canvas):
    """Smooth dark OLED horizontal slider (0..100%) with click, drag & mousewheel."""

    def __init__(
        self,
        parent: tk.Widget,
        on_change: Callable[[int], None],
        on_commit: Callable[[int], None],
        bg: str = SURFACE,
    ) -> None:
        super().__init__(parent, height=30, bg=bg, highlightthickness=0, bd=0, cursor="hand2")
        self._val: int | None = None
        self._enabled = False
        self._dragging = False
        self._on_change = on_change
        self._on_commit = on_commit
        self.bind("<Configure>", lambda _e: self._redraw())
        self.bind("<ButtonPress-1>", self._press)
        self.bind("<B1-Motion>", self._drag)
        self.bind("<ButtonRelease-1>", self._release)
        self.bind("<MouseWheel>", self._wheel)
        self.bind("<Button-4>", lambda _e: self._step(5))
        self.bind("<Button-5>", lambda _e: self._step(-5))

    def set_value(self, val: int | None) -> None:
        if self._dragging:
            return
        self._val = None if val is None else max(0, min(100, int(val)))
        self._redraw()

    def set_enabled(self, enabled: bool) -> None:
        self._enabled = bool(enabled)
        self.configure(cursor="hand2" if enabled else "arrow")
        self._redraw()

    def _x_to_val(self, x: int) -> int:
        w = max(40, self.winfo_width())
        pad = 12
        rel = max(0.0, min(1.0, (x - pad) / (w - pad * 2)))
        return int(round(rel * 100))

    def _press(self, ev: Any) -> None:
        if not self._enabled:
            return
        self._dragging = True
        v = self._x_to_val(ev.x)
        self._val = v
        self._redraw()
        self._on_change(v)

    def _drag(self, ev: Any) -> None:
        if not self._enabled or not self._dragging:
            return
        v = self._x_to_val(ev.x)
        if v != self._val:
            self._val = v
            self._redraw()
            self._on_change(v)

    def _release(self, _ev: Any) -> None:
        if not self._dragging:
            return
        self._dragging = False
        if self._val is not None:
            self._on_commit(self._val)

    def _wheel(self, ev: Any) -> None:
        self._step(5 if ev.delta > 0 else -5)

    def _step(self, delta: int) -> None:
        if not self._enabled:
            return
        base = 50 if self._val is None else self._val
        v = max(0, min(100, base + delta))
        self._val = v
        self._redraw()
        self._on_change(v)
        self._on_commit(v)

    def _redraw(self) -> None:
        self.delete("all")
        w = max(60, self.winfo_width())
        h = max(24, self.winfo_height())
        cy = h // 2
        pad = 12
        pct = 50 if self._val is None else self._val
        fill_color = ACCENT if self._enabled else "#4A5568"
        x_thumb = pad + (w - pad * 2) * (pct / 100.0)

        # Base track
        self.create_line(pad, cy, w - pad, cy, width=7, capstyle=tk.ROUND, fill="#232B38")
        # Active fill
        if x_thumb > pad:
            self.create_line(pad, cy, x_thumb, cy, width=7, capstyle=tk.ROUND, fill=fill_color)
        # Thumb
        r = 9
        thumb_fill = ACCENT if self._dragging else TEXT
        self.create_oval(
            x_thumb - r, cy - r, x_thumb + r, cy + r,
            fill=thumb_fill if self._enabled else "#64748B",
            outline=fill_color,
            width=2.5,
        )


class VerticalFader(tk.Canvas):
    """Vertical EQ band fader (-12..+12 dB) with click, drag, and mousewheel."""

    def __init__(
        self,
        parent: tk.Widget,
        on_change: Callable[[int], None],
        on_commit: Callable[[int], None],
        bg: str = SURFACE,
    ) -> None:
        super().__init__(parent, width=32, height=116, bg=bg, highlightthickness=0, bd=0, cursor="hand2")
        self._val = 0
        self._enabled = False
        self._dragging = False
        self._on_change = on_change
        self._on_commit = on_commit
        self.bind("<ButtonPress-1>", self._press)
        self.bind("<B1-Motion>", self._drag)
        self.bind("<ButtonRelease-1>", self._release)
        self.bind("<MouseWheel>", self._wheel)
        self.bind("<Button-4>", lambda _e: self._step(1))
        self.bind("<Button-5>", lambda _e: self._step(-1))
        self._redraw()

    def set_value(self, val: int) -> None:
        if self._dragging:
            return
        self._val = max(-12, min(12, int(val)))
        self._redraw()

    def set_enabled(self, enabled: bool) -> None:
        self._enabled = bool(enabled)
        self.configure(cursor="hand2" if enabled else "arrow")
        self._redraw()

    def _y_to_val(self, y: int) -> int:
        pad = 12
        h = max(40, self.winfo_height() or 116)
        rel = max(0.0, min(1.0, (y - pad) / (h - pad * 2)))
        return int(round(12 - rel * 24))

    def _press(self, ev: Any) -> None:
        if not self._enabled:
            return
        self._dragging = True
        v = self._y_to_val(ev.y)
        self._val = v
        self._redraw()
        self._on_change(v)

    def _drag(self, ev: Any) -> None:
        if not self._enabled or not self._dragging:
            return
        v = self._y_to_val(ev.y)
        if v != self._val:
            self._val = v
            self._redraw()
            self._on_change(v)

    def _release(self, _ev: Any) -> None:
        if not self._dragging:
            return
        self._dragging = False
        self._on_commit(self._val)

    def _wheel(self, ev: Any) -> None:
        self._step(1 if ev.delta > 0 else -1)

    def _step(self, delta: int) -> None:
        if not self._enabled:
            return
        self._val = max(-12, min(12, self._val + delta))
        self._redraw()
        self._on_change(self._val)
        self._on_commit(self._val)

    def _redraw(self) -> None:
        self.delete("all")
        w = 32
        h = 116
        cx = w // 2
        pad = 12
        mid = h // 2
        y = pad + ((12 - self._val) / 24.0) * (h - pad * 2)
        color = ACCENT if self._enabled else "#4A5568"

        self.create_line(cx, pad, cx, h - pad, width=5, capstyle=tk.ROUND, fill="#232B38")
        self.create_line(cx - 7, mid, cx + 7, mid, width=1, fill="#3A4557")
        self.create_line(cx, mid, cx, y, width=5, capstyle=tk.ROUND, fill=color)
        r = 7
        self.create_oval(
            cx - r, y - r, cx + r, y + r,
            fill=(ACCENT if self._dragging else TEXT) if self._enabled else "#64748B",
            outline=color,
            width=2,
        )


class SpaceBudsNativeApp:
    """Browser-free pure-Python OLED desktop application for SpaceBuds Z."""

    def __init__(self, mac: str | None = None, auto_connect: bool = True) -> None:
        self.client = SpaceBudsClient(mac=mac)
        self.auto_connect = auto_connect
        self.lang = "en"
        self.state: dict[str, Any] = self.client.state.to_dict()
        self.local_gains: list[int] = list(self.state["eq"]["gains"])
        self.active_tab = "overview"

        self._vol_after_id: str | None = None
        self._eq_after_id: str | None = None
        self._alert_after_id: str | None = None
        self._eq_ignore_until = 0.0
        self._vol_ignore_until = 0.0
        self._icon_photo: tk.PhotoImage | None = None
        self._brand_photo: tk.PhotoImage | None = None
        self._i18n_widgets: list[tuple[tk.Widget, str]] = []
        self._paired_map: dict[str, str] = {}

        self.root = tk.Tk()
        self.root.title("oraimo SpaceBuds Z")
        self.root.configure(bg=BG)
        self.root.geometry("478x840")
        self.root.minsize(410, 620)
        _enable_windows_dark_titlebar(self.root)
        self._apply_window_icon()
        self._configure_ttk_styles()
        self._build_ui()

        self.client.add_listener(self._on_client_state)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        self._apply_language()
        self._render_state(self.state)
        self._run_async(self._load_paired_devices_bg)
        if self.auto_connect:
            self._run_async(lambda: self.client.connect(), silent_error=True)

    def t(self, key: str) -> str:
        return I18N.get(self.lang, I18N["en"]).get(key, I18N["en"].get(key, key))

    def _reg_i18n(self, widget: tk.Widget, key: str) -> tk.Widget:
        self._i18n_widgets.append((widget, key))
        return widget

    def _apply_window_icon(self) -> None:
        raw = _load_icon_bytes("icon.png")
        if raw:
            try:
                import base64
                b64 = base64.b64encode(raw).decode("ascii")
                photo = tk.PhotoImage(data=b64)
                self._icon_photo = photo
                self.root.iconphoto(True, photo)
                # Downscale 256 -> ~42px for header badge using pure Tk subsample
                self._brand_photo = photo.subsample(6, 6)
            except Exception:
                pass
        if platform.system() == "Windows":
            meipass = getattr(sys, "_MEIPASS", None)
            ico_candidates = []
            if meipass:
                ico_candidates.append(Path(meipass) / "assets" / "icons" / "app.ico")
            ico_candidates.append(Path(__file__).resolve().parents[2] / "assets" / "icons" / "app.ico")
            for ico in ico_candidates:
                if ico.is_file():
                    try:
                        self.root.iconbitmap(str(ico))
                        break
                    except Exception:
                        pass

    def _configure_ttk_styles(self) -> None:
        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except Exception:
            pass
        style.configure(
            "Dark.TCombobox",
            fieldbackground=ELEVATED,
            background=ELEVATED,
            foreground=TEXT,
            arrowcolor=MUTED,
            bordercolor=BORDER_STRONG,
            lightcolor=BORDER_STRONG,
            darkcolor=BORDER_STRONG,
            padding=6,
        )
        style.map(
            "Dark.TCombobox",
            fieldbackground=[("readonly", ELEVATED), ("disabled", SURFACE)],
            foreground=[("readonly", TEXT), ("disabled", MUTED)],
            background=[("active", HOVER), ("readonly", ELEVATED)],
        )
        self.root.option_add("*TCombobox*Listbox*Background", ELEVATED)
        self.root.option_add("*TCombobox*Listbox*Foreground", TEXT)
        self.root.option_add("*TCombobox*Listbox*selectBackground", ACCENT)
        self.root.option_add("*TCombobox*Listbox*selectForeground", ACCENT_TEXT)

    def _card(self, parent: tk.Widget, pady: tuple[int, int] = (0, 12)) -> tk.Frame:
        f = tk.Frame(
            parent,
            bg=SURFACE,
            highlightbackground=BORDER,
            highlightthickness=1,
            padx=14,
            pady=13,
        )
        f.pack(fill="x", pady=pady)
        return f

    def _button(
        self,
        parent: tk.Widget,
        text: str,
        command: Callable[[], None],
        bg: str = ELEVATED,
        fg: str = TEXT,
        active_bg: str = HOVER,
        font: tuple[str, int, str] = (FONT_SANS, 9, "bold"),
        padx: int = 12,
        pady: int = 7,
        border: str = BORDER_STRONG,
    ) -> tk.Button:
        return tk.Button(
            parent,
            text=text,
            command=command,
            bg=bg,
            fg=fg,
            activebackground=active_bg,
            activeforeground=fg,
            disabledforeground="#5C687A",
            font=font,
            relief="flat",
            bd=0,
            highlightthickness=1,
            highlightbackground=border,
            cursor="hand2",
            padx=padx,
            pady=pady,
        )

    def _build_ui(self) -> None:
        shell = tk.Frame(self.root, bg=BG, padx=14, pady=12)
        shell.pack(fill="both", expand=True)

        # Header
        top = tk.Frame(shell, bg=BG)
        top.pack(fill="x", pady=(0, 10))

        brand = tk.Frame(top, bg=BG)
        brand.pack(side="left", fill="x", expand=True)

        if self._brand_photo is not None:
            icon_lbl = tk.Label(brand, image=self._brand_photo, bg=BG, bd=0)
            icon_lbl.pack(side="left", padx=(0, 10))

        btxt = tk.Frame(brand, bg=BG)
        btxt.pack(side="left", fill="x", expand=True)
        self.title_lbl = tk.Label(
            btxt, text="oraimo SpaceBuds Z", bg=BG, fg=TEXT, font=(FONT_SANS, 12, "bold"), anchor="w"
        )
        self.title_lbl.pack(anchor="w")

        srow = tk.Frame(btxt, bg=BG)
        srow.pack(anchor="w", pady=(2, 0))
        self.dot_canvas = tk.Canvas(srow, width=10, height=10, bg=BG, highlightthickness=0, bd=0)
        self.dot_canvas.pack(side="left", padx=(0, 6))
        self.dot_oval = self.dot_canvas.create_oval(1, 1, 9, 9, fill="#526074", outline="")
        self.conn_lbl = tk.Label(srow, text="Disconnected", bg=BG, fg=MUTED, font=(FONT_SANS, 9))
        self.conn_lbl.pack(side="left")
        self.fw_lbl = tk.Label(
            srow, text="", bg=ELEVATED, fg=MUTED, font=(FONT_MONO, 8), padx=6, pady=1
        )

        actions = tk.Frame(top, bg=BG)
        actions.pack(side="right")
        self.lang_btn = self._button(actions, "عربي", self._toggle_lang, bg=SURFACE, padx=9, pady=6)
        self.lang_btn.pack(side="left", padx=(0, 6))
        self.refresh_btn = self._button(actions, "↻", self._on_refresh, bg=SURFACE, padx=9, pady=6)
        self.refresh_btn.pack(side="left", padx=(0, 6))
        self.conn_btn = self._button(
            actions, "Connect", self._on_toggle_connect,
            bg=ACCENT, fg=ACCENT_TEXT, active_bg="#D4FF63", border=ACCENT, padx=12, pady=6,
        )
        self.conn_btn.pack(side="left")

        # Alert banner (hidden by default)
        self.alert_frame = tk.Frame(shell, bg=DANGER_BG, highlightbackground=DANGER, highlightthickness=1, padx=10, pady=8)
        self.alert_lbl = tk.Label(
            self.alert_frame, text="", bg=DANGER_BG, fg="#FFD5DA", font=(FONT_SANS, 9), justify="left", wraplength=390, anchor="w"
        )
        self.alert_lbl.pack(side="left", fill="x", expand=True)
        tk.Button(
            self.alert_frame, text="×", command=lambda: self.alert_frame.pack_forget(),
            bg=DANGER_BG, fg="#FFD5DA", relief="flat", bd=0, cursor="hand2", font=(FONT_SANS, 11, "bold"),
        ).pack(side="right")

        # Navigation tabs
        tab_bar = tk.Frame(shell, bg=SURFACE, highlightbackground=BORDER, highlightthickness=1, padx=4, pady=4)
        tab_bar.pack(fill="x", pady=(0, 12))
        self.tab_buttons: dict[str, tk.Button] = {}
        for idx, (tid, tkey) in enumerate(
            [("overview", "tab_overview"), ("eq", "tab_eq"), ("touch", "tab_touch"), ("settings", "tab_settings")]
        ):
            tab_bar.columnconfigure(idx, weight=1)
            btn = tk.Button(
                tab_bar, text=self.t(tkey), command=lambda x=tid: self._select_tab(x),
                bg=SURFACE, fg=MUTED, activebackground=ELEVATED, activeforeground=TEXT,
                font=(FONT_SANS, 9, "bold"), relief="flat", bd=0, cursor="hand2", pady=7,
            )
            btn.grid(row=0, column=idx, sticky="ew", padx=2)
            self._reg_i18n(btn, tkey)
            self.tab_buttons[tid] = btn

        # Scrollable viewport for active tab content
        self.scroll_canvas = tk.Canvas(shell, bg=BG, highlightthickness=0, bd=0)
        self.scroll_canvas.pack(fill="both", expand=True)
        self.scroll_inner = tk.Frame(self.scroll_canvas, bg=BG)
        self._canvas_win = self.scroll_canvas.create_window((0, 0), window=self.scroll_inner, anchor="nw")
        self.scroll_inner.bind("<Configure>", lambda _e: self.scroll_canvas.configure(scrollregion=self.scroll_canvas.bbox("all")))
        self.scroll_canvas.bind("<Configure>", lambda e: self.scroll_canvas.itemconfigure(self._canvas_win, width=e.width))
        self.root.bind_all("<MouseWheel>", self._on_global_wheel)
        self.root.bind_all("<Button-4>", lambda _e: self.scroll_canvas.yview_scroll(-2, "units"))
        self.root.bind_all("<Button-5>", lambda _e: self.scroll_canvas.yview_scroll(2, "units"))

        self.panels: dict[str, tk.Frame] = {
            "overview": tk.Frame(self.scroll_inner, bg=BG),
            "eq": tk.Frame(self.scroll_inner, bg=BG),
            "touch": tk.Frame(self.scroll_inner, bg=BG),
            "settings": tk.Frame(self.scroll_inner, bg=BG),
        }

        self._build_overview_panel(self.panels["overview"])
        self._build_eq_panel(self.panels["eq"])
        self._build_touch_panel(self.panels["touch"])
        self._build_settings_panel(self.panels["settings"])
        self._select_tab("overview")

    def _on_global_wheel(self, ev: Any) -> None:
        if isinstance(ev.widget, (VolumeSlider, VerticalFader)):
            return
        delta = -1 if ev.delta > 0 else 1
        self.scroll_canvas.yview_scroll(delta * 2, "units")

    def _select_tab(self, tab_id: str) -> None:
        self.active_tab = tab_id
        for tid, panel in self.panels.items():
            if tid == tab_id:
                panel.pack(fill="x", expand=True)
            else:
                panel.pack_forget()
        for tid, btn in self.tab_buttons.items():
            if tid == tab_id:
                btn.configure(bg=ELEVATED, fg=ACCENT, highlightbackground="#364A1D", highlightthickness=1)
            else:
                btn.configure(bg=SURFACE, fg=MUTED, highlightthickness=0)
        self.scroll_canvas.yview_moveto(0)

    def _build_overview_panel(self, parent: tk.Frame) -> None:
        # 1. Battery Telemetry
        c_bat = self._card(parent)
        hdr = tk.Frame(c_bat, bg=SURFACE)
        hdr.pack(fill="x", pady=(0, 10))
        self._reg_i18n(
            tk.Label(hdr, text="BATTERY TELEMETRY", bg=SURFACE, fg=MUTED, font=(FONT_SANS, 8, "bold")),
            "battery_title",
        ).pack(side="left")
        self.tws_lbl = tk.Label(hdr, text="TWS", bg=ELEVATED, fg=MUTED, font=(FONT_MONO, 8), padx=7, pady=2)
        self.tws_lbl.pack(side="right")

        bgrid = tk.Frame(c_bat, bg=SURFACE)
        bgrid.pack(fill="x")
        self.bat_widgets: dict[str, tuple[tk.Label, tk.Canvas, tk.Label]] = {}
        for idx, (side, ikey) in enumerate([("left", "left"), ("case", "case"), ("right", "right")]):
            bgrid.columnconfigure(idx, weight=1)
            tile = tk.Frame(bgrid, bg=ELEVATED, highlightbackground=BORDER, highlightthickness=1, padx=8, pady=10)
            tile.grid(row=0, column=idx, sticky="ew", padx=3)
            self._reg_i18n(
                tk.Label(tile, text=side.title(), bg=ELEVATED, fg=MUTED, font=(FONT_SANS, 9, "bold")),
                ikey,
            ).pack()
            pct_lbl = tk.Label(tile, text="--%", bg=ELEVATED, fg=TEXT, font=(FONT_MONO, 15, "bold"))
            pct_lbl.pack(pady=(3, 5))
            bar = tk.Canvas(tile, height=6, bg=ELEVATED, highlightthickness=0, bd=0)
            bar.pack(fill="x", padx=4)
            chg = tk.Label(tile, text="", bg=ELEVATED, fg=INFO, font=(FONT_SANS, 8, "bold"))
            chg.pack(pady=(3, 0))
            self.bat_widgets[side] = (pct_lbl, bar, chg)

        # 2. Noise Control
        c_anc = self._card(parent)
        ahdr = tk.Frame(c_anc, bg=SURFACE)
        ahdr.pack(fill="x", pady=(0, 10))
        self._reg_i18n(
            tk.Label(ahdr, text="NOISE CONTROL", bg=SURFACE, fg=MUTED, font=(FONT_SANS, 8, "bold")),
            "noise_control",
        ).pack(side="left")
        self.anc_val_lbl = tk.Label(ahdr, text="Off", bg=SURFACE, fg=ACCENT, font=(FONT_SANS, 9, "bold"))
        self.anc_val_lbl.pack(side="right")

        seg = tk.Frame(c_anc, bg=SURFACE)
        seg.pack(fill="x")
        self.anc_btns: dict[str, tk.Button] = {}
        for idx, (mode, ikey) in enumerate([("anc", "anc_on"), ("off", "anc_off"), ("transparency", "anc_trans")]):
            seg.columnconfigure(idx, weight=1)
            btn = self._button(seg, self.t(ikey), lambda m=mode: self._run_cmd(lambda: self.client.set_anc(m)), pady=11)
            btn.grid(row=0, column=idx, sticky="ew", padx=3)
            self._reg_i18n(btn, ikey)
            self.anc_btns[mode] = btn

        # 3. Earbuds Internal Volume
        c_vol = self._card(parent)
        vhdr = tk.Frame(c_vol, bg=SURFACE)
        vhdr.pack(fill="x", pady=(0, 4))
        self._reg_i18n(
            tk.Label(vhdr, text="EARBUDS INTERNAL VOLUME", bg=SURFACE, fg=MUTED, font=(FONT_SANS, 8, "bold")),
            "earbud_vol_title",
        ).pack(side="left")
        self.vol_val_lbl = tk.Label(vhdr, text="--%", bg=SURFACE, fg=ACCENT, font=(FONT_MONO, 10, "bold"))
        self.vol_val_lbl.pack(side="right")
        self._reg_i18n(
            tk.Label(c_vol, text="", bg=SURFACE, fg=MUTED, font=(FONT_SANS, 8), anchor="w", justify="left", wraplength=400),
            "earbud_vol_sub",
        ).pack(fill="x", pady=(0, 8))

        self.vol_slider = VolumeSlider(
            c_vol,
            on_change=self._on_vol_drag,
            on_commit=self._on_vol_commit,
        )
        self.vol_slider.pack(fill="x", pady=(0, 10))

        vpre = tk.Frame(c_vol, bg=SURFACE)
        vpre.pack(fill="x")
        self.vol_chips: dict[int, tk.Button] = {}
        for idx, pct in enumerate((25, 50, 75, 100)):
            vpre.columnconfigure(idx, weight=2 if pct == 100 else 1)
            label = self.t("vol_max") if pct == 100 else f"{pct}%"
            btn = self._button(
                vpre, label, lambda p=pct: self._on_vol_preset(p),
                fg=ACCENT if pct == 100 else TEXT,
                border="#3E5420" if pct == 100 else BORDER_STRONG,
                font=(FONT_SANS if pct == 100 else FONT_MONO, 9, "bold"),
                pady=6,
            )
            btn.grid(row=0, column=idx, sticky="ew", padx=3)
            if pct == 100:
                self._reg_i18n(btn, "vol_max")
            self.vol_chips[pct] = btn

        # 4. Feature Switches & Find My Earbuds
        c_sw = self._card(parent)

        def add_switch_row(title_k: str, sub_k: str, cb: Callable[[bool], None]) -> ToggleSwitch:
            row = tk.Frame(c_sw, bg=SURFACE)
            row.pack(fill="x", pady=6)
            txt = tk.Frame(row, bg=SURFACE)
            txt.pack(side="left", fill="x", expand=True)
            self._reg_i18n(tk.Label(txt, text="", bg=SURFACE, fg=TEXT, font=(FONT_SANS, 10, "bold"), anchor="w"), title_k).pack(anchor="w")
            self._reg_i18n(tk.Label(txt, text="", bg=SURFACE, fg=MUTED, font=(FONT_SANS, 8), anchor="w"), sub_k).pack(anchor="w")
            sw = ToggleSwitch(row, cb, bg=SURFACE)
            sw.pack(side="right", padx=(8, 0))
            return sw

        self.sw_game = add_switch_row("game_mode", "game_mode_sub", lambda on: self._run_cmd(lambda: self.client.set_game_mode(on)))
        tk.Frame(c_sw, bg=BORDER, height=1).pack(fill="x", pady=4)
        self.sw_mp = add_switch_row("multipoint", "multipoint_sub", lambda on: self._run_cmd(lambda: self.client.set_multipoint(on)))
        tk.Frame(c_sw, bg=BORDER, height=1).pack(fill="x", pady=4)

        frow = tk.Frame(c_sw, bg=SURFACE)
        frow.pack(fill="x", pady=6)
        ftxt = tk.Frame(frow, bg=SURFACE)
        ftxt.pack(side="left", fill="x", expand=True)
        self._reg_i18n(tk.Label(ftxt, text="", bg=SURFACE, fg=TEXT, font=(FONT_SANS, 10, "bold"), anchor="w"), "find_buds").pack(anchor="w")
        self._reg_i18n(tk.Label(ftxt, text="", bg=SURFACE, fg=MUTED, font=(FONT_SANS, 8), anchor="w", wraplength=240, justify="left"), "find_buds_sub").pack(anchor="w")
        fgrp = tk.Frame(frow, bg=SURFACE)
        fgrp.pack(side="right")
        self.find_btns: dict[str, tk.Button] = {}
        for side, ikey in [("left", "ring_l"), ("both", "ring_both"), ("right", "ring_r")]:
            b = self._button(fgrp, self.t(ikey), lambda s=side: self._on_find(s), padx=9, pady=5)
            b.pack(side="left", padx=2)
            self._reg_i18n(b, ikey)
            self.find_btns[side] = b

        # 5. Connected Multipoint Devices
        c_mp = self._card(parent)
        mhdr = tk.Frame(c_mp, bg=SURFACE)
        mhdr.pack(fill="x", pady=(0, 8))
        self._reg_i18n(
            tk.Label(mhdr, text="CONNECTED DEVICES", bg=SURFACE, fg=MUTED, font=(FONT_SANS, 8, "bold")),
            "connected_devices",
        ).pack(side="left")
        self.mp_cnt_lbl = tk.Label(mhdr, text="0", bg=ELEVATED, fg=MUTED, font=(FONT_MONO, 8), padx=7, pady=2)
        self.mp_cnt_lbl.pack(side="right")
        self.mp_list_frame = tk.Frame(c_mp, bg=SURFACE)
        self.mp_list_frame.pack(fill="x")

    def _build_eq_panel(self, parent: tk.Frame) -> None:
        c = self._card(parent)
        hdr = tk.Frame(c, bg=SURFACE)
        hdr.pack(fill="x", pady=(0, 10))
        self._reg_i18n(
            tk.Label(hdr, text="SOUND EFFECTS (EQ)", bg=SURFACE, fg=MUTED, font=(FONT_SANS, 8, "bold")),
            "eq_presets",
        ).pack(side="left")
        self.eq_badge = tk.Label(hdr, text="HavyBass", bg=SURFACE, fg=ACCENT, font=(FONT_SANS, 9, "bold"))
        self.eq_badge.pack(side="right")

        pgrid = tk.Frame(c, bg=SURFACE)
        pgrid.pack(fill="x", pady=(0, 12))
        self.eq_preset_btns: dict[str, tk.Button] = {}
        preset_order = [("havybass", "HavyBass"), ("standard", "Standard"), ("rock", "Rock"), ("jazz", "Jazz"), ("vocal", "Vocal"), ("flat", "Flat")]
        for idx, (pid, label) in enumerate(preset_order):
            r, col = divmod(idx, 3)
            pgrid.columnconfigure(col, weight=1)
            b = self._button(pgrid, label, lambda p=pid: self._on_eq_preset(p), pady=7)
            b.grid(row=r, column=col, sticky="ew", padx=3, pady=3)
            self.eq_preset_btns[pid] = b

        self.eq_curve = tk.Canvas(c, height=86, bg="#0D1016", highlightbackground=BORDER, highlightthickness=1)
        self.eq_curve.pack(fill="x", pady=(0, 12))
        self.eq_curve.bind("<Configure>", lambda _e: self._draw_eq_curve())

        sgrid = tk.Frame(c, bg=SURFACE)
        sgrid.pack(fill="x", pady=(0, 12))
        self.eq_faders: list[VerticalFader] = []
        self.eq_db_lbls: list[tk.Label] = []
        for idx, lbl in enumerate(EQ_BAND_LABELS):
            sgrid.columnconfigure(idx, weight=1)
            col = tk.Frame(sgrid, bg=SURFACE)
            col.grid(row=0, column=idx, sticky="n")
            db = tk.Label(col, text="0", bg=SURFACE, fg=MUTED, font=(FONT_MONO, 8, "bold"))
            db.pack()
            fader = VerticalFader(
                col,
                on_change=lambda v, i=idx: self._on_eq_fader_drag(i, v),
                on_commit=lambda v, i=idx: self._on_eq_fader_commit(i, v),
            )
            fader.pack(pady=2)
            short_lbl = lbl.replace("Hz", "")
            tk.Label(col, text=short_lbl, bg=SURFACE, fg=MUTED, font=(FONT_MONO, 7)).pack()
            self.eq_db_lbls.append(db)
            self.eq_faders.append(fader)

        foot = tk.Frame(c, bg=SURFACE)
        foot.pack(fill="x")
        self.eq_reset_btn = self._button(foot, "Reset Flat", lambda: self._on_eq_preset("flat"))
        self.eq_reset_btn.pack(side="left")
        self._reg_i18n(self.eq_reset_btn, "eq_reset")
        self.eq_apply_btn = self._button(
            foot, "Apply Custom EQ", self._on_eq_apply,
            bg=ACCENT, fg=ACCENT_TEXT, active_bg="#D4FF63", border=ACCENT,
        )
        self.eq_apply_btn.pack(side="right")
        self._reg_i18n(self.eq_apply_btn, "eq_apply")

    def _build_touch_panel(self, parent: tk.Frame) -> None:
        self.key_combos: dict[str, ttk.Combobox] = {}
        self.key_row_labels: list[tuple[tk.Label, str]] = []
        for side_idx, title_key in [(0, "touch_left"), (1, "touch_right")]:
            c = self._card(parent)
            self._reg_i18n(
                tk.Label(c, text="", bg=SURFACE, fg=MUTED, font=(FONT_SANS, 8, "bold"), anchor="w"),
                title_key,
            ).pack(fill="x", pady=(0, 8))
            for short_k, left_k, right_k in GESTURES:
                gkey = left_k if side_idx == 0 else right_k
                row = tk.Frame(c, bg=SURFACE)
                row.pack(fill="x", pady=4)
                lbl = tk.Label(row, text="", bg=SURFACE, fg=TEXT, font=(FONT_SANS, 9, "bold"), anchor="w")
                lbl.pack(side="left")
                self.key_row_labels.append((lbl, f"g_{short_k}"))
                cb = ttk.Combobox(row, state="readonly", width=20, style="Dark.TCombobox")
                cb.pack(side="right")
                cb.bind("<<ComboboxSelected>>", lambda _e, gk=gkey, box=cb: self._on_key_selected(gk, box))
                self.key_combos[gkey] = cb

    def _build_settings_panel(self, parent: tk.Frame) -> None:
        c_bt = self._card(parent)
        hdr = tk.Frame(c_bt, bg=SURFACE)
        hdr.pack(fill="x", pady=(0, 8))
        self._reg_i18n(tk.Label(hdr, text="", bg=SURFACE, fg=MUTED, font=(FONT_SANS, 8, "bold")), "bt_device").pack(side="left")
        scan_btn = tk.Button(
            hdr, text="Scan Paired", command=lambda: self._run_async(self._load_paired_devices_bg),
            bg=SURFACE, fg=ACCENT, activebackground=SURFACE, activeforeground=ACCENT,
            relief="flat", bd=0, cursor="hand2", font=(FONT_SANS, 8, "bold"),
        )
        scan_btn.pack(side="right")
        self._reg_i18n(scan_btn, "scan_paired")

        self._reg_i18n(tk.Label(c_bt, text="", bg=SURFACE, fg=MUTED, font=(FONT_SANS, 8), anchor="w"), "select_device").pack(fill="x")
        self.paired_combo = ttk.Combobox(c_bt, state="readonly", style="Dark.TCombobox")
        self.paired_combo.pack(fill="x", pady=(3, 8))
        self.paired_combo.bind("<<ComboboxSelected>>", self._on_paired_pick)

        self._reg_i18n(tk.Label(c_bt, text="", bg=SURFACE, fg=MUTED, font=(FONT_SANS, 8), anchor="w"), "manual_mac").pack(fill="x")
        mrow = tk.Frame(c_bt, bg=SURFACE)
        mrow.pack(fill="x", pady=(3, 8))
        self.mac_var = tk.StringVar(value=self.state.get("mac", ""))
        self.mac_entry = tk.Entry(
            mrow, textvariable=self.mac_var, bg=ELEVATED, fg=TEXT, insertbackground=ACCENT,
            relief="flat", bd=0, highlightbackground=BORDER_STRONG, highlightthickness=1,
            font=(FONT_MONO, 10),
        )
        self.mac_entry.pack(side="left", fill="x", expand=True, ipady=6, padx=(0, 8))
        cbtn = self._button(
            mrow, "Connect", self._on_connect_mac,
            bg=ACCENT, fg=ACCENT_TEXT, active_bg="#D4FF63", border=ACCENT,
        )
        cbtn.pack(side="right")
        self._reg_i18n(cbtn, "connect")

        self._reg_i18n(
            tk.Label(c_bt, text="", bg=SURFACE, fg=MUTED, font=(FONT_SANS, 8), anchor="w", justify="left", wraplength=400),
            "spp_hint",
        ).pack(fill="x")

        # Rename card
        c_ren = self._card(parent)
        self._reg_i18n(tk.Label(c_ren, text="", bg=SURFACE, fg=MUTED, font=(FONT_SANS, 8, "bold"), anchor="w"), "rename_title").pack(fill="x", pady=(0, 6))
        self._reg_i18n(tk.Label(c_ren, text="", bg=SURFACE, fg=MUTED, font=(FONT_SANS, 8), anchor="w"), "rename_label").pack(fill="x")
        rrow = tk.Frame(c_ren, bg=SURFACE)
        rrow.pack(fill="x", pady=(4, 0))
        self.rename_var = tk.StringVar(value=self.state.get("name", ""))
        self.rename_entry = tk.Entry(
            rrow, textvariable=self.rename_var, bg=ELEVATED, fg=TEXT, insertbackground=ACCENT,
            relief="flat", bd=0, highlightbackground=BORDER_STRONG, highlightthickness=1,
            font=(FONT_SANS, 10),
        )
        self.rename_entry.pack(side="left", fill="x", expand=True, ipady=6, padx=(0, 8))
        self.rename_btn = self._button(rrow, "Save", self._on_rename)
        self.rename_btn.pack(side="right")
        self._reg_i18n(self.rename_btn, "save")

        # Hardware Info
        c_inf = self._card(parent)
        self._reg_i18n(tk.Label(c_inf, text="", bg=SURFACE, fg=MUTED, font=(FONT_SANS, 8, "bold"), anchor="w"), "hardware_info").pack(fill="x", pady=(0, 8))
        self.info_vals: dict[str, tk.Label] = {}
        rows = [
            ("model", "oraimo SpaceBuds Z (OTW-625)"),
            ("protocol", "Bluetrum AB Mate (RFCOMM Ch. 1)"),
            ("firmware", "--"),
            ("main_bud", "--"),
            ("mac_addr", "--"),
        ]
        for ikey, default_val in rows:
            r = tk.Frame(c_inf, bg=SURFACE)
            r.pack(fill="x", pady=2)
            self._reg_i18n(tk.Label(r, text="", bg=SURFACE, fg=MUTED, font=(FONT_SANS, 9)), ikey).pack(side="left")
            v = tk.Label(
                r, text=default_val, bg=SURFACE, fg=TEXT,
                font=(FONT_MONO if ikey == "mac_addr" else FONT_SANS, 9, "bold"),
            )
            v.pack(side="right")
            self.info_vals[ikey] = v

    # --- Threading & Alerts ---
    def _run_async(self, fn: Callable[[], Any], on_success: Callable[[Any], None] | None = None, silent_error: bool = False) -> None:
        def worker() -> None:
            try:
                res = fn()
                if on_success is not None:
                    self.root.after(0, lambda: on_success(res))
            except Exception as exc:
                if not silent_error:
                    msg = str(exc)
                    self.root.after(0, lambda m=msg: self._show_alert(m, success=False))

        threading.Thread(target=worker, daemon=True).start()

    def _run_cmd(self, fn: Callable[[], dict], ok_msg: str | None = None) -> None:
        def on_ok(st: dict) -> None:
            self._render_state(st)
            if ok_msg:
                self._show_alert(ok_msg, success=True)

        self._run_async(fn, on_success=on_ok)

    def _show_alert(self, msg: str, success: bool = False) -> None:
        if self._alert_after_id:
            try:
                self.root.after_cancel(self._alert_after_id)
            except Exception:
                pass
            self._alert_after_id = None
        bg = ACCENT_DIM if success else DANGER_BG
        fg = "#EAFFB8" if success else "#FFD5DA"
        border = ACCENT if success else DANGER
        self.alert_frame.configure(bg=bg, highlightbackground=border)
        self.alert_lbl.configure(text=msg, bg=bg, fg=fg)
        for child in self.alert_frame.winfo_children():
            if isinstance(child, tk.Button):
                child.configure(bg=bg, fg=fg)
        self.alert_frame.pack(fill="x", pady=(0, 10), before=self.tab_buttons["overview"].master)
        if success:
            self._alert_after_id = self.root.after(3200, lambda: self.alert_frame.pack_forget())

    # --- Event Handlers ---
    def _on_client_state(self, snapshot: dict) -> None:
        try:
            self.root.after(0, lambda s=snapshot: self._render_state(s))
        except Exception:
            pass

    def _toggle_lang(self) -> None:
        self.lang = "ar" if self.lang == "en" else "en"
        self._apply_language()
        self._render_state(self.state)

    def _apply_language(self) -> None:
        self.lang_btn.configure(text="EN" if self.lang == "ar" else "عربي")
        for widget, key in self._i18n_widgets:
            widget.configure(text=self.t(key))
        for lbl, key in self.key_row_labels:
            lbl.configure(text=self.t(key))
        fn_labels = [self.t(f"fn_{fid}") for fid in KEY_FN_IDS]
        for cb in self.key_combos.values():
            cb.configure(values=fn_labels)

    def _on_toggle_connect(self) -> None:
        if self.state.get("connected"):
            msg = "تم فصل قناة التحكم — تقدر تفتح تطبيق الموبايل دلوقتي" if self.lang == "ar" else "Control channel released"
            self._run_cmd(lambda: self.client.disconnect(), ok_msg=msg)
        else:
            mac = self.mac_var.get().strip() or None
            self._run_cmd(lambda: self.client.connect(mac), ok_msg=self.t("connected"))

    def _on_connect_mac(self) -> None:
        mac = self.mac_var.get().strip() or None
        self._run_cmd(lambda: self.client.connect(mac), ok_msg=self.t("connected"))

    def _on_refresh(self) -> None:
        if self.state.get("connected"):
            self._run_cmd(lambda: self.client.refresh_all())
        else:
            self._on_connect_mac()

    def _on_vol_drag(self, pct: int) -> None:
        self._vol_ignore_until = time.monotonic() + 1.2
        self.vol_val_lbl.configure(text=f"{pct}%")
        self._highlight_vol_chips(pct)
        if self._vol_after_id:
            try:
                self.root.after_cancel(self._vol_after_id)
            except Exception:
                pass
        self._vol_after_id = self.root.after(150, lambda p=pct: self._send_vol(p))

    def _on_vol_commit(self, pct: int) -> None:
        self._vol_ignore_until = time.monotonic() + 1.2
        if self._vol_after_id:
            try:
                self.root.after_cancel(self._vol_after_id)
            except Exception:
                pass
            self._vol_after_id = None
        self._send_vol(pct)

    def _send_vol(self, pct: int) -> None:
        if self.state.get("connected"):
            self._run_cmd(lambda p=pct: self.client.set_earbud_volume(p))

    def _on_vol_preset(self, pct: int) -> None:
        self._vol_ignore_until = time.monotonic() + 1.0
        self.vol_slider.set_value(pct)
        self.vol_val_lbl.configure(text=f"{pct}%")
        self._highlight_vol_chips(pct)
        msg = f"تم ضبط صوت السماعة الداخلي على {pct}%" if self.lang == "ar" else f"Earbuds internal volume set to {pct}%"
        self._run_cmd(lambda p=pct: self.client.set_earbud_volume(p), ok_msg=msg)

    def _on_find(self, side: str) -> None:
        cur = self.state.get("find_side") if self.state.get("find_active") else None
        nxt = "off" if cur == side else side
        self._run_cmd(lambda: self.client.set_find_device(nxt))

    def _on_eq_preset(self, preset: str) -> None:
        self._eq_ignore_until = 0.0
        msg = "تم تطبيق وضع الصوت" if self.lang == "ar" else "EQ preset applied"
        self._run_cmd(lambda: self.client.set_eq(preset=preset), ok_msg=msg)

    def _on_eq_fader_drag(self, idx: int, val: int) -> None:
        self._eq_ignore_until = time.monotonic() + 1.4
        self.local_gains[idx] = val
        self.eq_db_lbls[idx].configure(text=f"+{val}" if val > 0 else str(val), fg=ACCENT)
        self.eq_badge.configure(text="Custom")
        for b in self.eq_preset_btns.values():
            b.configure(bg=ELEVATED, fg=MUTED, highlightbackground=BORDER)
        self._draw_eq_curve()
        if self._eq_after_id:
            try:
                self.root.after_cancel(self._eq_after_id)
            except Exception:
                pass
        self._eq_after_id = self.root.after(240, self._send_custom_eq)

    def _on_eq_fader_commit(self, idx: int, val: int) -> None:
        self.local_gains[idx] = val
        self.eq_db_lbls[idx].configure(fg=MUTED)
        self._send_custom_eq()

    def _send_custom_eq(self) -> None:
        if self.state.get("connected"):
            gains = list(self.local_gains)
            self._run_cmd(lambda g=gains: self.client.set_eq(preset="custom", gains=g))

    def _on_eq_apply(self) -> None:
        self._eq_ignore_until = 0.0
        gains = list(self.local_gains)
        msg = "تم حفظ الـ EQ المخصص على السماعة" if self.lang == "ar" else "Custom EQ applied"
        self._run_cmd(lambda g=gains: self.client.set_eq(preset="custom", gains=g), ok_msg=msg)

    def _on_key_selected(self, gesture: str, box: ttk.Combobox) -> None:
        idx = box.current()
        if 0 <= idx < len(KEY_FN_IDS):
            fid = KEY_FN_IDS[idx]
            msg = "تم حفظ تخصيص اللمس" if self.lang == "ar" else "Touch control updated"
            self._run_cmd(lambda: self.client.set_key_mapping(gesture, fid), ok_msg=msg)

    def _load_paired_devices_bg(self) -> None:
        devs = discover_paired_devices()
        self.root.after(0, lambda d=devs: self._update_paired_combo(d))

    def _update_paired_combo(self, devs: list[Any]) -> None:
        self._paired_map.clear()
        labels: list[str] = []
        for d in devs:
            lbl = f"{d.name} ({d.mac})" + (" •" if d.connected else "")
            self._paired_map[lbl] = d.mac
            labels.append(lbl)
        self.paired_combo.configure(values=labels)
        cur_mac = self.state.get("mac", "")
        for lbl, mac in self._paired_map.items():
            if mac.upper() == cur_mac.upper():
                self.paired_combo.set(lbl)
                break

    def _on_paired_pick(self, _ev: Any) -> None:
        mac = self._paired_map.get(self.paired_combo.get())
        if mac:
            self.mac_var.set(mac)

    def _on_rename(self) -> None:
        new_name = self.rename_var.get().strip()
        if not new_name:
            return
        msg = "تم تغيير اسم السماعة" if self.lang == "ar" else "Bluetooth name updated"
        self._run_cmd(lambda: self.client.rename_device(new_name), ok_msg=msg)

    # --- Rendering ---
    def _highlight_vol_chips(self, pct: int | None) -> None:
        for p, btn in self.vol_chips.items():
            active = pct is not None and p == pct
            if active:
                btn.configure(bg=ACCENT, fg=ACCENT_TEXT, highlightbackground=ACCENT)
            else:
                btn.configure(
                    bg=ELEVATED,
                    fg=ACCENT if p == 100 else TEXT,
                    highlightbackground="#3E5420" if p == 100 else BORDER_STRONG,
                )

    def _draw_eq_curve(self) -> None:
        c = self.eq_curve
        c.delete("all")
        w = max(120, c.winfo_width())
        h = max(60, c.winfo_height())
        pad_x, pad_y = 14, 12
        mid = h / 2.0
        c.create_line(0, mid, w, mid, fill="#2A3240", dash=(4, 4))
        pts: list[float] = []
        step = (w - pad_x * 2) / max(1, len(self.local_gains) - 1)
        for i, g in enumerate(self.local_gains):
            x = pad_x + i * step
            norm = (12 - max(-12, min(12, g))) / 24.0
            y = pad_y + norm * (h - pad_y * 2)
            pts.extend([x, y])
        if len(pts) >= 4:
            c.create_line(*pts, fill=ACCENT, width=2.5, smooth=True)

    def _render_state(self, s: dict[str, Any]) -> None:
        self.state = s
        connected = bool(s.get("connected"))
        self.title_lbl.configure(text=s.get("name") or "oraimo SpaceBuds Z")
        self.dot_canvas.itemconfigure(self.dot_oval, fill=ACCENT if connected else "#526074")
        self.conn_lbl.configure(text=self.t("connected") if connected else self.t("disconnected"))

        if connected:
            self.conn_btn.configure(text=self.t("disconnect"), bg=DANGER_BG, fg="#FF8A95", activebackground="#3E1E26", highlightbackground="#662934")
        else:
            self.conn_btn.configure(text=self.t("connect"), bg=ACCENT, fg=ACCENT_TEXT, activebackground="#D4FF63", highlightbackground=ACCENT)

        fw = s.get("firmware") or ""
        if fw:
            self.fw_lbl.configure(text=fw)
            self.fw_lbl.pack(side="left", padx=(6, 0))
        else:
            self.fw_lbl.pack_forget()

        self.tws_lbl.configure(text="TWS OK" if s.get("tws_connected") else "SINGLE")

        bat = s.get("battery") or {}
        for side in ("left", "case", "right"):
            pct_lbl, bar, chg_lbl = self.bat_widgets[side]
            info = bat.get(side) or {}
            pct = info.get("percent")
            chg = bool(info.get("charging"))
            bar.delete("all")
            bw = max(60, bar.winfo_width() or 100)
            bar.create_rectangle(0, 1, bw, 5, fill="#252E3C", outline="")
            if pct is None:
                pct_lbl.configure(text="--%")
                chg_lbl.configure(text="")
            else:
                pct_lbl.configure(text=f"{pct}%")
                fill_w = max(4, int(bw * max(0, min(100, pct)) / 100.0))
                bar_col = DANGER if (pct <= 20 and not chg) else ACCENT
                bar.create_rectangle(0, 1, fill_w, 5, fill=bar_col, outline="")
                chg_lbl.configure(text=self.t("charging") if chg else "")

        # ANC
        anc_mode = s.get("anc_mode") or "off"
        anc_names = {"anc": self.t("anc_on"), "off": self.t("anc_off"), "transparency": self.t("anc_trans")}
        self.anc_val_lbl.configure(text=anc_names.get(anc_mode, self.t("anc_off")))
        for m, btn in self.anc_btns.items():
            active = m == anc_mode
            btn.configure(
                state="normal" if connected else "disabled",
                bg=ACCENT if active else ELEVATED,
                fg=ACCENT_TEXT if active else MUTED,
                highlightbackground=ACCENT if active else BORDER,
            )

        # Volume
        if time.monotonic() >= self._vol_ignore_until:
            ev = s.get("earbud_volume")
            self.vol_slider.set_value(ev)
            self.vol_val_lbl.configure(text="--%" if ev is None else f"{ev}%")
            self._highlight_vol_chips(ev)
        self.vol_slider.set_enabled(connected)
        for btn in self.vol_chips.values():
            btn.configure(state="normal" if connected else "disabled")

        # Switches & Find
        self.sw_game.set(bool(s.get("game_mode")))
        self.sw_game.set_enabled(connected)
        self.sw_mp.set(bool(s.get("multipoint_enabled")))
        self.sw_mp.set_enabled(connected)

        active_ring = s.get("find_side") if s.get("find_active") else None
        for side, btn in self.find_btns.items():
            is_this = active_ring == side
            btn.configure(
                bg=ACCENT if is_this else ELEVATED,
                fg=ACCENT_TEXT if is_this else TEXT,
                highlightbackground=ACCENT if is_this else BORDER_STRONG,
            )

        # Multipoint list
        mp_devs = s.get("multipoint_devices") or []
        self.mp_cnt_lbl.configure(text=str(len(mp_devs)))
        for child in self.mp_list_frame.winfo_children():
            child.destroy()
        if not mp_devs:
            tk.Label(self.mp_list_frame, text=self.t("no_mp_devices"), bg=SURFACE, fg=MUTED, font=(FONT_SANS, 9), pady=6).pack()
        else:
            for d in mp_devs:
                item = tk.Frame(self.mp_list_frame, bg=ELEVATED, highlightbackground=BORDER, highlightthickness=1, padx=10, pady=8)
                item.pack(fill="x", pady=3)
                meta = tk.Frame(item, bg=ELEVATED)
                meta.pack(side="left", fill="x", expand=True)
                tk.Label(meta, text=d.get("name") or d.get("mac", ""), bg=ELEVATED, fg=TEXT, font=(FONT_SANS, 9, "bold"), anchor="w").pack(anchor="w")
                tk.Label(meta, text=d.get("mac", ""), bg=ELEVATED, fg=MUTED, font=(FONT_MONO, 8), anchor="w").pack(anchor="w")
                act_box = tk.Frame(item, bg=ELEVATED)
                act_box.pack(side="right")
                is_ep_conn = bool(d.get("connected"))
                tk.Label(
                    act_box,
                    text=self.t("ep_connected") if is_ep_conn else self.t("ep_idle"),
                    bg=ACCENT_DIM if is_ep_conn else "#202733",
                    fg=ACCENT if is_ep_conn else MUTED,
                    font=(FONT_SANS, 8, "bold"),
                    padx=7, pady=2,
                ).pack(side="left", padx=(0, 6))
                act_name = "disconnect" if is_ep_conn else "connect"
                mac_val = d.get("mac", "")
                self._button(
                    act_box,
                    self.t("ep_disconnect") if is_ep_conn else self.t("ep_connect"),
                    lambda a=act_name, m=mac_val: self._run_cmd(lambda: self.client.multipoint_device_action(a, m)),
                    bg=SURFACE, padx=8, pady=3, font=(FONT_SANS, 8, "bold"),
                ).pack(side="left")

        # EQ
        eq = s.get("eq") or {}
        if time.monotonic() >= self._eq_ignore_until:
            preset = eq.get("preset") or "custom"
            self.eq_badge.configure(text="HavyBass" if preset == "havybass" else preset.title())
            for pid, btn in self.eq_preset_btns.items():
                active = pid == preset
                btn.configure(
                    state="normal" if connected else "disabled",
                    bg=ACCENT if active else ELEVATED,
                    fg=ACCENT_TEXT if active else MUTED,
                    highlightbackground=ACCENT if active else BORDER,
                )
            gains = eq.get("gains") or [0] * 10
            if len(gains) == 10:
                self.local_gains = [int(x) for x in gains]
                for i, val in enumerate(self.local_gains):
                    self.eq_faders[i].set_value(val)
                    self.eq_db_lbls[i].configure(text=f"+{val}" if val > 0 else str(val), fg=MUTED)
                self._draw_eq_curve()
        for fader in self.eq_faders:
            fader.set_enabled(connected)
        self.eq_reset_btn.configure(state="normal" if connected else "disabled")
        self.eq_apply_btn.configure(state="normal" if connected else "disabled")

        # Keys
        keys = s.get("keys") or {}
        for gkey, cb in self.key_combos.items():
            cb.configure(state="readonly" if connected else "disabled")
            if gkey in keys:
                try:
                    pos = KEY_FN_IDS.index(int(keys[gkey]))
                    cb.current(pos)
                except ValueError:
                    pass

        # Device Info
        self.info_vals["firmware"].configure(text=fw or "--")
        self.info_vals["main_bud"].configure(text=(s.get("main_side") or "--").upper())
        self.info_vals["mac_addr"].configure(text=s.get("mac") or "--")
        if self.root.focus_get() != self.mac_entry and s.get("mac"):
            self.mac_var.set(s["mac"])
        if self.root.focus_get() != self.rename_entry and s.get("name"):
            self.rename_var.set(s["name"])
        self.rename_btn.configure(state="normal" if connected else "disabled")

    def _on_close(self) -> None:
        try:
            self.client.disconnect()
        except Exception:
            pass
        self.root.destroy()

    def run(self) -> int:
        self.root.mainloop()
        return 0


def launch_native_tk_app(mac: str | None = None, auto_connect: bool = True) -> int:
    app = SpaceBudsNativeApp(mac=mac, auto_connect=auto_connect)
    return app.run()
