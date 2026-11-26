"""Cross-platform 100% offline native desktop launcher (pure GTK3 on Linux, pure tkinter on Windows)."""

from __future__ import annotations

import platform
import time
import webbrowser

from .client import SpaceBudsClient
from .server import start_background_server


def _try_launch_native_gtk(mac: str | None, auto_connect: bool) -> bool:
    """Launch 100% offline pure-Python GTK3 + Cairo OLED GUI on Linux (zero WebKit, zero 127.0.0.1)."""
    try:
        from .gtk_gui import launch_native_gtk_app
    except Exception:
        return False
    try:
        launch_native_gtk_app(mac=mac, auto_connect=auto_connect)
        return True
    except Exception:
        return False


def _try_launch_native_tk(mac: str | None, auto_connect: bool) -> bool:
    """Launch 100% offline pure-Python tkinter OLED GUI (default on Windows, fallback on Linux)."""
    try:
        from .native_gui import launch_native_tk_app
    except Exception:
        return False
    try:
        launch_native_tk_app(mac=mac, auto_connect=auto_connect)
        return True
    except Exception:
        return False


def launch_desktop_app(
    mac: str | None = None,
    port: int = 0,
    force_browser: bool = False,
    auto_connect: bool = True,
    force_tk: bool = False,
) -> int:
    # 100% offline native Python desktop GUI (no Chrome, no Edge, no WebKit, no 127.0.0.1!)
    if not force_browser:
        if force_tk:
            if _try_launch_native_tk(mac=mac, auto_connect=auto_connect):
                return 0
        elif platform.system() == "Linux":
            if _try_launch_native_gtk(mac=mac, auto_connect=auto_connect):
                return 0
            if _try_launch_native_tk(mac=mac, auto_connect=auto_connect):
                return 0
        else:
            if _try_launch_native_tk(mac=mac, auto_connect=auto_connect):
                return 0
            if _try_launch_native_gtk(mac=mac, auto_connect=auto_connect):
                return 0

    # Only start optional local HTTP web UI when user explicitly passes --web (or no GUI toolkit exists)
    client = SpaceBudsClient(mac=mac)
    if auto_connect:
        try:
            client.connect()
        except Exception:
            pass

    srv, url = start_background_server(client, port=port)
    try:
        print(f"SpaceBuds Z Control running at {url} (Press Ctrl+C to quit)")
        webbrowser.open(url)
        while True:
            time.sleep(0.5)
    except KeyboardInterrupt:
        return 0
    finally:
        client.disconnect()
        srv.shutdown()
