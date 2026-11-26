"""Cross-platform RFCOMM Bluetooth client & device discovery for SpaceBuds Z."""

from __future__ import annotations

from dataclasses import dataclass
import json
import os
from pathlib import Path
import platform
import queue
import re
import socket
import subprocess
import threading
import time
from typing import Callable

from .audio_chime import StereoChimePlayer
from .protocol import (
    AncMode,
    Cmd,
    DEFAULT_RFCOMM_CHANNEL,
    DEFAULT_SPACEBUDS_MAC,
    DeviceState,
    EQ_PRESETS,
    Frame,
    FrameStreamParser,
    FrameType,
    InfoId,
    KeyFunction,
    KeyType,
    MultipointTlv,
    apply_tlvs_to_state,
    build_anc_payload,
    build_device_info_query,
    build_eq_payload,
    build_find_device_payload,
    build_game_mode_payload,
    build_key_payload,
    build_multipoint_action_payload,
    build_multipoint_enable_payload,
    build_rename_payload,
    build_volume_payload,
    encode_frame,
    parse_tlvs,
)


class SpaceBudsError(RuntimeError):
    """Base error for Bluetooth transport or protocol failures."""


@dataclass(slots=True)
class PairedDevice:
    mac: str
    name: str
    connected: bool = False

    def to_dict(self) -> dict[str, str | bool]:
        return {"mac": self.mac, "name": self.name, "connected": self.connected}


def get_config_path() -> Path:
    if platform.system() == "Windows":
        base = Path(os.environ.get("APPDATA", Path.home()))
        return base / "spacebuds-z" / "config.json"
    base = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    return base / "spacebuds-z" / "config.json"


def load_saved_mac() -> str:
    cfg = get_config_path()
    try:
        data = json.loads(cfg.read_text(encoding="utf-8"))
        mac = str(data.get("mac", "")).strip()
        if re.fullmatch(r"([0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}", mac):
            return mac.upper()
    except OSError:
        pass
    except ValueError:
        pass
    return DEFAULT_SPACEBUDS_MAC


def save_mac(mac: str) -> None:
    cfg = get_config_path()
    try:
        cfg.parent.mkdir(parents=True, exist_ok=True)
        cfg.write_text(json.dumps({"mac": mac.upper()}, indent=2), encoding="utf-8")
    except OSError:
        pass


def discover_paired_devices() -> list[PairedDevice]:
    """List paired Bluetooth devices on Linux (bluetoothctl) or Windows (Registry/PowerShell)."""
    system = platform.system()
    if system == "Linux":
        return _discover_linux()
    if system == "Windows":
        return _discover_windows()
    return [PairedDevice(mac=load_saved_mac(), name="oraimo SpaceBuds Z")]


def _discover_linux() -> list[PairedDevice]:
    connected_macs: set[str] = set()
    try:
        res = subprocess.run(
            ["bluetoothctl", "devices", "Connected"],
            capture_output=True,
            text=True,
            timeout=4,
            check=False,
        )
        for line in res.stdout.splitlines():
            m = re.match(r"Device\s+([0-9A-Fa-f:]{17})\s+(.*)", line.strip())
            if m:
                connected_macs.add(m.group(1).upper())
    except OSError:
        pass

    devices: list[PairedDevice] = []
    try:
        res = subprocess.run(
            ["bluetoothctl", "devices"],
            capture_output=True,
            text=True,
            timeout=4,
            check=False,
        )
        for line in res.stdout.splitlines():
            m = re.match(r"Device\s+([0-9A-Fa-f:]{17})\s+(.*)", line.strip())
            if m:
                mac = m.group(1).upper()
                name = m.group(2).strip()
                # Ignore BLE-only advertisement entries when classic paired exists
                if name.endswith(" BLE"):
                    continue
                devices.append(PairedDevice(mac=mac, name=name, connected=mac in connected_macs))
    except OSError:
        pass

    # Prioritize SpaceBuds Z / oraimo first
    devices.sort(
        key=lambda d: (
            0 if "spacebuds" in d.name.lower() else (1 if "oraimo" in d.name.lower() else 2),
            0 if d.connected else 1,
            d.name.lower(),
        )
    )
    return devices


