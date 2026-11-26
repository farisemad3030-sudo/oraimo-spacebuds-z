"""Cross-platform stereo locating chime for Find My Earbuds (Linux PipeWire + Windows winsound).

Matches how the official oraimo sound app (FindActivity) locates SpaceBuds Z:
plays a high-pitched sonar chime directly over the Bluetooth A2DP audio stream
with strict Left, Right, or Both stereo channel isolation, temporarily boosts
earbuds output volume to 100% while ringing, and restores the previous volume
and mute state immediately when stopped.
"""

from __future__ import annotations

import atexit
import io
import math
import os
from pathlib import Path
import platform
import re
import shutil
import struct
import subprocess
import tempfile
import threading
import wave


SAMPLE_RATE = 48000


def generate_chime_wav(side: str = "both") -> bytes:
    """Synthesize a crisp 0.72s dual-tone sonar locating chime as 48kHz 16-bit stereo WAV."""
    if side not in ("left", "right", "both"):
        raise ValueError(f"Invalid ring side: {side!r}")

    left_scale = 0.0 if side == "right" else 1.0
    right_scale = 0.0 if side == "left" else 1.0

    duration = 0.72
    total_samples = int(SAMPLE_RATE * duration)
    pulses = (
        (0.00, 0.14, 2850.0),
        (0.18, 0.36, 3520.0),
    )

    frames = bytearray(total_samples * 4)
    pos = 0
    two_pi = 2.0 * math.pi
    for i in range(total_samples):
        t = i / SAMPLE_RATE
        sample = 0.0
        for start, end, freq in pulses:
            if start <= t <= end:
                local_t = t - start
                span = end - start
                env = 1.0
                if local_t < 0.008:
                    env = local_t / 0.008
                elif (span - local_t) < 0.012:
                    env = max(0.0, (span - local_t) / 0.012)
                wave_val = (
                    0.78 * math.sin(two_pi * freq * t)
                    + 0.22 * math.sin(two_pi * (freq * 1.5) * t)
                )
                sample = env * wave_val * 0.94
                break

        l_val = max(-32767, min(32767, int(sample * left_scale * 32767)))
        r_val = max(-32767, min(32767, int(sample * right_scale * 32767)))
        struct.pack_into("<hh", frames, pos, l_val, r_val)
        pos += 4

    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(bytes(frames))
    return buf.getvalue()


def _parse_wpctl_volume(output: str) -> tuple[float, bool] | None:
    """Parse `wpctl get-volume <id>` output such as 'Volume: 0.24' or 'Volume: 0.24 [MUTED]'."""
    m = re.search(r"Volume:\s*([0-9]+(?:\.[0-9]+)?)", output)
    if not m:
        return None
    vol = float(m.group(1))
    muted = "[MUTED]" in output.upper()
    return vol, muted


def _find_linux_sink_ids(mac: str | None) -> list[str]:
    """Find PipeWire node IDs corresponding to the SpaceBuds Z Bluetooth output sink."""
    wpctl = shutil.which("wpctl")
    if not wpctl:
        return []
    try:
        res = subprocess.run(
            [wpctl, "status", "-n"],
            capture_output=True,
            text=True,
            timeout=3,
            check=False,
        )
    except OSError:
        return []

    mac_colon = mac.upper() if mac else ""
    mac_under = mac_colon.replace(":", "_") if mac_colon else ""
    ids: list[str] = []
    in_audio = False
    for raw_line in res.stdout.splitlines():
        if raw_line.startswith("Audio"):
            in_audio = True
            continue
        if in_audio and raw_line and not raw_line[0].isspace() and not raw_line.startswith(("├", "└", "│")):
            break
        if not in_audio:
            continue
        # Strip box-drawing prefixes and match "<id>. <node_name>"
        cleaned = re.sub(r"^[\s│├└─*]+", "", raw_line)
        m = re.match(r"^(\d+)\.\s+(\S+)", cleaned)
        if not m:
            continue
        node_id, node_name = m.group(1), m.group(2)
        if mac_colon and (f"bluez_output.{mac_colon}" in node_name or f"bluez_output.{mac_under}" in node_name):
            if node_id not in ids:
                ids.append(node_id)

    if not ids:
        # Fallback to default sink if exact MAC node wasn't listed
        ids.append("@DEFAULT_AUDIO_SINK@")
    return ids


