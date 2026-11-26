"""Local loopback HTTP API + SSE server for the SpaceBuds Z Desktop UI."""

from __future__ import annotations

from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib import resources
import json
from pathlib import Path
import queue
import threading
from typing import Any

from .client import SpaceBudsClient, SpaceBudsError, discover_paired_devices
from .protocol import EQ_PRESETS, KeyFunction, KeyType


WEB_DIR = Path(__file__).parent / "web"

MIME_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".ico": "image/x-icon",
    ".webmanifest": "application/manifest+json; charset=utf-8",
    ".json": "application/json; charset=utf-8",
}


class SpaceBudsHttpServer(ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(self, server_address: tuple[str, int], client: SpaceBudsClient) -> None:
        super().__init__(server_address, _RequestHandler)
        self.client = client


class _RequestHandler(BaseHTTPRequestHandler):
    server: SpaceBudsHttpServer  # type: ignore[assignment]

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return

    def _send_json(self, payload: dict[str, Any], status: int = HTTPStatus.OK) -> None:
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _read_json(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0") or "0")
        if length <= 0:
            return {}
        raw = self.rfile.read(min(length, 65536))
        data = json.loads(raw.decode("utf-8"))
        return data if isinstance(data, dict) else {}

    def _check_origin(self) -> bool:
        origin = self.headers.get("Origin")
        if not origin:
            return True
        return origin.startswith("http://127.0.0.1:") or origin.startswith("http://localhost:")

    def do_GET(self) -> None:
        path = self.path.split("?", 1)[0]
        if path == "/api/state":
            self._send_json({"ok": True, "state": self.server.client.state.to_dict()})
            return
        if path == "/api/devices":
            devs = [d.to_dict() for d in discover_paired_devices()]
            self._send_json({"ok": True, "devices": devs})
            return
        if path == "/api/meta":
            self._send_json(
                {
                    "ok": True,
                    "presets": {k: {"mode": m, "gains": g} for k, (m, g) in EQ_PRESETS.items()},
                    "key_types": [k.name.lower() for k in KeyType],
                    "key_functions": [{"id": int(f), "key": f.name.lower()} for f in KeyFunction],
                }
            )
            return
        if path == "/api/events":
            self._handle_sse()
            return
        self._serve_static(path)

    def do_POST(self) -> None:
        if not self._check_origin():
            self._send_json({"ok": False, "error": "Forbidden origin"}, HTTPStatus.FORBIDDEN)
            return

        path = self.path.split("?", 1)[0]
        c = self.server.client
        try:
            body = self._read_json()
            if path == "/api/connect":
                state = c.connect(body.get("mac"))
            elif path == "/api/disconnect":
                state = c.disconnect()
            elif path == "/api/refresh":
                state = c.refresh_all()
            elif path == "/api/anc":
                state = c.set_anc(str(body.get("mode", "off")))
            elif path == "/api/game-mode":
                state = c.set_game_mode(bool(body.get("enabled", False)))
            elif path == "/api/multipoint":
                state = c.set_multipoint(bool(body.get("enabled", True)))
            elif path == "/api/multipoint/action":
                state = c.multipoint_device_action(str(body.get("action", "")), str(body.get("mac", "")))
            elif path == "/api/eq":
                state = c.set_eq(preset=body.get("preset"), gains=body.get("gains"))
            elif path == "/api/key":
                state = c.set_key_mapping(str(body.get("gesture", "")), int(body.get("function_id", 0)))
            elif path == "/api/find":
                if "side" in body:
                    state = c.set_find_device(str(body.get("side", "off")))
                else:
                    state = c.set_find_device(bool(body.get("enabled", False)))
            elif path == "/api/volume":
                state = c.set_earbud_volume(int(body.get("percent", 100)))
            elif path == "/api/rename":
                state = c.rename_device(str(body.get("name", "")))
            else:
                self._send_json({"ok": False, "error": "Unknown endpoint"}, HTTPStatus.NOT_FOUND)
                return
            self._send_json({"ok": True, "state": state})
        except (SpaceBudsError, ValueError) as exc:
            self._send_json({"ok": False, "error": str(exc), "state": c.state.to_dict()}, HTTPStatus.BAD_REQUEST)
        except Exception as exc:
            self._send_json({"ok": False, "error": f"Internal error: {exc}"}, HTTPStatus.INTERNAL_SERVER_ERROR)

    def _handle_sse(self) -> None:
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "keep-alive")
        self.end_headers()

        ev_q: queue.Queue[dict] = queue.Queue()
        self.server.client.add_listener(ev_q.put)
        try:
            # Send initial state immediately
            initial = json.dumps(self.server.client.state.to_dict(), ensure_ascii=False)
            self.wfile.write(f"data: {initial}\n\n".encode("utf-8"))
            self.wfile.flush()
            while True:
                try:
                    snap = ev_q.get(timeout=15.0)
                    msg = f"data: {json.dumps(snap, ensure_ascii=False)}\n\n"
                except queue.Empty:
                    msg = ": keepalive\n\n"
                self.wfile.write(msg.encode("utf-8"))
                self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, OSError):
            pass
        finally:
            self.server.client.remove_listener(ev_q.put)

    def _serve_static(self, path: str) -> None:
        rel = "index.html" if path in ("", "/") else path.lstrip("/")
        if "/" in rel or "\\" in rel or ".." in rel:
            self._send_json({"ok": False, "error": "Not found"}, HTTPStatus.NOT_FOUND)
            return
        data: bytes | None = None
        target = (WEB_DIR / rel).resolve()
        if target.is_file() and WEB_DIR.resolve() in target.parents:
            data = target.read_bytes()
        else:
            try:
                res = resources.files("spacebuds_z").joinpath("web", rel)
                if res.is_file():
                    data = res.read_bytes()
            except Exception:
                data = None
        if data is None:
            self._send_json({"ok": False, "error": "Not found"}, HTTPStatus.NOT_FOUND)
            return
        ctype = MIME_TYPES.get(Path(rel).suffix.lower(), "application/octet-stream")
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def start_background_server(client: SpaceBudsClient, port: int = 0) -> tuple[SpaceBudsHttpServer, str]:
    srv = SpaceBudsHttpServer(("127.0.0.1", port), client)
    actual_port = srv.server_address[1]
    thread = threading.Thread(target=srv.serve_forever, name="spacebuds-http", daemon=True)
    thread.start()
    return srv, f"http://127.0.0.1:{actual_port}/"
