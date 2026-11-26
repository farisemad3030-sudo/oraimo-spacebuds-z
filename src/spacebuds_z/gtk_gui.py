"""Pure-Python native GTK3 dark OLED desktop GUI for oraimo SpaceBuds Z on Linux.

100% offline native widgets (Gtk 3.0 + Cairo + GdkPixbuf) — zero WebKit, zero Chrome/Edge,
zero local HTTP server or 127.0.0.1 ports.
"""

from __future__ import annotations

from importlib import resources
import io
from pathlib import Path
import sys
import threading
import time
from typing import Any, Callable

try:
    import cairo  # type: ignore[import-not-found]
except Exception:
    cairo = None  # type: ignore[assignment]

import gi  # type: ignore[import-not-found]

gi.require_version("Gdk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, GdkPixbuf, GLib, Gtk, Pango  # type: ignore[import-not-found]

from .client import SpaceBudsClient, discover_paired_devices
from .protocol import EQ_BAND_LABELS


GTK_CSS = b"""
window, .app-root, scrolledwindow, viewport {
    background-color: #0A0C0F;
    color: #EEF2F7;
}
.topbar-title {
    font-size: 16px;
    font-weight: 700;
    color: #EEF2F7;
}
.status-label {
    font-size: 12px;
    color: #92A0B5;
}
.status-dot {
    font-size: 11px;
    color: #526074;
}
.status-dot.online {
    color: #C2FF2E;
}
.pill-badge {
    background-color: #181E27;
    border: 1px solid rgba(255, 255, 255, 0.10);
    border-radius: 99px;
    padding: 2px 8px;
    font-family: monospace;
    font-size: 11px;
    color: #92A0B5;
}
.card {
    background-color: #12161D;
    border: 1px solid rgba(255, 255, 255, 0.08);
    border-radius: 16px;
    padding: 14px;
}
.card-label {
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 1px;
    color: #92A0B5;
}
.card-value {
    font-size: 13px;
    font-weight: 700;
    color: #C2FF2E;
}
.bud-tile {
    background-color: #181E27;
    border: 1px solid rgba(255, 255, 255, 0.08);
    border-radius: 12px;
    padding: 10px 8px;
}
.bud-tag {
    font-size: 11px;
    font-weight: 600;
    color: #92A0B5;
}
.bud-pct {
    font-family: monospace;
    font-size: 19px;
    font-weight: 700;
    color: #EEF2F7;
}
.chg-tag {
    font-size: 10px;
    font-weight: 700;
    color: #38BDF8;
}
progressbar trough {
    background-color: #252E3C;
    border-radius: 99px;
    min-height: 6px;
}
progressbar progress {
    background-color: #C2FF2E;
    border-radius: 99px;
    min-height: 6px;
}
progressbar.low progress {
    background-color: #FF5C6C;
}
.tab-bar {
    background-color: #12161D;
    border: 1px solid rgba(255, 255, 255, 0.08);
    border-radius: 13px;
    padding: 4px;
}
button.tab-btn {
    background-image: none;
    background-color: transparent;
    border: 1px solid transparent;
    border-radius: 9px;
    color: #92A0B5;
    font-size: 12px;
    font-weight: 700;
    padding: 7px 6px;
    box-shadow: none;
}
button.tab-btn:hover {
    color: #EEF2F7;
}
button.tab-btn.active {
    background-color: #181E27;
    border-color: rgba(194, 255, 46, 0.35);
    color: #C2FF2E;
}
button.oled-btn {
    background-image: none;
    background-color: #181E27;
    border: 1px solid rgba(255, 255, 255, 0.14);
    border-radius: 10px;
    color: #EEF2F7;
    font-size: 12px;
    font-weight: 700;
    padding: 7px 11px;
    box-shadow: none;
}
button.oled-btn:hover {
    background-color: #1E2633;
    border-color: rgba(194, 255, 46, 0.45);
}
button.oled-btn:disabled {
    opacity: 0.45;
}
button.oled-btn.accent-outline {
    border-color: rgba(194, 255, 46, 0.42);
    color: #C2FF2E;
}
button.oled-btn.active, button.primary-btn {
    background-image: none;
    background-color: #C2FF2E;
    border: 1px solid #C2FF2E;
    border-radius: 10px;
    color: #0A0C0F;
    font-size: 12px;
    font-weight: 700;
    padding: 7px 13px;
    box-shadow: none;
}
button.primary-btn:hover {
    background-color: #D2FF5E;
}
button.primary-btn.danger {
    background-color: #2D161C;
    border-color: rgba(255, 92, 108, 0.50);
    color: #FF8A95;
}
button.primary-btn.danger:hover {
    background-color: #3D1D25;
}
button.seg-btn {
    min-height: 44px;
}
.row-title {
    font-size: 13.5px;
    font-weight: 700;
    color: #EEF2F7;
}
.row-sub {
    font-size: 11.5px;
    color: #92A0B5;
}
.divider {
    background-color: rgba(255, 255, 255, 0.08);
    min-height: 1px;
}
switch {
    background-color: #283140;
    border: 1px solid rgba(255, 255, 255, 0.16);
    border-radius: 99px;
    min-width: 46px;
    min-height: 24px;
    color: transparent;
}
switch:checked {
    background-color: #C2FF2E;
    border-color: #C2FF2E;
}
switch slider {
    background-color: #DCE3EE;
    border-radius: 99px;
    min-width: 18px;
    min-height: 18px;
    margin: 2px;
}
switch:checked slider {
    background-color: #0A0C0F;
}
scale trough {
    background-color: #232B38;
    border-radius: 99px;
    min-height: 7px;
    min-width: 6px;
}
scale highlight {
    background-color: #C2FF2E;
    border-radius: 99px;
}
scale slider {
    background-color: #EEF2F7;
    border: 2.5px solid #C2FF2E;
    border-radius: 99px;
    min-width: 16px;
    min-height: 16px;
    box-shadow: none;
}
scale.vol-scale slider {
    min-width: 18px;
    min-height: 18px;
}
.eq-db {
    font-family: monospace;
    font-size: 10px;
    font-weight: 700;
    color: #92A0B5;
}
.eq-freq {
    font-family: monospace;
    font-size: 9.5px;
    color: #92A0B5;
}
.alert-banner {
    background-color: #2D161C;
    border: 1px solid rgba(255, 92, 108, 0.45);
    border-radius: 12px;
    padding: 8px 12px;
    color: #FFD5DA;
}
.alert-banner.success {
    background-color: #212D14;
    border-color: rgba(194, 255, 46, 0.45);
    color: #EAFFB8;
}
.mp-item {
    background-color: #181E27;
    border: 1px solid rgba(255, 255, 255, 0.08);
    border-radius: 12px;
    padding: 9px 11px;
}
.mp-status {
    background-color: #212D14;
    color: #C2FF2E;
    border-radius: 99px;
    padding: 2px 8px;
    font-size: 11px;
    font-weight: 700;
}
.mp-status.idle {
    background-color: #232B38;
    color: #92A0B5;
}
entry {
    background-color: #181E27;
    color: #EEF2F7;
    border: 1px solid rgba(255, 255, 255, 0.16);
    border-radius: 9px;
    padding: 7px 10px;
    caret-color: #C2FF2E;
}
entry:focus {
    border-color: #C2FF2E;
}
combobox button.combo {
    background-image: none;
    background-color: #181E27;
    color: #EEF2F7;
    border: 1px solid rgba(255, 255, 255, 0.16);
    border-radius: 9px;
    padding: 6px 10px;
    box-shadow: none;
}
combobox button.combo:hover {
    background-color: #1E2633;
    border-color: rgba(194, 255, 46, 0.45);
}
menu, .popup menu {
    background-color: #181E27;
    color: #EEF2F7;
    border: 1px solid rgba(255, 255, 255, 0.14);
}
menuitem {
    color: #EEF2F7;
    padding: 6px 10px;
}
menuitem:hover {
    background-color: #C2FF2E;
    color: #0A0C0F;
}
.mono {
    font-family: monospace;
}
"""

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


def _load_icon_pixbuf(size: int | None = None) -> GdkPixbuf.Pixbuf | None:
    raw: bytes | None = None
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        p = Path(meipass) / "spacebuds_z" / "web" / "icon.png"
        if p.is_file():
            raw = p.read_bytes()
    if raw is None:
        local = Path(__file__).parent / "web" / "icon.png"
        if local.is_file():
            raw = local.read_bytes()
    if raw is None:
        try:
            res = resources.files("spacebuds_z").joinpath("web", "icon.png")
            if res.is_file():
                raw = res.read_bytes()
        except Exception:
            raw = None
    if not raw:
        return None
    try:
        loader = GdkPixbuf.PixbufLoader.new_with_type("png")
        loader.write(raw)
        loader.close()
        pb = loader.get_pixbuf()
        if pb is not None and size is not None:
            return pb.scale_simple(size, size, GdkPixbuf.InterpType.BILINEAR)
        return pb
    except Exception:
        return None


class SpaceBudsGtkApp:
    """100% Offline Pure-Python GTK3 OLED Desktop Application."""

    def __init__(self, mac: str | None = None, auto_connect: bool = True) -> None:
        self.client = SpaceBudsClient(mac=mac)
        self.auto_connect = auto_connect
        self.lang = "en"
        self.state: dict[str, Any] = self.client.state.to_dict()
        self.local_gains: list[int] = list(self.state["eq"]["gains"])

        self._updating_ui = False
        self._vol_timer_id: int | None = None
        self._eq_timer_id: int | None = None
        self._alert_timer_id: int | None = None
        self._vol_ignore_until = 0.0
        self._eq_ignore_until = 0.0
        self._i18n_labels: list[tuple[Gtk.Widget, str]] = []
        self._paired_macs: list[str] = []

        settings = Gtk.Settings.get_default()
        if settings is not None:
            settings.set_property("gtk-application-prefer-dark-theme", True)

        provider = Gtk.CssProvider()
        provider.load_from_data(GTK_CSS)
        screen = Gdk.Screen.get_default()
        if screen is not None:
            Gtk.StyleContext.add_provider_for_screen(
                screen, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
            )

        self.win = Gtk.Window(title="oraimo SpaceBuds Z")
        self.win.set_wmclass("spacebuds-z", "spacebuds-z")
        self.win.set_default_size(472, 840)
        self.win.set_size_request(390, 620)
        self.win.set_position(Gtk.WindowPosition.CENTER)
        self.win.get_style_context().add_class("app-root")

        win_pb = _load_icon_pixbuf(256)
        if win_pb is not None:
            self.win.set_icon(win_pb)

        self._build_ui()
        self.client.add_listener(self._on_client_state)
        self.win.connect("destroy", self._on_destroy)

        self._apply_language()
        self._render_state(self.state)
        self._run_async(self._load_paired_devices_bg)
        if self.auto_connect:
            self._run_async(lambda: self.client.connect(), silent_error=True)

    def t(self, key: str) -> str:
        return I18N.get(self.lang, I18N["en"]).get(key, I18N["en"].get(key, key))

    def _reg(self, widget: Gtk.Widget, key: str) -> Gtk.Widget:
        self._i18n_labels.append((widget, key))
        return widget

    def _card(self, parent: Gtk.Box, spacing: int = 10) -> Gtk.Box:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=spacing)
        box.get_style_context().add_class("card")
        parent.pack_start(box, False, False, 0)
        return box

    def _build_ui(self) -> None:
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        outer.set_margin_top(14)
        outer.set_margin_bottom(14)
        outer.set_margin_start(14)
        outer.set_margin_end(14)
        self.win.add(outer)

        # Header
        top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        outer.pack_start(top, False, False, 0)

        brand_pb = _load_icon_pixbuf(40)
        if brand_pb is not None:
            img = Gtk.Image.new_from_pixbuf(brand_pb)
            top.pack_start(img, False, False, 0)

        title_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        top.pack_start(title_col, True, True, 0)

        self.title_lbl = Gtk.Label(label="oraimo SpaceBuds Z", xalign=0.0)
        self.title_lbl.set_ellipsize(Pango.EllipsizeMode.END)
        self.title_lbl.get_style_context().add_class("topbar-title")
        title_col.pack_start(self.title_lbl, False, False, 0)

        srow = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        title_col.pack_start(srow, False, False, 0)

        self.dot_lbl = Gtk.Label(label="●")
        self.dot_lbl.get_style_context().add_class("status-dot")
        srow.pack_start(self.dot_lbl, False, False, 0)

        self.conn_lbl = Gtk.Label(label="Disconnected")
        self.conn_lbl.get_style_context().add_class("status-label")
        srow.pack_start(self.conn_lbl, False, False, 0)

        self.fw_lbl = Gtk.Label(label="")
        self.fw_lbl.get_style_context().add_class("pill-badge")
        self.fw_lbl.set_no_show_all(True)
        srow.pack_start(self.fw_lbl, False, False, 0)

        self.lang_btn = Gtk.Button(label="عربي")
        self.lang_btn.get_style_context().add_class("oled-btn")
        self.lang_btn.connect("clicked", lambda _b: self._toggle_lang())
        top.pack_start(self.lang_btn, False, False, 0)

        self.refresh_btn = Gtk.Button(label="↻")
        self.refresh_btn.get_style_context().add_class("oled-btn")
        self.refresh_btn.connect("clicked", lambda _b: self._on_refresh())
        top.pack_start(self.refresh_btn, False, False, 0)

        self.conn_btn = Gtk.Button(label="Connect")
        self.conn_btn.get_style_context().add_class("primary-btn")
        self.conn_btn.connect("clicked", lambda _b: self._on_toggle_connect())
        top.pack_start(self.conn_btn, False, False, 0)

        # Alert Banner (hidden by default)
        self.alert_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.alert_box.get_style_context().add_class("alert-banner")
        self.alert_box.set_no_show_all(True)
        self.alert_lbl = Gtk.Label(label="", xalign=0.0)
        self.alert_lbl.set_line_wrap(True)
        self.alert_box.pack_start(self.alert_lbl, True, True, 0)
        aclose = Gtk.Button(label="×")
        aclose.set_relief(Gtk.ReliefStyle.NONE)
        aclose.connect("clicked", lambda _b: self.alert_box.hide())
        self.alert_box.pack_end(aclose, False, False, 0)
        outer.pack_start(self.alert_box, False, False, 0)

        # Tab bar
        tab_bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        tab_bar.set_homogeneous(True)
        tab_bar.get_style_context().add_class("tab-bar")
        outer.pack_start(tab_bar, False, False, 0)

        self.stack = Gtk.Stack()
        self.stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self.stack.set_transition_duration(120)

        self.tab_buttons: dict[str, Gtk.Button] = {}
        for tid, ikey in [
            ("overview", "tab_overview"),
            ("eq", "tab_eq"),
            ("touch", "tab_touch"),
            ("settings", "tab_settings"),
        ]:
            b = Gtk.Button(label=self.t(ikey))
            b.get_style_context().add_class("tab-btn")
            b.connect("clicked", lambda _btn, x=tid: self._select_tab(x))
            self._reg(b, ikey)
            tab_bar.pack_start(b, True, True, 0)
            self.tab_buttons[tid] = b

        # Scrollable viewport wrapping stack
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.add(self.stack)
        outer.pack_start(scroll, True, True, 0)

        p_overview = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        p_eq = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        p_touch = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        p_settings = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)

        self._build_overview(p_overview)
        self._build_eq(p_eq)
        self._build_touch(p_touch)
        self._build_settings(p_settings)

        self.stack.add_named(p_overview, "overview")
        self.stack.add_named(p_eq, "eq")
        self.stack.add_named(p_touch, "touch")
        self.stack.add_named(p_settings, "settings")
        self._select_tab("overview")

    def _select_tab(self, tab_id: str) -> None:
        self.stack.set_visible_child_name(tab_id)
        for tid, btn in self.tab_buttons.items():
            ctx = btn.get_style_context()
            if tid == tab_id:
                ctx.add_class("active")
            else:
                ctx.remove_class("active")

    def _build_overview(self, parent: Gtk.Box) -> None:
        # 1. Battery Telemetry
        c_bat = self._card(parent)
        hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        lbl = Gtk.Label(label="BATTERY TELEMETRY", xalign=0.0)
        lbl.get_style_context().add_class("card-label")
        self._reg(lbl, "battery_title")
        hdr.pack_start(lbl, True, True, 0)
        self.tws_lbl = Gtk.Label(label="TWS")
        self.tws_lbl.get_style_context().add_class("pill-badge")
        hdr.pack_end(self.tws_lbl, False, False, 0)
        c_bat.pack_start(hdr, False, False, 0)

        bgrid = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        bgrid.set_homogeneous(True)
        c_bat.pack_start(bgrid, False, False, 0)

        self.bat_widgets: dict[str, tuple[Gtk.Label, Gtk.ProgressBar, Gtk.Label]] = {}
        for side, ikey in [("left", "left"), ("case", "case"), ("right", "right")]:
            tile = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
            tile.get_style_context().add_class("bud-tile")
            tag = Gtk.Label(label=side.title())
            tag.get_style_context().add_class("bud-tag")
            self._reg(tag, ikey)
            pct = Gtk.Label(label="--%")
            pct.get_style_context().add_class("bud-pct")
            bar = Gtk.ProgressBar()
            chg = Gtk.Label(label="")
            chg.get_style_context().add_class("chg-tag")
            tile.pack_start(tag, False, False, 0)
            tile.pack_start(pct, False, False, 0)
            tile.pack_start(bar, False, False, 2)
            tile.pack_start(chg, False, False, 0)
            bgrid.pack_start(tile, True, True, 0)
            self.bat_widgets[side] = (pct, bar, chg)

        # 2. Noise Control
        c_anc = self._card(parent)
        ahdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        albl = Gtk.Label(label="NOISE CONTROL", xalign=0.0)
        albl.get_style_context().add_class("card-label")
        self._reg(albl, "noise_control")
        ahdr.pack_start(albl, True, True, 0)
        self.anc_val_lbl = Gtk.Label(label="Off")
        self.anc_val_lbl.get_style_context().add_class("card-value")
        ahdr.pack_end(self.anc_val_lbl, False, False, 0)
        c_anc.pack_start(ahdr, False, False, 0)

        seg = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        seg.set_homogeneous(True)
        c_anc.pack_start(seg, False, False, 0)
        self.anc_btns: dict[str, Gtk.Button] = {}
        for mode, ikey in [("anc", "anc_on"), ("off", "anc_off"), ("transparency", "anc_trans")]:
            b = Gtk.Button(label=self.t(ikey))
            b.get_style_context().add_class("oled-btn")
            b.get_style_context().add_class("seg-btn")
            b.connect("clicked", lambda _btn, m=mode: self._run_cmd(lambda: self.client.set_anc(m)))
            self._reg(b, ikey)
            seg.pack_start(b, True, True, 0)
            self.anc_btns[mode] = b

        # 3. Earbuds Internal Volume
        c_vol = self._card(parent, spacing=8)
        vhdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        vlbl = Gtk.Label(label="EARBUDS INTERNAL VOLUME", xalign=0.0)
        vlbl.get_style_context().add_class("card-label")
        self._reg(vlbl, "earbud_vol_title")
        vhdr.pack_start(vlbl, True, True, 0)
        self.vol_val_lbl = Gtk.Label(label="--%")
        self.vol_val_lbl.get_style_context().add_class("card-value")
        self.vol_val_lbl.get_style_context().add_class("mono")
        vhdr.pack_end(self.vol_val_lbl, False, False, 0)
        c_vol.pack_start(vhdr, False, False, 0)

        vsub = Gtk.Label(label="", xalign=0.0)
        vsub.set_line_wrap(True)
        vsub.get_style_context().add_class("row-sub")
        self._reg(vsub, "earbud_vol_sub")
        c_vol.pack_start(vsub, False, False, 0)

        self.vol_scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 1)
        self.vol_scale.set_draw_value(False)
        self.vol_scale.set_value(50)
        self.vol_scale.set_direction(Gtk.TextDirection.LTR)
        self.vol_scale.get_style_context().add_class("vol-scale")
        self.vol_scale.connect("value-changed", self._on_vol_changed)
        c_vol.pack_start(self.vol_scale, False, False, 0)

        vpre = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        vpre.set_homogeneous(True)
        c_vol.pack_start(vpre, False, False, 0)
        self.vol_chips: dict[int, Gtk.Button] = {}
        for pct in (25, 50, 75, 100):
            b = Gtk.Button(label=self.t("vol_max") if pct == 100 else f"{pct}%")
            b.get_style_context().add_class("oled-btn")
            if pct == 100:
                b.get_style_context().add_class("accent-outline")
                self._reg(b, "vol_max")
            else:
                b.get_style_context().add_class("mono")
            b.connect("clicked", lambda _btn, p=pct: self._on_vol_preset(p))
            vpre.pack_start(b, True, True, 0)
            self.vol_chips[pct] = b

        # 4. Feature Switches + Find My Earbuds
        c_sw = self._card(parent, spacing=10)

        def make_switch_row(title_k: str, sub_k: str, handler: Callable[[bool], None]) -> Gtk.Switch:
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            txt = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            t1 = Gtk.Label(label="", xalign=0.0)
            t1.get_style_context().add_class("row-title")
            self._reg(t1, title_k)
            t2 = Gtk.Label(label="", xalign=0.0)
            t2.set_line_wrap(True)
            t2.get_style_context().add_class("row-sub")
            self._reg(t2, sub_k)
            txt.pack_start(t1, False, False, 0)
            txt.pack_start(t2, False, False, 0)
            row.pack_start(txt, True, True, 0)
            sw = Gtk.Switch()
            sw.set_valign(Gtk.Align.CENTER)
            sw.connect("state-set", lambda _w, val: self._on_switch(val, handler))
            row.pack_end(sw, False, False, 0)
            c_sw.pack_start(row, False, False, 0)
            return sw

        self.sw_game = make_switch_row("game_mode", "game_mode_sub", lambda on: self._run_cmd(lambda: self.client.set_game_mode(on)))
        div1 = Gtk.Box()
        div1.get_style_context().add_class("divider")
        c_sw.pack_start(div1, False, False, 0)

        self.sw_mp = make_switch_row("multipoint", "multipoint_sub", lambda on: self._run_cmd(lambda: self.client.set_multipoint(on)))
        div2 = Gtk.Box()
        div2.get_style_context().add_class("divider")
        c_sw.pack_start(div2, False, False, 0)

        frow = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        ftxt = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        ft1 = Gtk.Label(label="", xalign=0.0)
        ft1.get_style_context().add_class("row-title")
        self._reg(ft1, "find_buds")
        ft2 = Gtk.Label(label="", xalign=0.0)
        ft2.set_line_wrap(True)
        ft2.get_style_context().add_class("row-sub")
        self._reg(ft2, "find_buds_sub")
        ftxt.pack_start(ft1, False, False, 0)
        ftxt.pack_start(ft2, False, False, 0)
        frow.pack_start(ftxt, True, True, 0)

        fgrp = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)
        fgrp.set_valign(Gtk.Align.CENTER)
        self.find_btns: dict[str, Gtk.Button] = {}
        for side, ikey in [("left", "ring_l"), ("both", "ring_both"), ("right", "ring_r")]:
            b = Gtk.Button(label=self.t(ikey))
            b.get_style_context().add_class("oled-btn")
            b.connect("clicked", lambda _btn, s=side: self._on_find(s))
            self._reg(b, ikey)
            fgrp.pack_start(b, False, False, 0)
            self.find_btns[side] = b
        frow.pack_end(fgrp, False, False, 0)
        c_sw.pack_start(frow, False, False, 0)

        # 5. Connected Multipoint Devices
        c_mp = self._card(parent, spacing=8)
        mhdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        mlbl = Gtk.Label(label="CONNECTED DEVICES", xalign=0.0)
        mlbl.get_style_context().add_class("card-label")
        self._reg(mlbl, "connected_devices")
        mhdr.pack_start(mlbl, True, True, 0)
        self.mp_cnt_lbl = Gtk.Label(label="0")
        self.mp_cnt_lbl.get_style_context().add_class("pill-badge")
        mhdr.pack_end(self.mp_cnt_lbl, False, False, 0)
        c_mp.pack_start(mhdr, False, False, 0)
        self.mp_list_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        c_mp.pack_start(self.mp_list_box, False, False, 0)

    def _build_eq(self, parent: Gtk.Box) -> None:
        c = self._card(parent, spacing=12)
        hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        lbl = Gtk.Label(label="SOUND EFFECTS (EQ)", xalign=0.0)
        lbl.get_style_context().add_class("card-label")
        self._reg(lbl, "eq_presets")
        hdr.pack_start(lbl, True, True, 0)
        self.eq_badge = Gtk.Label(label="HavyBass")
        self.eq_badge.get_style_context().add_class("card-value")
        hdr.pack_end(self.eq_badge, False, False, 0)
        c.pack_start(hdr, False, False, 0)

        grid = Gtk.Grid(column_spacing=8, row_spacing=8, column_homogeneous=True)
        c.pack_start(grid, False, False, 0)
        self.eq_preset_btns: dict[str, Gtk.Button] = {}
        for idx, (pid, label) in enumerate(
            [("havybass", "HavyBass"), ("standard", "Standard"), ("rock", "Rock"), ("jazz", "Jazz"), ("vocal", "Vocal"), ("flat", "Flat")]
        ):
            r, col = divmod(idx, 3)
            b = Gtk.Button(label=label)
            b.get_style_context().add_class("oled-btn")
            b.connect("clicked", lambda _btn, p=pid: self._on_eq_preset(p))
            grid.attach(b, col, r, 1, 1)
            self.eq_preset_btns[pid] = b

        # Live Bezier EQ Curve rendered offscreen to Pixbuf (no python3-gi-cairo needed)
        self.eq_img = Gtk.Image()
        self.eq_img.set_size_request(400, 96)
        c.pack_start(self.eq_img, False, False, 0)
        self._refresh_eq_curve_image()

        # 10 vertical sliders
        sbox = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=2)
        sbox.set_homogeneous(True)
        sbox.set_direction(Gtk.TextDirection.LTR)
        c.pack_start(sbox, False, False, 0)
        self.eq_scales: list[Gtk.Scale] = []
        self.eq_db_lbls: list[Gtk.Label] = []
        for idx, band in enumerate(EQ_BAND_LABELS):
            col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            db = Gtk.Label(label="0")
            db.get_style_context().add_class("eq-db")
            sc = Gtk.Scale.new_with_range(Gtk.Orientation.VERTICAL, -12, 12, 1)
            sc.set_inverted(True)  # +12 at top, -12 at bottom
            sc.set_draw_value(False)
            sc.set_size_request(-1, 130)
            sc.set_value(0)
            sc.connect("value-changed", lambda w, i=idx: self._on_eq_scale_changed(i, int(round(w.get_value()))))
            fq = Gtk.Label(label=band.replace("Hz", ""))
            fq.get_style_context().add_class("eq-freq")
            col.pack_start(db, False, False, 0)
            col.pack_start(sc, True, True, 0)
            col.pack_start(fq, False, False, 0)
            sbox.pack_start(col, True, True, 0)
            self.eq_db_lbls.append(db)
            self.eq_scales.append(sc)

        foot = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        c.pack_start(foot, False, False, 0)
        self.eq_reset_btn = Gtk.Button(label="Reset Flat")
        self.eq_reset_btn.get_style_context().add_class("oled-btn")
        self.eq_reset_btn.connect("clicked", lambda _b: self._on_eq_preset("flat"))
        self._reg(self.eq_reset_btn, "eq_reset")
        foot.pack_start(self.eq_reset_btn, False, False, 0)

        self.eq_apply_btn = Gtk.Button(label="Apply Custom EQ")
        self.eq_apply_btn.get_style_context().add_class("primary-btn")
        self.eq_apply_btn.connect("clicked", lambda _b: self._on_eq_apply())
        self._reg(self.eq_apply_btn, "eq_apply")
        foot.pack_end(self.eq_apply_btn, False, False, 0)

    def _build_touch(self, parent: Gtk.Box) -> None:
        self.key_combos: dict[str, Gtk.ComboBoxText] = {}
        self.key_labels: list[tuple[Gtk.Label, str]] = []
        for side_idx, title_k in [(0, "touch_left"), (1, "touch_right")]:
            c = self._card(parent, spacing=8)
            tl = Gtk.Label(label="", xalign=0.0)
            tl.get_style_context().add_class("card-label")
            self._reg(tl, title_k)
            c.pack_start(tl, False, False, 2)
            for short_k, left_k, right_k in GESTURES:
                gkey = left_k if side_idx == 0 else right_k
                row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
                lbl = Gtk.Label(label="", xalign=0.0)
                lbl.get_style_context().add_class("row-title")
                self.key_labels.append((lbl, f"g_{short_k}"))
                row.pack_start(lbl, True, True, 0)
                cb = Gtk.ComboBoxText()
                cb.set_size_request(185, -1)
                cb.connect("changed", lambda w, gk=gkey: self._on_key_changed(gk, w))
                row.pack_end(cb, False, False, 0)
                c.pack_start(row, False, False, 0)
                self.key_combos[gkey] = cb

    def _build_settings(self, parent: Gtk.Box) -> None:
        c_bt = self._card(parent, spacing=8)
        hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        lbl = Gtk.Label(label="", xalign=0.0)
        lbl.get_style_context().add_class("card-label")
        self._reg(lbl, "bt_device")
        hdr.pack_start(lbl, True, True, 0)
        sbtn = Gtk.Button(label="Scan Paired")
        sbtn.get_style_context().add_class("oled-btn")
        sbtn.get_style_context().add_class("accent-outline")
        sbtn.connect("clicked", lambda _b: self._run_async(self._load_paired_devices_bg))
        self._reg(sbtn, "scan_paired")
        hdr.pack_end(sbtn, False, False, 0)
        c_bt.pack_start(hdr, False, False, 0)

        l1 = Gtk.Label(label="", xalign=0.0)
        l1.get_style_context().add_class("row-sub")
        self._reg(l1, "select_device")
        c_bt.pack_start(l1, False, False, 0)

        self.paired_combo = Gtk.ComboBoxText()
        self.paired_combo.connect("changed", self._on_paired_pick)
        c_bt.pack_start(self.paired_combo, False, False, 0)

        l2 = Gtk.Label(label="", xalign=0.0)
        l2.get_style_context().add_class("row-sub")
        self._reg(l2, "manual_mac")
        c_bt.pack_start(l2, False, False, 0)

        mrow = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.mac_entry = Gtk.Entry()
        self.mac_entry.set_max_length(17)
        self.mac_entry.get_style_context().add_class("mono")
        mrow.pack_start(self.mac_entry, True, True, 0)
        cbtn = Gtk.Button(label="Connect")
        cbtn.get_style_context().add_class("primary-btn")
        cbtn.connect("clicked", lambda _b: self._on_connect_mac())
        self._reg(cbtn, "connect")
        mrow.pack_end(cbtn, False, False, 0)
        c_bt.pack_start(mrow, False, False, 0)

        hint = Gtk.Label(label="", xalign=0.0)
        hint.set_line_wrap(True)
        hint.get_style_context().add_class("row-sub")
        self._reg(hint, "spp_hint")
        c_bt.pack_start(hint, False, False, 2)

        # Rename
        c_ren = self._card(parent, spacing=8)
        rlbl = Gtk.Label(label="", xalign=0.0)
        rlbl.get_style_context().add_class("card-label")
        self._reg(rlbl, "rename_title")
        c_ren.pack_start(rlbl, False, False, 0)
        rl2 = Gtk.Label(label="", xalign=0.0)
        rl2.get_style_context().add_class("row-sub")
        self._reg(rl2, "rename_label")
        c_ren.pack_start(rl2, False, False, 0)
        rrow = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.rename_entry = Gtk.Entry()
        self.rename_entry.set_max_length(31)
        rrow.pack_start(self.rename_entry, True, True, 0)
        self.rename_btn = Gtk.Button(label="Save")
        self.rename_btn.get_style_context().add_class("oled-btn")
        self.rename_btn.connect("clicked", lambda _b: self._on_rename())
        self._reg(self.rename_btn, "save")
        rrow.pack_end(self.rename_btn, False, False, 0)
        c_ren.pack_start(rrow, False, False, 0)

        # Hardware info
        c_inf = self._card(parent, spacing=6)
        ilbl = Gtk.Label(label="", xalign=0.0)
        ilbl.get_style_context().add_class("card-label")
        self._reg(ilbl, "hardware_info")
        c_inf.pack_start(ilbl, False, False, 2)
        self.info_vals: dict[str, Gtk.Label] = {}
        for ikey, default in [
            ("model", "oraimo SpaceBuds Z (OTW-625)"),
            ("protocol", "Bluetrum AB Mate (RFCOMM Ch. 1)"),
            ("firmware", "--"),
            ("main_bud", "--"),
            ("mac_addr", "--"),
        ]:
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
            k = Gtk.Label(label="", xalign=0.0)
            k.get_style_context().add_class("row-sub")
            self._reg(k, ikey)
            v = Gtk.Label(label=default, xalign=1.0)
            v.get_style_context().add_class("row-title")
            if ikey == "mac_addr":
                v.get_style_context().add_class("mono")
            row.pack_start(k, True, True, 0)
            row.pack_end(v, False, False, 0)
            c_inf.pack_start(row, False, False, 0)
            self.info_vals[ikey] = v

    # --- Offscreen EQ Response Curve (PyCairo -> PNG Pixbuf, with pure SVG fallback) ---
    def _refresh_eq_curve_image(self) -> None:
        w, h = 416, 96
        raw_png: bytes | None = None
        if cairo is not None:
            try:
                surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
                cr = cairo.Context(surf)
                r = 12.0
                cr.new_sub_path()
                cr.arc(w - r, r, r, -1.5708, 0)
                cr.arc(w - r, h - r, r, 0, 1.5708)
                cr.arc(r, h - r, r, 1.5708, 3.1416)
                cr.arc(r, r, r, 3.1416, 4.7124)
                cr.close_path()
                cr.set_source_rgb(0.051, 0.063, 0.086)
                cr.fill_preserve()
                cr.set_source_rgba(1, 1, 1, 0.08)
                cr.set_line_width(1.0)
                cr.stroke()

                mid_y = h / 2.0
                cr.save()
                cr.set_dash([4.0, 4.0])
                cr.set_source_rgba(1, 1, 1, 0.14)
                cr.move_to(10, mid_y)
                cr.line_to(w - 10, mid_y)
                cr.stroke()
                cr.restore()

                pad_x, pad_y = 14.0, 12.0
                n = len(self.local_gains)
                if n >= 2:
                    step = (w - pad_x * 2) / (n - 1)
                    pts = []
                    for i, g in enumerate(self.local_gains):
                        x = pad_x + i * step
                        norm = (12.0 - max(-12, min(12, g))) / 24.0
                        y = pad_y + norm * (h - pad_y * 2)
                        pts.append((x, y))

                    def trace_curve() -> None:
                        cr.move_to(pts[0][0], pts[0][1])
                        for i in range(n - 1):
                            x0, y0 = pts[i]
                            x1, y1 = pts[i + 1]
                            cx = (x0 + x1) / 2.0
                            cr.curve_to(cx, y0, cx, y1, x1, y1)

                    trace_curve()
                    cr.line_to(pts[-1][0], h - 2)
                    cr.line_to(pts[0][0], h - 2)
                    cr.close_path()
                    grad = cairo.LinearGradient(0, 0, 0, h)
                    grad.add_color_stop_rgba(0.0, 0.761, 1.0, 0.180, 0.28)
                    grad.add_color_stop_rgba(1.0, 0.761, 1.0, 0.180, 0.0)
                    cr.set_source(grad)
                    cr.fill()

                    trace_curve()
                    cr.set_source_rgb(0.761, 1.0, 0.180)
                    cr.set_line_width(2.5)
                    cr.set_line_cap(cairo.LINE_CAP_ROUND)
                    cr.set_line_join(cairo.LINE_JOIN_ROUND)
                    cr.stroke()

                buf = io.BytesIO()
                surf.write_to_png(buf)
                raw_png = buf.getvalue()
            except Exception:
                raw_png = None

        if raw_png:
            try:
                loader = GdkPixbuf.PixbufLoader.new_with_type("png")
                loader.write(raw_png)
                loader.close()
                self.eq_img.set_from_pixbuf(loader.get_pixbuf())
                return
            except Exception:
                pass

        # Pure-SVG fallback if pycairo is unavailable
        pad_x, pad_y = 14.0, 12.0
        n = max(2, len(self.local_gains))
        step = (w - pad_x * 2) / (n - 1)
        pts = [(pad_x + i * step, pad_y + ((12.0 - max(-12, min(12, g))) / 24.0) * (h - pad_y * 2)) for i, g in enumerate(self.local_gains)]
        d = f"M {pts[0][0]:.1f} {pts[0][1]:.1f}"
        for i in range(len(pts) - 1):
            x0, y0 = pts[i]
            x1, y1 = pts[i + 1]
            cx = (x0 + x1) / 2.0
            d += f" C {cx:.1f} {y0:.1f}, {cx:.1f} {y1:.1f}, {x1:.1f} {y1:.1f}"
        svg = (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}">'
            f'<rect x="0.5" y="0.5" width="{w-1}" height="{h-1}" rx="12" fill="#0D1016" stroke="rgba(255,255,255,0.08)"/>'
            f'<line x1="10" y1="{h/2:.1f}" x2="{w-10}" y2="{h/2:.1f}" stroke="rgba(255,255,255,0.14)" stroke-dasharray="4 4"/>'
            f'<path d="{d}" fill="none" stroke="#C2FF2E" stroke-width="2.5" stroke-linecap="round"/>'
            f'</svg>'
        ).encode("utf-8")
        try:
            loader = GdkPixbuf.PixbufLoader.new_with_type("svg")
            loader.write(svg)
            loader.close()
            self.eq_img.set_from_pixbuf(loader.get_pixbuf())
        except Exception:
            pass

    # --- Threading & Alerts ---
    def _run_async(self, fn: Callable[[], Any], on_ok: Callable[[Any], None] | None = None, silent_error: bool = False) -> None:
        def worker() -> None:
            try:
                res = fn()
                if on_ok is not None:
                    GLib.idle_add(on_ok, res)
            except Exception as exc:
                if not silent_error:
                    GLib.idle_add(self._show_alert, str(exc), False)

        threading.Thread(target=worker, daemon=True).start()

    def _run_cmd(self, fn: Callable[[], dict], ok_msg: str | None = None) -> None:
        def done(st: dict) -> bool:
            self._render_state(st)
            if ok_msg:
                self._show_alert(ok_msg, True)
            return False

        self._run_async(fn, on_ok=done)

    def _show_alert(self, msg: str, success: bool = False) -> bool:
        if self._alert_timer_id is not None:
            GLib.source_remove(self._alert_timer_id)
            self._alert_timer_id = None
        ctx = self.alert_box.get_style_context()
        if success:
            ctx.add_class("success")
        else:
            ctx.remove_class("success")
        self.alert_lbl.set_text(msg)
        self.alert_box.show_all()
        if success:
            self._alert_timer_id = GLib.timeout_add(3200, self._hide_alert)
        return False

    def _hide_alert(self) -> bool:
        self._alert_timer_id = None
        self.alert_box.hide()
        return False

    # --- Handlers ---
    def _on_client_state(self, snapshot: dict) -> None:
        GLib.idle_add(self._render_state, snapshot)

    def _toggle_lang(self) -> None:
        self.lang = "ar" if self.lang == "en" else "en"
        Gtk.Widget.set_default_direction(
            Gtk.TextDirection.RTL if self.lang == "ar" else Gtk.TextDirection.LTR
        )
        self._apply_language()
        self._render_state(self.state)

    def _apply_language(self) -> None:
        self._updating_ui = True
        try:
            self.lang_btn.set_label("EN" if self.lang == "ar" else "عربي")
            for w, key in self._i18n_labels:
                if isinstance(w, Gtk.Button):
                    w.set_label(self.t(key))
                elif isinstance(w, Gtk.Label):
                    w.set_text(self.t(key))
            for lbl, key in self.key_labels:
                lbl.set_text(self.t(key))
            for cb in self.key_combos.values():
                active = cb.get_active()
                cb.remove_all()
                for fid in KEY_FN_IDS:
                    cb.append_text(self.t(f"fn_{fid}"))
                if active >= 0:
                    cb.set_active(active)
        finally:
            self._updating_ui = False

    def _on_toggle_connect(self) -> None:
        if self.state.get("connected"):
            msg = "تم فصل قناة التحكم — تقدر تفتح تطبيق الموبايل دلوقتي" if self.lang == "ar" else "Control channel released"
            self._run_cmd(lambda: self.client.disconnect(), ok_msg=msg)
        else:
            self._on_connect_mac()

    def _on_connect_mac(self) -> None:
        mac = self.mac_entry.get_text().strip() or None
        self._run_cmd(lambda: self.client.connect(mac), ok_msg=self.t("connected"))

    def _on_refresh(self) -> None:
        if self.state.get("connected"):
            self._run_cmd(lambda: self.client.refresh_all())
        else:
            self._on_connect_mac()

    def _on_vol_changed(self, scale: Gtk.Scale) -> None:
        if self._updating_ui:
            return
        pct = int(round(scale.get_value()))
        self._vol_ignore_until = time.monotonic() + 1.2
        self.vol_val_lbl.set_text(f"{pct}%")
        self._highlight_vol_chips(pct)
        if self._vol_timer_id is not None:
            GLib.source_remove(self._vol_timer_id)
        self._vol_timer_id = GLib.timeout_add(150, self._send_vol_debounced, pct)

    def _send_vol_debounced(self, pct: int) -> bool:
        self._vol_timer_id = None
        if self.state.get("connected"):
            self._run_cmd(lambda p=pct: self.client.set_earbud_volume(p))
        return False

    def _on_vol_preset(self, pct: int) -> None:
        self._vol_ignore_until = time.monotonic() + 1.0
        if self._vol_timer_id is not None:
            GLib.source_remove(self._vol_timer_id)
            self._vol_timer_id = None
        self._updating_ui = True
        self.vol_scale.set_value(pct)
        self._updating_ui = False
        self.vol_val_lbl.set_text(f"{pct}%")
        self._highlight_vol_chips(pct)
        msg = f"تم ضبط صوت السماعة الداخلي على {pct}%" if self.lang == "ar" else f"Earbuds internal volume set to {pct}%"
        self._run_cmd(lambda p=pct: self.client.set_earbud_volume(p), ok_msg=msg)

    def _on_switch(self, active: bool, handler: Callable[[bool], None]) -> bool:
        if self._updating_ui:
            return False
        handler(bool(active))
        return False

    def _on_find(self, side: str) -> None:
        cur = self.state.get("find_side") if self.state.get("find_active") else None
        nxt = "off" if cur == side else side
        self._run_cmd(lambda: self.client.set_find_device(nxt))

    def _on_eq_preset(self, preset: str) -> None:
        self._eq_ignore_until = 0.0
        if self._eq_timer_id is not None:
            GLib.source_remove(self._eq_timer_id)
            self._eq_timer_id = None
        msg = "تم تطبيق وضع الصوت" if self.lang == "ar" else "EQ preset applied"
        self._run_cmd(lambda: self.client.set_eq(preset=preset), ok_msg=msg)

    def _on_eq_scale_changed(self, idx: int, val: int) -> None:
        if self._updating_ui:
            return
        self._eq_ignore_until = time.monotonic() + 1.4
        self.local_gains[idx] = val
        self.eq_db_lbls[idx].set_text(f"+{val}" if val > 0 else str(val))
        self.eq_badge.set_text("Custom")
        for b in self.eq_preset_btns.values():
            b.get_style_context().remove_class("active")
        self._refresh_eq_curve_image()
        if self._eq_timer_id is not None:
            GLib.source_remove(self._eq_timer_id)
        self._eq_timer_id = GLib.timeout_add(240, self._send_eq_debounced)

    def _send_eq_debounced(self) -> bool:
        self._eq_timer_id = None
        if self.state.get("connected"):
            gains = list(self.local_gains)
            self._run_cmd(lambda g=gains: self.client.set_eq(preset="custom", gains=g))
        return False

    def _on_eq_apply(self) -> None:
        self._eq_ignore_until = 0.0
        if self._eq_timer_id is not None:
            GLib.source_remove(self._eq_timer_id)
            self._eq_timer_id = None
        gains = list(self.local_gains)
        msg = "تم حفظ الـ EQ المخصص على السماعة" if self.lang == "ar" else "Custom EQ applied"
        self._run_cmd(lambda g=gains: self.client.set_eq(preset="custom", gains=g), ok_msg=msg)

    def _on_key_changed(self, gesture: str, cb: Gtk.ComboBoxText) -> None:
        if self._updating_ui:
            return
        idx = cb.get_active()
        if 0 <= idx < len(KEY_FN_IDS):
            fid = KEY_FN_IDS[idx]
            msg = "تم حفظ تخصيص اللمس" if self.lang == "ar" else "Touch control updated"
            self._run_cmd(lambda: self.client.set_key_mapping(gesture, fid), ok_msg=msg)

    def _load_paired_devices_bg(self) -> None:
        devs = discover_paired_devices()
        GLib.idle_add(self._populate_paired, devs)

    def _populate_paired(self, devs: list[Any]) -> bool:
        self._updating_ui = True
        try:
            self.paired_combo.remove_all()
            self._paired_macs.clear()
            cur = (self.state.get("mac") or "").upper()
            sel_idx = -1
            for i, d in enumerate(devs):
                self._paired_macs.append(d.mac)
                self.paired_combo.append_text(f"{d.name} ({d.mac})" + (" •" if d.connected else ""))
                if d.mac.upper() == cur:
                    sel_idx = i
            if sel_idx >= 0:
                self.paired_combo.set_active(sel_idx)
        finally:
            self._updating_ui = False
        return False

    def _on_paired_pick(self, cb: Gtk.ComboBoxText) -> None:
        if self._updating_ui:
            return
        idx = cb.get_active()
        if 0 <= idx < len(self._paired_macs):
            self.mac_entry.set_text(self._paired_macs[idx])

    def _on_rename(self) -> None:
        name = self.rename_entry.get_text().strip()
        if not name:
            return
        msg = "تم تغيير اسم السماعة" if self.lang == "ar" else "Bluetooth name updated"
        self._run_cmd(lambda: self.client.rename_device(name), ok_msg=msg)

    # --- Render ---
    def _highlight_vol_chips(self, pct: int | None) -> None:
        for p, btn in self.vol_chips.items():
            ctx = btn.get_style_context()
            if pct is not None and p == pct:
                ctx.add_class("active")
            else:
                ctx.remove_class("active")

    def _render_state(self, s: dict[str, Any]) -> bool:
        self._updating_ui = True
        try:
            self.state = s
            connected = bool(s.get("connected"))
            self.title_lbl.set_text(s.get("name") or "oraimo SpaceBuds Z")
            dctx = self.dot_lbl.get_style_context()
            if connected:
                dctx.add_class("online")
            else:
                dctx.remove_class("online")
            self.conn_lbl.set_text(self.t("connected") if connected else self.t("disconnected"))

            cctx = self.conn_btn.get_style_context()
            if connected:
                self.conn_btn.set_label(self.t("disconnect"))
                cctx.add_class("danger")
            else:
                self.conn_btn.set_label(self.t("connect"))
                cctx.remove_class("danger")

            fw = s.get("firmware") or ""
            if fw:
                self.fw_lbl.set_text(fw)
                self.fw_lbl.show()
            else:
                self.fw_lbl.hide()

            self.tws_lbl.set_text("TWS OK" if s.get("tws_connected") else "SINGLE")

            bat = s.get("battery") or {}
            for side in ("left", "case", "right"):
                pct_lbl, bar, chg_lbl = self.bat_widgets[side]
                info = bat.get(side) or {}
                pct = info.get("percent")
                chg = bool(info.get("charging"))
                bctx = bar.get_style_context()
                if pct is None:
                    pct_lbl.set_text("--%")
                    bar.set_fraction(0.0)
                    bctx.remove_class("low")
                    chg_lbl.set_text("")
                else:
                    pct_lbl.set_text(f"{pct}%")
                    bar.set_fraction(max(0.04, min(1.0, pct / 100.0)))
                    if pct <= 20 and not chg:
                        bctx.add_class("low")
                    else:
                        bctx.remove_class("low")
                    chg_lbl.set_text(self.t("charging") if chg else "")

            # ANC
            anc_mode = s.get("anc_mode") or "off"
            anc_map = {"anc": self.t("anc_on"), "off": self.t("anc_off"), "transparency": self.t("anc_trans")}
            self.anc_val_lbl.set_text(anc_map.get(anc_mode, self.t("anc_off")))
            for mode, btn in self.anc_btns.items():
                btn.set_sensitive(connected)
                ctx = btn.get_style_context()
                if mode == anc_mode:
                    ctx.add_class("active")
                else:
                    ctx.remove_class("active")

            # Earbuds internal volume
            if time.monotonic() >= self._vol_ignore_until:
                ev = s.get("earbud_volume")
                self.vol_val_lbl.set_text("--%" if ev is None else f"{ev}%")
                if ev is not None:
                    self.vol_scale.set_value(ev)
                self._highlight_vol_chips(ev)
            self.vol_scale.set_sensitive(connected)
            for btn in self.vol_chips.values():
                btn.set_sensitive(connected)

            # Switches
            self.sw_game.set_active(bool(s.get("game_mode")))
            self.sw_game.set_sensitive(connected)
            self.sw_mp.set_active(bool(s.get("multipoint_enabled")))
            self.sw_mp.set_sensitive(connected)

            active_ring = s.get("find_side") if s.get("find_active") else None
            for side, btn in self.find_btns.items():
                ctx = btn.get_style_context()
                if active_ring == side:
                    ctx.add_class("active")
                else:
                    ctx.remove_class("active")

            # Multipoint list
            mp_devs = s.get("multipoint_devices") or []
            self.mp_cnt_lbl.set_text(str(len(mp_devs)))
            for child in self.mp_list_box.get_children():
                self.mp_list_box.remove(child)
            if not mp_devs:
                empty = Gtk.Label(label=self.t("no_mp_devices"))
                empty.get_style_context().add_class("row-sub")
                empty.set_margin_top(6)
                empty.set_margin_bottom(6)
                self.mp_list_box.pack_start(empty, False, False, 0)
            else:
                for d in mp_devs:
                    item = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
                    item.get_style_context().add_class("mp-item")
                    meta = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
                    nm = Gtk.Label(label=d.get("name") or d.get("mac", ""), xalign=0.0)
                    nm.get_style_context().add_class("row-title")
                    mc = Gtk.Label(label=d.get("mac", ""), xalign=0.0)
                    mc.get_style_context().add_class("row-sub")
                    mc.get_style_context().add_class("mono")
                    meta.pack_start(nm, False, False, 0)
                    meta.pack_start(mc, False, False, 0)
                    item.pack_start(meta, True, True, 0)

                    is_ep = bool(d.get("connected"))
                    st_lbl = Gtk.Label(label=self.t("ep_connected") if is_ep else self.t("ep_idle"))
                    st_lbl.set_valign(Gtk.Align.CENTER)
                    st_lbl.get_style_context().add_class("mp-status")
                    if not is_ep:
                        st_lbl.get_style_context().add_class("idle")
                    item.pack_start(st_lbl, False, False, 0)

                    act_name = "disconnect" if is_ep else "connect"
                    mac_val = d.get("mac", "")
                    abtn = Gtk.Button(label=self.t("ep_disconnect") if is_ep else self.t("ep_connect"))
                    abtn.set_valign(Gtk.Align.CENTER)
                    abtn.get_style_context().add_class("oled-btn")
                    abtn.connect(
                        "clicked",
                        lambda _b, a=act_name, m=mac_val: self._run_cmd(lambda: self.client.multipoint_device_action(a, m)),
                    )
                    item.pack_end(abtn, False, False, 0)
                    self.mp_list_box.pack_start(item, False, False, 0)
            self.mp_list_box.show_all()

            # EQ
            eq = s.get("eq") or {}
            if time.monotonic() >= self._eq_ignore_until:
                preset = eq.get("preset") or "custom"
                self.eq_badge.set_text("HavyBass" if preset == "havybass" else preset.title())
                for pid, btn in self.eq_preset_btns.items():
                    btn.set_sensitive(connected)
                    ctx = btn.get_style_context()
                    if pid == preset:
                        ctx.add_class("active")
                    else:
                        ctx.remove_class("active")
                gains = eq.get("gains") or [0] * 10
                if len(gains) == 10:
                    self.local_gains = [int(x) for x in gains]
                    for i, val in enumerate(self.local_gains):
                        self.eq_scales[i].set_value(val)
                        self.eq_db_lbls[i].set_text(f"+{val}" if val > 0 else str(val))
                    self._refresh_eq_curve_image()
            for sc in self.eq_scales:
                sc.set_sensitive(connected)
            self.eq_reset_btn.set_sensitive(connected)
            self.eq_apply_btn.set_sensitive(connected)

            # Keys
            keys = s.get("keys") or {}
            for gkey, cb in self.key_combos.items():
                cb.set_sensitive(connected)
                if gkey in keys:
                    try:
                        cb.set_active(KEY_FN_IDS.index(int(keys[gkey])))
                    except ValueError:
                        pass

            # Info
            self.info_vals["firmware"].set_text(fw or "--")
            self.info_vals["main_bud"].set_text((s.get("main_side") or "--").upper())
            self.info_vals["mac_addr"].set_text(s.get("mac") or "--")
            if not self.mac_entry.has_focus() and s.get("mac"):
                self.mac_entry.set_text(s["mac"])
            if not self.rename_entry.has_focus() and s.get("name"):
                self.rename_entry.set_text(s["name"])
            self.rename_btn.set_sensitive(connected)
        finally:
            self._updating_ui = False
        return False

    def _on_destroy(self, *_args: Any) -> None:
        try:
            self.client.disconnect()
        except Exception:
            pass
        Gtk.main_quit()

    def run(self) -> int:
        self.win.show_all()
        Gtk.main()
        return 0


def launch_native_gtk_app(mac: str | None = None, auto_connect: bool = True) -> int:
    app = SpaceBudsGtkApp(mac=mac, auto_connect=auto_connect)
    return app.run()