class _VolumeBooster:
    """Temporarily sets earbuds output volume to 100% and restores original volume on stop."""

    def __init__(self) -> None:
        self._saved: dict | None = None

    def boost_to_max(self, mac: str | None) -> None:
        # Never overwrite the saved pre-ring volume if already boosted (e.g. switching L -> R)
        if self._saved is not None:
            return
        if platform.system() == "Linux":
            self._boost_linux(mac)
        elif platform.system() == "Windows":
            self._boost_windows()

    def restore(self) -> None:
        saved = self._saved
        self._saved = None
        if not saved:
            return
        if saved.get("os") == "Linux":
            self._restore_linux(saved)
        elif saved.get("os") == "Windows":
            self._restore_windows(saved)

    def _boost_linux(self, mac: str | None) -> None:
        wpctl = shutil.which("wpctl")
        if not wpctl:
            return
        sink_ids = _find_linux_sink_ids(mac)
        if not sink_ids:
            return
        primary = sink_ids[0]
        try:
            res = subprocess.run([wpctl, "get-volume", primary], capture_output=True, text=True, timeout=2, check=False)
            parsed = _parse_wpctl_volume(res.stdout)
            if parsed is None:
                return
            orig_vol, orig_muted = parsed
            self._saved = {"os": "Linux", "ids": sink_ids, "vol": orig_vol, "muted": orig_muted}
            for sid in sink_ids:
                subprocess.run([wpctl, "set-mute", sid, "0"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=2, check=False)
                subprocess.run([wpctl, "set-volume", sid, "1.0"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=2, check=False)
        except OSError:
            pass

    @staticmethod
    def _restore_linux(saved: dict) -> None:
        wpctl = shutil.which("wpctl")
        if not wpctl:
            return
        vol_str = f"{float(saved['vol']):.2f}"
        mute_str = "1" if saved.get("muted") else "0"
        for sid in saved.get("ids", []):
            try:
                subprocess.run([wpctl, "set-volume", sid, vol_str], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=2, check=False)
                subprocess.run([wpctl, "set-mute", sid, mute_str], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=2, check=False)
            except OSError:
                pass

    def _boost_windows(self) -> None:
        """Save & set default render endpoint volume to 100% via Windows Core Audio (ctypes COM)."""
        try:
            orig_vol, orig_muted = self._win_endpoint_get_set(set_vol=1.0, set_mute=False)
            if orig_vol is not None:
                self._saved = {"os": "Windows", "vol": orig_vol, "muted": orig_muted}
        except Exception:
            pass

    def _restore_windows(self, saved: dict) -> None:
        try:
            self._win_endpoint_get_set(set_vol=float(saved["vol"]), set_mute=bool(saved.get("muted", False)))
        except Exception:
            pass

    @staticmethod
    def _win_endpoint_get_set(set_vol: float | None, set_mute: bool | None) -> tuple[float | None, bool]:
        import ctypes
        from ctypes import POINTER, byref, c_float, c_int, c_uint, c_void_p

        class GUID(ctypes.Structure):
            _fields_ = [
                ("Data1", ctypes.c_ulong),
                ("Data2", ctypes.c_ushort),
                ("Data3", ctypes.c_ushort),
                ("Data4", ctypes.c_ubyte * 8),
            ]

            @classmethod
            def from_str(cls, s: str) -> "GUID":
                import uuid
                u = uuid.UUID(s)
                d4 = (ctypes.c_ubyte * 8)(*u.bytes[8:])
                return cls(u.time_low, u.time_mid, u.time_hi_version, d4)

        CLSID_MMDeviceEnumerator = GUID.from_str("{BCDE0395-E52F-467C-8E3D-C4579291692E}")
        IID_IMMDeviceEnumerator = GUID.from_str("{A95664D2-9614-4F35-A746-DE8DB63617E6}")
        IID_IAudioEndpointVolume = GUID.from_str("{5CDF2C82-841E-4546-9722-0CF74078229A}")

        ole32 = ctypes.windll.ole32  # type: ignore[attr-defined]
        ole32.CoInitialize(None)
        enum_ptr = c_void_p()
        dev_ptr = c_void_p()
        vol_ptr = c_void_p()
        try:
            hr = ole32.CoCreateInstance(byref(CLSID_MMDeviceEnumerator), None, 23, byref(IID_IMMDeviceEnumerator), byref(enum_ptr))
            if hr != 0 or not enum_ptr.value:
                return None, False

            def vtbl_fn(obj_ptr, idx, restype, *argtypes):
                vtbl = ctypes.cast(obj_ptr, POINTER(POINTER(c_void_p))).contents
                return ctypes.WINFUNCTYPE(restype, c_void_p, *argtypes)(vtbl[idx])  # type: ignore[attr-defined]

            # IMMDeviceEnumerator::GetDefaultAudioEndpoint (vtable index 4): eRender=0, eConsole=0
            get_default = vtbl_fn(enum_ptr, 4, ctypes.c_long, c_uint, c_uint, POINTER(c_void_p))
            if get_default(enum_ptr, 0, 0, byref(dev_ptr)) != 0 or not dev_ptr.value:
                return None, False

            # IMMDevice::Activate (vtable index 3)
            activate = vtbl_fn(dev_ptr, 3, ctypes.c_long, POINTER(GUID), c_uint, c_void_p, POINTER(c_void_p))
            if activate(dev_ptr, byref(IID_IAudioEndpointVolume), 23, None, byref(vol_ptr)) != 0 or not vol_ptr.value:
                return None, False

            # IAudioEndpointVolume: SetMasterVolumeLevelScalar=7, GetMasterVolumeLevelScalar=9, SetMute=14, GetMute=15
            get_scalar = vtbl_fn(vol_ptr, 9, ctypes.c_long, POINTER(c_float))
            get_mute = vtbl_fn(vol_ptr, 15, ctypes.c_long, POINTER(c_int))
            cur_vol = c_float(0.0)
            cur_mute = c_int(0)
            get_scalar(vol_ptr, byref(cur_vol))
            get_mute(vol_ptr, byref(cur_mute))

            if set_mute is not None:
                fn_mute = vtbl_fn(vol_ptr, 14, ctypes.c_long, c_int, c_void_p)
                fn_mute(vol_ptr, 1 if set_mute else 0, None)
            if set_vol is not None:
                fn_vol = vtbl_fn(vol_ptr, 7, ctypes.c_long, c_float, c_void_p)
                fn_vol(vol_ptr, max(0.0, min(1.0, float(set_vol))), None)

            return float(cur_vol.value), bool(cur_mute.value)
        finally:
            for ptr in (vol_ptr, dev_ptr, enum_ptr):
                if ptr.value:
                    vtbl = ctypes.cast(ptr, POINTER(POINTER(c_void_p))).contents
                    ctypes.WINFUNCTYPE(c_uint, c_void_p)(vtbl[2])(ptr)  # type: ignore[attr-defined]


class StereoChimePlayer:
    """Looping background stereo chime player targeting SpaceBuds Z on Linux & Windows."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._proc: subprocess.Popen | None = None
        self._active_side: str | None = None
        self._tmp_files: list[Path] = []
        self._booster = _VolumeBooster()
        atexit.register(self._booster.restore)

    @property
    def active_side(self) -> str | None:
        with self._lock:
            return self._active_side

    def start(self, side: str, mac: str | None = None) -> str:
        if side not in ("left", "right", "both"):
            raise ValueError(f"Invalid side: {side}")
        # Stop playback cleanly without restoring volume if switching directly between L/Both/R
        self._stop_playback_only()

        wav_bytes = generate_chime_wav(side)
        self._booster.boost_to_max(mac)
        with self._lock:
            self._stop_event.clear()
            self._active_side = side

        try:
            if platform.system() == "Windows":
                self._start_windows(wav_bytes)
            else:
                self._start_posix(wav_bytes, mac)
        except Exception:
            self._booster.restore()
            raise
        return side

    def stop(self) -> None:
        self._stop_playback_only()
        self._booster.restore()

    def _stop_playback_only(self) -> None:
        with self._lock:
            self._stop_event.set()
            self._active_side = None
            proc = self._proc
            self._proc = None

        if platform.system() == "Windows":
            try:
                import winsound  # type: ignore[import-not-found]

                winsound.PlaySound(None, 0)
            except Exception:
                pass

        if proc is not None:
            try:
                proc.terminate()
                proc.wait(timeout=1.0)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass

        t = self._thread
        if t is not None and t.is_alive() and t is not threading.current_thread():
            t.join(timeout=1.2)
        self._cleanup_temp_files()

    def _start_windows(self, wav_bytes: bytes) -> None:
        try:
            import winsound  # type: ignore[import-not-found]

            winsound.PlaySound(
                wav_bytes,
                winsound.SND_MEMORY | winsound.SND_ASYNC | winsound.SND_LOOP,
            )
        except Exception as exc:
            with self._lock:
                self._active_side = None
            raise RuntimeError(f"Windows audio playback failed: {exc}") from exc

    def _start_posix(self, wav_bytes: bytes, mac: str | None) -> None:
        fd, path_str = tempfile.mkstemp(prefix="spacebuds_chime_", suffix=".wav")
        os.close(fd)
        wav_path = Path(path_str)
        wav_path.write_bytes(wav_bytes)
        with self._lock:
            self._tmp_files.append(wav_path)

        cmd = self._build_linux_play_cmd(str(wav_path), mac)
        if cmd is None:
            self._cleanup_temp_files()
            with self._lock:
                self._active_side = None
            raise RuntimeError("No audio player found (install pipewire pw-play, paplay, or aplay).")

        def _loop() -> None:
            while not self._stop_event.is_set():
                try:
                    proc = subprocess.Popen(
                        cmd,
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                    )
                    with self._lock:
                        self._proc = proc
                    rc = proc.wait()
                    with self._lock:
                        if self._proc is proc:
                            self._proc = None
                    if rc != 0 and "--target" in cmd and not self._stop_event.is_set():
                        idx = cmd.index("--target")
                        del cmd[idx : idx + 2]
                        continue
                    if rc != 0:
                        break
                except OSError:
                    break
            with self._lock:
                if self._stop_event.is_set():
                    self._active_side = None

        self._thread = threading.Thread(target=_loop, name="spacebuds-chime", daemon=True)
        self._thread.start()

    @staticmethod
    def _build_linux_play_cmd(wav_path: str, mac: str | None) -> list[str] | None:
        pw_play = shutil.which("pw-play")
        if pw_play:
            cmd = [pw_play, "--volume", "1.0"]
            if mac:
                cmd.extend(["--target", f"bluez_output.{mac.upper()}"])
            cmd.append(wav_path)
            return cmd

        paplay = shutil.which("paplay")
        if paplay:
            return [paplay, wav_path]

        aplay = shutil.which("aplay")
        if aplay:
            return [aplay, "-q", wav_path]

        return None

    def _cleanup_temp_files(self) -> None:
        with self._lock:
            files = list(self._tmp_files)
            self._tmp_files.clear()
        for f in files:
            try:
                f.unlink(missing_ok=True)
            except OSError:
                pass