def _discover_windows() -> list[PairedDevice]:
    """Read paired Bluetooth devices from Windows Registry (fast, no shell needed)."""
    devices: list[PairedDevice] = []
    try:
        import winreg  # type: ignore[import-not-found]

        root_path = r"SYSTEM\CurrentControlSet\Services\BTHPORT\Parameters\Devices"
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, root_path) as root:
            idx = 0
            while True:
                try:
                    subname = winreg.EnumKey(root, idx)
                    idx += 1
                except OSError:
                    break
                if not re.fullmatch(r"[0-9a-fA-F]{12}", subname):
                    continue
                mac = ":".join(subname[i : i + 2] for i in range(0, 12, 2)).upper()
                name = mac
                try:
                    with winreg.OpenKey(root, subname) as dev_key:
                        raw_name, _ = winreg.QueryValueEx(dev_key, "Name")
                        if isinstance(raw_name, bytes):
                            name = raw_name.split(b"\x00", 1)[0].decode("utf-8", errors="replace").strip() or mac
                        elif isinstance(raw_name, str):
                            name = raw_name.strip() or mac
                except OSError:
                    pass
                devices.append(PairedDevice(mac=mac, name=name, connected=False))
    except Exception:
        pass

    devices.sort(
        key=lambda d: (
            0 if "spacebuds" in d.name.lower() else (1 if "oraimo" in d.name.lower() else 2),
            d.name.lower(),
        )
    )
    return devices


def detect_default_mac() -> str:
    for dev in discover_paired_devices():
        if "spacebuds" in dev.name.lower() or "oraimo" in dev.name.lower():
            return dev.mac
    return load_saved_mac()


