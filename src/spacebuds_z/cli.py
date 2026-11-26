"""CLI + Desktop entry point for oraimo SpaceBuds Z Control."""

from __future__ import annotations

import argparse
import json
import sys

from . import __version__
from .client import SpaceBudsClient, SpaceBudsError, discover_paired_devices
from .desktop import launch_desktop_app
from .protocol import EQ_PRESETS, KeyFunction, KeyType


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="spacebuds-z",
        description="Desktop & CLI companion app for oraimo SpaceBuds Z (Linux & Windows)",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument("--mac", help="Override Bluetooth MAC address (default: auto-detect)")
    parser.add_argument("--port", type=int, default=0, help="Local HTTP port for desktop UI (0 = auto)")
    parser.add_argument("--web", action="store_true", help="Open UI in web browser instead of native window")
    parser.add_argument("--tk", action="store_true", help="Force pure-Python tkinter OLED GUI (no browser/WebKit)")
    parser.add_argument("--no-autoconnect", action="store_true", help="Open UI without auto-connecting SPP")

    sub = parser.add_subparsers(dest="command")
    sub.add_parser("gui", help="Launch desktop control panel (default)")
    sub.add_parser("devices", help="List paired Bluetooth devices")
    sub.add_parser("status", help="Read live battery, firmware, ANC, EQ, and multipoint status")

    p_anc = sub.add_parser("anc", help="Set noise control mode")
    p_anc.add_argument("mode", choices=["off", "anc", "transparency"])

    p_game = sub.add_parser("game", help="Toggle low-latency Game Mode")
    p_game.add_argument("state", choices=["on", "off"])

    p_mp = sub.add_parser("multipoint", help="Toggle Dual-Device Multipoint")
    p_mp.add_argument("state", choices=["on", "off"])

    p_eq = sub.add_parser("eq", help="Apply an EQ preset or 10 custom dB bands")
    p_eq.add_argument("preset", choices=list(EQ_PRESETS.keys()))
    p_eq.add_argument("--gains", nargs=10, type=int, help="10 integer dB values (-10..+10) for custom EQ")

    p_key = sub.add_parser("key", help="Remap earbud touch gesture")
    p_key.add_argument("gesture", choices=[k.name.lower() for k in KeyType])
    p_key.add_argument("action", choices=[f.name.lower() for f in KeyFunction])

    p_find = sub.add_parser("find", help="Ring earbuds to locate them")
    p_find.add_argument("state", choices=["on", "off"])

    p_vol = sub.add_parser("volume", help="Set earbuds internal hardware volume (0..100)")
    p_vol.add_argument("percent", type=int)

    p_ren = sub.add_parser("rename", help="Change Bluetooth broadcast name")
    p_ren.add_argument("name")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command in (None, "gui"):
        return launch_desktop_app(
            mac=args.mac,
            port=args.port,
            force_browser=args.web,
            auto_connect=not args.no_autoconnect,
            force_tk=args.tk,
        )

    if args.command == "devices":
        devs = [d.to_dict() for d in discover_paired_devices()]
        print(json.dumps(devs, indent=2, ensure_ascii=False))
        return 0

    client = SpaceBudsClient(mac=args.mac)
    try:
        client.connect()
        if args.command == "status":
            res = client.state.to_dict()
        elif args.command == "anc":
            res = client.set_anc(args.mode)
        elif args.command == "game":
            res = client.set_game_mode(args.state == "on")
        elif args.command == "multipoint":
            res = client.set_multipoint(args.state == "on")
        elif args.command == "eq":
            res = client.set_eq(preset=args.preset, gains=args.gains)
        elif args.command == "key":
            res = client.set_key_mapping(args.gesture, int(KeyFunction[args.action.upper()]))
        elif args.command == "find":
            res = client.set_find_device(args.state == "on")
        elif args.command == "volume":
            res = client.set_earbud_volume(args.percent)
        elif args.command == "rename":
            res = client.rename_device(args.name)
        else:
            parser.print_help()
            return 2
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0
    except (SpaceBudsError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    finally:
        client.disconnect()
