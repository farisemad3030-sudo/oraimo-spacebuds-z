"""Bluetrum AB Mate binary protocol codec for oraimo SpaceBuds Z (OTW-625).

Wire format (5-byte header + payload, no checksum):
    [seq: 4-bit][cmd: u8][type: u8][frag: u8][len: u8][payload...]
    type: 1=REQUEST, 2=RESPONSE, 3=NOTIFY
    frag: ((total_fragments - 1) << 4) | fragment_index
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import IntEnum
import struct
from typing import Iterable


XOR_KEY = 0xAD
DEFAULT_RFCOMM_CHANNEL = 1
DEFAULT_SPACEBUDS_MAC = "78:15:2D:61:55:B0"


class FrameType(IntEnum):
    REQUEST = 1
    RESPONSE = 2
    NOTIFY = 3


class Cmd(IntEnum):
    EQ = 0x20
    MUSIC_CONTROL = 0x21
    KEY = 0x22
    AUTO_SHUTDOWN = 0x23
    WORK_MODE = 0x25
    IN_EAR_DETECT = 0x26
    DEVICE_INFO = 0x27
    NOTIFY = 0x28
    LANGUAGE = 0x29
    FIND_DEVICE = 0x2A
    AUTO_ANSWER = 0x2B
    ANC_MODE = 0x2C
    BT_NAME = 0x2D
    LED_MODE = 0x2E
    MULTIPOINT = 0x33


class InfoId(IntEnum):
    POWER = 0x01
    FIRMWARE = 0x02
    BT_NAME = 0x03
    EQ = 0x04
    KEY = 0x05
    VOLUME = 0x06
    PLAY_STATE = 0x07
    WORK_MODE = 0x08
    IN_EAR = 0x09
    LANGUAGE = 0x0A
    ANC_MODE = 0x0C
    IS_TWS = 0x0D
    TWS_CONNECTED = 0x0E
    FW_CHECKSUM = 0x10
    ANC_GAIN = 0x11
    TRANSPARENCY_GAIN = 0x12
    ANC_GAIN_NUM = 0x13
    TRANSPARENCY_GAIN_NUM = 0x14
    MAIN_SIDE = 0x16
    PRODUCT_COLOR = 0x17
    MULTIPOINT_STATUS = 0x19
    MULTIPOINT_INFO = 0x1A
    CAPABILITIES = 0xFE
    MAX_PACKET_SIZE = 0xFF


class AncMode(IntEnum):
    OFF = 0
    ANC = 1
    TRANSPARENCY = 2


class WorkMode(IntEnum):
    NORMAL = 0
    GAMING = 1


class KeyType(IntEnum):
    LEFT_SINGLE = 0x01
    RIGHT_SINGLE = 0x02
    LEFT_DOUBLE = 0x03
    RIGHT_DOUBLE = 0x04
    LEFT_TRIPLE = 0x05
    RIGHT_TRIPLE = 0x06
    LEFT_LONG = 0x07
    RIGHT_LONG = 0x08


class KeyFunction(IntEnum):
    NONE = 0x00
    RECALL = 0x01
    ASSISTANT = 0x02
    PREVIOUS = 0x03
    NEXT = 0x04
    VOLUME_UP = 0x05
    VOLUME_DOWN = 0x06
    PLAY_PAUSE = 0x07
    GAME_MODE = 0x08
    ANC_MODE = 0x09


class MultipointTlv(IntEnum):
    STATUS = 0x01
    CONNECT = 0x02
    DISCONNECT = 0x03
    UNPAIR = 0x04
    REPORT = 0x05


class MusicControlType(IntEnum):
    VOLUME = 0x01
    PLAY = 0x02
    PAUSE = 0x03
    PREVIOUS = 0x04
    NEXT = 0x05


EQ_BAND_LABELS: tuple[str, ...] = (
    "31Hz",
    "62Hz",
    "125Hz",
    "250Hz",
    "500Hz",
    "1kHz",
    "2kHz",
    "4kHz",
    "8kHz",
    "16kHz",
)

# Official 10-band presets extracted from oraimo sound v1.3.1 for SpaceBuds Z (deviceType 620)
EQ_PRESETS: dict[str, tuple[int, list[int]]] = {
    "flat": (0, [0, 0, 0, 0, 0, 0, 0, 0, 0, 0]),
    "standard": (1, [-2, 0, 5, 4, -2, -2, 0, 0, 4, 4]),
    "havybass": (2, [3, 1, 0, -2, -4, -4, -2, 0, 1, 2]),
    "rock": (3, [0, 8, 8, 4, 0, 0, 0, 0, 5, 5]),
    "jazz": (4, [0, 0, 0, 4, 4, 4, 0, 5, 3, 4]),
    "vocal": (5, [-2, 0, 0, 2, 2, 0, 0, 0, 4, 4]),
    "custom": (6, [0, 0, 0, 0, 0, 0, 0, 0, 0, 0]),
}

EQ_MODE_TO_NAME: dict[int, str] = {mode: name for name, (mode, _) in EQ_PRESETS.items()}


@dataclass(slots=True)
class BatteryInfo:
    percent: int | None = None
    charging: bool = False

    def to_dict(self) -> dict[str, int | bool | None]:
        return {"percent": self.percent, "charging": self.charging}


@dataclass(slots=True)
class MultipointEndpoint:
    mac: str
    name: str
    connected: bool

    def to_dict(self) -> dict[str, str | bool]:
        return {"mac": self.mac, "name": self.name, "connected": self.connected}


@dataclass(slots=True)
class DeviceState:
    mac: str = DEFAULT_SPACEBUDS_MAC
    connected: bool = False
    name: str = "oraimo SpaceBuds Z"
    firmware: str = ""
    max_packet_size: int = 255
    left: BatteryInfo = field(default_factory=BatteryInfo)
    right: BatteryInfo = field(default_factory=BatteryInfo)
    case: BatteryInfo = field(default_factory=BatteryInfo)
    anc_mode: int = int(AncMode.OFF)
    game_mode: bool = False
    multipoint_enabled: bool = False
    multipoint_devices: list[MultipointEndpoint] = field(default_factory=list)
    eq_mode: int = 2
    eq_gains: list[int] = field(default_factory=lambda: [3, 1, 0, -2, -4, -4, -2, 0, 1, 2])
    keys: dict[str, int] = field(default_factory=dict)
    tws_connected: bool = True
    main_side: str = "right"
    find_active: bool = False
    find_side: str | None = None
    earbud_volume: int | None = None
    capabilities: dict[str, bool] = field(
        default_factory=lambda: {"tws": True, "spatial_3d": False, "multipoint": True, "anc": True}
    )

    def to_dict(self) -> dict:
        anc_names = {0: "off", 1: "anc", 2: "transparency"}
        return {
            "mac": self.mac,
            "connected": self.connected,
            "name": self.name,
            "firmware": self.firmware,
            "max_packet_size": self.max_packet_size,
            "battery": {
                "left": self.left.to_dict(),
                "right": self.right.to_dict(),
                "case": self.case.to_dict(),
            },
            "anc_mode": anc_names.get(self.anc_mode, "off"),
            "anc_mode_code": self.anc_mode,
            "game_mode": self.game_mode,
            "multipoint_enabled": self.multipoint_enabled,
            "multipoint_devices": [d.to_dict() for d in self.multipoint_devices],
            "eq": {
                "mode": self.eq_mode,
                "preset": EQ_MODE_TO_NAME.get(self.eq_mode, "custom"),
                "gains": list(self.eq_gains),
                "bands": list(EQ_BAND_LABELS),
            },
            "keys": dict(self.keys),
            "tws_connected": self.tws_connected,
            "main_side": self.main_side,
            "find_active": self.find_active,
            "find_side": self.find_side,
            "earbud_volume": self.earbud_volume,
            "capabilities": dict(self.capabilities),
        }


@dataclass(slots=True)
class Frame:
    seq: int
    cmd: int
    frame_type: int
    frag: int
    payload: bytes

    @property
    def total_fragments(self) -> int:
        return ((self.frag >> 4) & 0x0F) + 1

    @property
    def fragment_index(self) -> int:
        return self.frag & 0x0F


def xor_mac_bytes(raw: bytes) -> bytes:
    """Obfuscate or de-obfuscate a 6-byte Bluetooth MAC with Bluetrum XOR 0xAD."""
    if len(raw) != 6:
        raise ValueError(f"Expected 6 MAC bytes, got {len(raw)}")
    return bytes(b ^ XOR_KEY for b in raw)


def mac_str_to_bytes(mac: str) -> bytes:
    cleaned = mac.replace(":", "").replace("-", "").strip()
    if len(cleaned) != 12:
        raise ValueError(f"Invalid MAC address: {mac!r}")
    return bytes.fromhex(cleaned)


def mac_bytes_to_str(raw: bytes) -> str:
    if len(raw) != 6:
        raise ValueError(f"Expected 6 MAC bytes, got {len(raw)}")
    return ":".join(f"{b:02X}" for b in raw)


def encode_frame(
    seq: int,
    cmd: int,
    payload: bytes = b"",
    frame_type: int = FrameType.REQUEST,
    frag: int = 0,
) -> bytes:
    """Encode a single AB Mate frame."""
    if len(payload) > 255:
        raise ValueError("Single frame payload cannot exceed 255 bytes")
    return bytes([seq & 0x0F, cmd & 0xFF, frame_type & 0xFF, frag & 0xFF, len(payload)]) + payload


def parse_tlvs(payload: bytes) -> list[tuple[int, bytes]]:
    """Decode [id: u8][len: u8][value: len bytes] TLV sequence."""
    result: list[tuple[int, bytes]] = []
    i = 0
    n = len(payload)
    while i + 2 <= n:
        tlv_id = payload[i]
        tlv_len = payload[i + 1]
        if i + 2 + tlv_len > n:
            break
        result.append((tlv_id, payload[i + 2 : i + 2 + tlv_len]))
        i += 2 + tlv_len
    return result


def encode_tlv(tlv_id: int, value: bytes) -> bytes:
    return bytes([tlv_id & 0xFF, len(value) & 0xFF]) + value


def build_device_info_query(info_ids: Iterable[int]) -> bytes:
    return b"".join(bytes([int(i) & 0xFF, 0x00]) for i in info_ids)


def build_anc_payload(mode: AncMode) -> bytes:
    return bytes([int(mode)])


def build_game_mode_payload(enabled: bool) -> bytes:
    return bytes([1 if enabled else 0])


def build_find_device_payload(enabled: bool) -> bytes:
    return bytes([1 if enabled else 0])


def build_volume_payload(percent: int) -> bytes:
    """Build Bluetrum AB Mate CMD_MUSIC_CONTROL (0x21) volume TLV: [0x01, 0x01, 0..100]."""
    clamped = max(0, min(100, int(percent)))
    return encode_tlv(int(MusicControlType.VOLUME), bytes([clamped]))


def build_eq_payload(mode: int, gains: list[int]) -> bytes:
    if len(gains) != 10:
        raise ValueError("EQ requires exactly 10 band gains")
    clamped = [max(-12, min(12, int(g))) for g in gains]
    return bytes([10, mode & 0xFF]) + struct.pack("<10b", *clamped)


def build_key_payload(key_type: KeyType, key_function: KeyFunction) -> bytes:
    return encode_tlv(int(key_type), bytes([int(key_function)]))


def build_multipoint_enable_payload(enabled: bool) -> bytes:
    return encode_tlv(int(MultipointTlv.STATUS), bytes([1 if enabled else 0]))


def build_multipoint_action_payload(action: MultipointTlv, mac: str) -> bytes:
    return encode_tlv(int(action), xor_mac_bytes(mac_str_to_bytes(mac)))


def build_rename_payload(name: str) -> bytes:
    raw = name.strip().encode("utf-8")
    if not raw or len(raw) > 31:
        raise ValueError("Bluetooth name must be 1..31 UTF-8 bytes")
    return raw


def decode_battery_byte(b: int) -> BatteryInfo:
    pct = b & 0x7F
    charging = bool(b & 0x80)
    if pct == 0 or pct > 100:
        # 0x00 is reported by SpaceBuds Z for case when buds are out of case
        return BatteryInfo(percent=None if pct > 100 else (0 if charging else None), charging=charging)
    return BatteryInfo(percent=pct, charging=charging)


def parse_multipoint_endpoints(val: bytes) -> list[MultipointEndpoint]:
    """Decode INFO_MULTIPOINT_INFO (0x1A) payload."""
    endpoints: list[MultipointEndpoint] = []
    if len(val) < 2:
        return endpoints
    i = 1  # byte 0 is count
    n = len(val)
    while i < n:
        entry_len = val[i]
        i += 1
        if entry_len < 7 or i + entry_len > n:
            break
        obf_mac = val[i : i + 6]
        state_byte = val[i + 6]
        name_bytes = val[i + 7 : i + entry_len]
        i += entry_len
        mac = mac_bytes_to_str(xor_mac_bytes(obf_mac))
        name = name_bytes.decode("utf-8", errors="replace").strip() or mac
        endpoints.append(MultipointEndpoint(mac=mac, name=name, connected=bool(state_byte)))
    return endpoints


def apply_tlvs_to_state(state: DeviceState, tlvs: list[tuple[int, bytes]]) -> None:
    """Mutate DeviceState in place from parsed DeviceInfo/Notify TLVs."""
    for tid, val in tlvs:
        if tid == InfoId.POWER and len(val) >= 3:
            state.left = decode_battery_byte(val[0])
            state.right = decode_battery_byte(val[1])
            state.case = decode_battery_byte(val[2])
        elif tid == InfoId.FIRMWARE and len(val) == 4:
            # Observed on SpaceBuds Z: 05 02 00 00 -> v0.2.5
            v = struct.unpack("<I", val)[0]
            state.firmware = f"v{(v >> 16) & 0xFF}.{(v >> 8) & 0xFF}.{v & 0xFF}"
        elif tid == InfoId.BT_NAME and val:
            state.name = val.decode("utf-8", errors="replace").strip()
        elif tid == InfoId.EQ and len(val) >= 2:
            count = val[0]
            state.eq_mode = val[1]
            gain_bytes = val[2 : 2 + count]
            gains = list(struct.unpack(f"<{len(gain_bytes)}b", gain_bytes))
            while len(gains) < 10:
                gains.append(0)
            state.eq_gains = gains[:10]
        elif tid == InfoId.KEY and val:
            key_map: dict[str, int] = {}
            for k_id, k_val in parse_tlvs(val):
                if k_val:
                    try:
                        kname = KeyType(k_id).name.lower()
                    except ValueError:
                        kname = f"key_{k_id}"
                    key_map[kname] = k_val[0]
            if key_map:
                state.keys = key_map
        elif tid == InfoId.WORK_MODE and len(val) >= 1:
            state.game_mode = bool(val[0])
        elif tid == InfoId.VOLUME and len(val) >= 1:
            state.earbud_volume = max(0, min(100, int(val[0])))
        elif tid == InfoId.ANC_MODE and len(val) >= 1:
            state.anc_mode = int(val[0])
        elif tid == InfoId.TWS_CONNECTED and len(val) >= 1:
            state.tws_connected = bool(val[0])
        elif tid == InfoId.MAIN_SIDE and len(val) >= 1:
            state.main_side = "right" if val[0] == 1 else "left"
        elif tid == InfoId.MULTIPOINT_STATUS and len(val) >= 1:
            state.multipoint_enabled = bool(val[0])
        elif tid == InfoId.MULTIPOINT_INFO:
            state.multipoint_devices = parse_multipoint_endpoints(val)
        elif tid == InfoId.CAPABILITIES and len(val) >= 2:
            caps = struct.unpack("<H", val[:2])[0]
            state.capabilities = {
                "tws": bool(caps & 1),
                "spatial_3d": bool(caps & 2),
                "multipoint": bool(caps & 4),
                "anc": bool(caps & 8),
            }
        elif tid == InfoId.MAX_PACKET_SIZE and len(val) >= 1:
            state.max_packet_size = int(val[0])


class FrameStreamParser:
    """Incremental parser for AB Mate frames arriving over an RFCOMM byte stream."""

    def __init__(self) -> None:
        self._buf = bytearray()
        self._frag_buf: dict[tuple[int, int], dict[int, bytes]] = {}

    def feed(self, chunk: bytes) -> list[Frame]:
        self._buf.extend(chunk)
        completed: list[Frame] = []
        while len(self._buf) >= 5:
            seq = self._buf[0] & 0x0F
            cmd = self._buf[1]
            ftype = self._buf[2]
            frag = self._buf[3]
            plen = self._buf[4]
            # Resync if frame_type is invalid (garbage / stray bytes)
            if ftype not in (1, 2, 3):
                del self._buf[0]
                continue
            if len(self._buf) < 5 + plen:
                break
            payload = bytes(self._buf[5 : 5 + plen])
            del self._buf[: 5 + plen]
            frame = Frame(seq=seq, cmd=cmd, frame_type=ftype, frag=frag, payload=payload)
            if frame.total_fragments == 1:
                completed.append(frame)
            else:
                key = (cmd, ftype)
                parts = self._frag_buf.setdefault(key, {})
                parts[frame.fragment_index] = payload
                if len(parts) == frame.total_fragments:
                    merged = b"".join(parts[idx] for idx in range(frame.total_fragments))
                    del self._frag_buf[key]
                    completed.append(Frame(seq=seq, cmd=cmd, frame_type=ftype, frag=0, payload=merged))
        return completed