class SpaceBudsClient:
    """Thread-safe RFCOMM AB Mate client with live push notifications."""

    def __init__(self, mac: str | None = None) -> None:
        self.state = DeviceState(mac=(mac or detect_default_mac()).upper())
        self._sock: socket.socket | None = None
        self._seq = 0
        self._lock = threading.RLock()
        self._cmd_lock = threading.Lock()
        self._pending: dict[int, queue.Queue[Frame]] = {}
        self._reader_thread: threading.Thread | None = None
        self._stop_event = threading.Event()
        self._listeners: list[Callable[[dict], None]] = []
        self._chime = StereoChimePlayer()

    def add_listener(self, cb: Callable[[dict], None]) -> None:
        with self._lock:
            self._listeners.append(cb)

    def remove_listener(self, cb: Callable[[dict], None]) -> None:
        with self._lock:
            if cb in self._listeners:
                self._listeners.remove(cb)

    def _emit_state(self) -> None:
        snapshot = self.state.to_dict()
        with self._lock:
            listeners = list(self._listeners)
        for cb in listeners:
            try:
                cb(snapshot)
            except Exception:
                pass

    @property
    def is_connected(self) -> bool:
        with self._lock:
            return self._sock is not None and self.state.connected

    def connect(self, mac: str | None = None) -> dict:
        if mac:
            self.state.mac = mac.upper()
            save_mac(self.state.mac)

        if not hasattr(socket, "AF_BLUETOOTH"):
            raise SpaceBudsError(
                "This Python build lacks AF_BLUETOOTH support. Install Python 3.10+ from python.org (Windows) or system python3 (Linux)."
            )

        self.disconnect()

        sock = socket.socket(socket.AF_BLUETOOTH, socket.SOCK_STREAM, socket.BTPROTO_RFCOMM)
        sock.settimeout(5.0)
        try:
            sock.connect((self.state.mac, DEFAULT_RFCOMM_CHANNEL))
        except OSError as exc:
            sock.close()
            raise SpaceBudsError(
                f"Could not open RFCOMM channel 1 on {self.state.mac}: {exc}. "
                "Ensure the earbuds are connected to this computer in OS Bluetooth settings, "
                "and close the phone 'oraimo sound' app if it is holding the control channel."
            ) from exc

        sock.settimeout(0.5)
        with self._lock:
            self._sock = sock
            self._seq = 0
            self.state.connected = True
            self._stop_event.clear()
            self._reader_thread = threading.Thread(
                target=self._reader_loop,
                name="spacebuds-rfcomm-reader",
                daemon=True,
            )
            self._reader_thread.start()

        time.sleep(0.25)
        try:
            self.refresh_all()
        except SpaceBudsError:
            # Keep connected if earbuds pushed notify frames but phone app briefly contended
            pass
        self._emit_state()
        return self.state.to_dict()

    def disconnect(self) -> dict:
        self._chime.stop()
        self._stop_event.set()
        with self._lock:
            sock = self._sock
            self._sock = None
            self.state.connected = False
            self.state.find_active = False
            self.state.find_side = None
        if sock is not None:
            try:
                sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            try:
                sock.close()
            except OSError:
                pass
        if self._reader_thread and self._reader_thread.is_alive():
            self._reader_thread.join(timeout=1.0)
        self._emit_state()
        return self.state.to_dict()

    def _reader_loop(self) -> None:
        parser = FrameStreamParser()
        while not self._stop_event.is_set():
            with self._lock:
                sock = self._sock
            if sock is None:
                break
            try:
                data = sock.recv(1024)
            except socket.timeout:
                continue
            except OSError:
                break
            if not data:
                break
            for frame in parser.feed(data):
                self._handle_frame(frame)

        # Link dropped remotely
        with self._lock:
            was_connected = self.state.connected
            if self._sock is not None:
                try:
                    self._sock.close()
                except OSError:
                    pass
                self._sock = None
            self.state.connected = False
        if was_connected:
            self._emit_state()

    def _handle_frame(self, frame: Frame) -> None:
        if frame.frame_type == FrameType.NOTIFY or frame.cmd == Cmd.NOTIFY:
            tlvs = parse_tlvs(frame.payload)
            if tlvs:
                with self._lock:
                    apply_tlvs_to_state(self.state, tlvs)
                self._emit_state()
            return

        if frame.frame_type == FrameType.RESPONSE:
            if frame.cmd == Cmd.DEVICE_INFO and frame.payload:
                tlvs = parse_tlvs(frame.payload)
                if tlvs:
                    with self._lock:
                        apply_tlvs_to_state(self.state, tlvs)
            with self._lock:
                q = self._pending.get(frame.cmd)
            if q is not None:
                q.put(frame)

    def _send_command(self, cmd: int, payload: bytes, timeout: float = 2.0) -> Frame:
        with self._cmd_lock:
            with self._lock:
                sock = self._sock
                if sock is None or not self.state.connected:
                    raise SpaceBudsError("Not connected to SpaceBuds Z.")
                seq = self._seq
                self._seq = (self._seq + 1) & 0x0F
                q: queue.Queue[Frame] = queue.Queue()
                self._pending[cmd] = q

            raw = encode_frame(seq, cmd, payload, FrameType.REQUEST)
            try:
                sock.sendall(raw)
                return q.get(timeout=timeout)
            except queue.Empty as exc:
                raise SpaceBudsError(
                    f"Earbuds did not reply to cmd 0x{cmd:02X}. "
                    "Close the phone 'oraimo sound' app if it is open (SPP allows 1 app at a time)."
                ) from exc
            except OSError as exc:
                self.disconnect()
                raise SpaceBudsError(f"Bluetooth connection lost: {exc}") from exc
            finally:
                with self._lock:
                    self._pending.pop(cmd, None)

    def refresh_all(self) -> dict:
        """Query MTU first, then fetch battery, firmware, ANC, EQ, keys, and multipoint info."""
        self._send_command(Cmd.DEVICE_INFO, build_device_info_query([InfoId.MAX_PACKET_SIZE]), timeout=2.0)
        batches = [
            [InfoId.POWER, InfoId.FIRMWARE, InfoId.BT_NAME, InfoId.WORK_MODE, InfoId.ANC_MODE, InfoId.CAPABILITIES],
            [InfoId.EQ],
            [InfoId.KEY],
            [InfoId.TWS_CONNECTED, InfoId.MAIN_SIDE, InfoId.MULTIPOINT_STATUS, InfoId.MULTIPOINT_INFO],
        ]
        for batch in batches:
            try:
                self._send_command(Cmd.DEVICE_INFO, build_device_info_query(batch), timeout=1.5)
            except SpaceBudsError:
                pass
        self._emit_state()
        return self.state.to_dict()

    def set_anc(self, mode: str) -> dict:
        mapping = {"off": AncMode.OFF, "anc": AncMode.ANC, "on": AncMode.ANC, "transparency": AncMode.TRANSPARENCY}
        key = mode.strip().lower()
        if key not in mapping:
            raise ValueError(f"Unknown ANC mode: {mode}")
        anc_enum = mapping[key]
        resp = self._send_command(Cmd.ANC_MODE, build_anc_payload(anc_enum))
        if resp.payload and resp.payload[0] != 0:
            raise SpaceBudsError(f"Earbuds rejected ANC mode (code 0x{resp.payload[0]:02X})")
        self.state.anc_mode = int(anc_enum)
        self._emit_state()
        return self.state.to_dict()

    def set_game_mode(self, enabled: bool) -> dict:
        resp = self._send_command(Cmd.WORK_MODE, build_game_mode_payload(enabled))
        if resp.payload and resp.payload[0] != 0:
            raise SpaceBudsError(f"Earbuds rejected Game Mode (code 0x{resp.payload[0]:02X})")
        self.state.game_mode = bool(enabled)
        self._emit_state()
        return self.state.to_dict()

    def set_multipoint(self, enabled: bool) -> dict:
        resp = self._send_command(Cmd.MULTIPOINT, build_multipoint_enable_payload(enabled))
        tlvs = parse_tlvs(resp.payload)
        if tlvs and tlvs[0][1] and tlvs[0][1][0] != 0:
            raise SpaceBudsError(f"Earbuds rejected Multipoint change (code 0x{tlvs[0][1][0]:02X})")
        self.state.multipoint_enabled = bool(enabled)
        try:
            self._send_command(
                Cmd.DEVICE_INFO,
                build_device_info_query([InfoId.MULTIPOINT_STATUS, InfoId.MULTIPOINT_INFO]),
                timeout=1.5,
            )
        except SpaceBudsError:
            pass
        self._emit_state()
        return self.state.to_dict()

    def multipoint_device_action(self, action: str, mac: str) -> dict:
        actions = {
            "connect": MultipointTlv.CONNECT,
            "disconnect": MultipointTlv.DISCONNECT,
            "unpair": MultipointTlv.UNPAIR,
        }
        key = action.strip().lower()
        if key not in actions:
            raise ValueError(f"Unknown multipoint action: {action}")
        self._send_command(Cmd.MULTIPOINT, build_multipoint_action_payload(actions[key], mac))
        time.sleep(0.4)
        try:
            self._send_command(Cmd.DEVICE_INFO, build_device_info_query([InfoId.MULTIPOINT_INFO]), timeout=1.5)
        except SpaceBudsError:
            pass
        self._emit_state()
        return self.state.to_dict()

    def set_eq(self, preset: str | None = None, gains: list[int] | None = None) -> dict:
        if preset and preset.lower() in EQ_PRESETS and preset.lower() != "custom":
            mode, preset_gains = EQ_PRESETS[preset.lower()]
            target_gains = list(preset_gains)
        else:
            mode = 6
            if not gains or len(gains) != 10:
                raise ValueError("Custom EQ requires 10 integer band values (-12..+12)")
            target_gains = [max(-12, min(12, int(g))) for g in gains]
        resp = self._send_command(Cmd.EQ, build_eq_payload(mode, target_gains))
        if resp.payload and resp.payload[0] != 0:
            raise SpaceBudsError(f"Earbuds rejected EQ update (code 0x{resp.payload[0]:02X})")
        self.state.eq_mode = mode
        self.state.eq_gains = target_gains
        # Confirm directly from earbuds so UI stays 100% in sync with hardware
        try:
            self._send_command(Cmd.DEVICE_INFO, build_device_info_query([InfoId.EQ]), timeout=1.2)
        except SpaceBudsError:
            pass
        self._emit_state()
        return self.state.to_dict()

    def set_key_mapping(self, gesture: str, function_id: int) -> dict:
        try:
            ktype = KeyType[gesture.upper()]
        except KeyError as exc:
            raise ValueError(f"Unknown gesture: {gesture}") from exc
        kfunc = KeyFunction(int(function_id))
        self._send_command(Cmd.KEY, build_key_payload(ktype, kfunc))
        self.state.keys[ktype.name.lower()] = int(kfunc)
        self._emit_state()
        return self.state.to_dict()

    def set_find_device(self, enabled: bool | str) -> dict:
        if isinstance(enabled, str):
            side = enabled.strip().lower()
        else:
            side = "both" if enabled else "off"

        if side in ("off", "false", "0", "stop", "none", ""):
            self._chime.stop()
            self.state.find_active = False
            self.state.find_side = None
        else:
            if side not in ("left", "right", "both"):
                side = "both"
            try:
                self._chime.start(side, mac=self.state.mac)
            except RuntimeError as exc:
                raise SpaceBudsError(str(exc)) from exc
            self.state.find_active = True
            self.state.find_side = side

        self._emit_state()
        return self.state.to_dict()

    def set_earbud_volume(self, percent: int) -> dict:
        clamped = max(0, min(100, int(percent)))
        resp = self._send_command(Cmd.MUSIC_CONTROL, build_volume_payload(clamped))
        tlvs = parse_tlvs(resp.payload)
        if tlvs and tlvs[0][1] and tlvs[0][1][0] != 0:
            raise SpaceBudsError(f"Earbuds rejected volume update (code 0x{tlvs[0][1][0]:02X})")
        if not tlvs and resp.payload and resp.payload[0] != 0:
            raise SpaceBudsError(f"Earbuds rejected volume update (code 0x{resp.payload[0]:02X})")
        self.state.earbud_volume = clamped
        self._emit_state()
        return self.state.to_dict()

    def rename_device(self, new_name: str) -> dict:
        payload = build_rename_payload(new_name)
        resp = self._send_command(Cmd.BT_NAME, payload)
        if resp.payload and resp.payload[0] != 0:
            raise SpaceBudsError(f"Earbuds rejected rename (code 0x{resp.payload[0]:02X})")
        self.state.name = new_name.strip()
        self._emit_state()
        return self.state.to_dict()
