"""Unit tests for Bluetrum AB Mate protocol codec against real SpaceBuds Z captures."""

from __future__ import annotations

import io
import struct
import unittest
import wave

from spacebuds_z.audio_chime import _parse_wpctl_volume, generate_chime_wav

from spacebuds_z.protocol import (
    AncMode,
    Cmd,
    DeviceState,
    FrameStreamParser,
    FrameType,
    KeyFunction,
    KeyType,
    MultipointTlv,
    apply_tlvs_to_state,
    build_anc_payload,
    build_eq_payload,
    build_key_payload,
    build_multipoint_action_payload,
    build_multipoint_enable_payload,
    build_volume_payload,
    encode_frame,
    parse_tlvs,
    xor_mac_bytes,
)


class ProtocolCodecTests(unittest.TestCase):
    def test_real_device_info_capture_parse(self) -> None:
        # Real frame captured from Faris's oraimo SpaceBuds Z (v0.2.5)
        raw = bytes.fromhex(
            "01 27 02 00 29 "
            "01 03 28 5a 00 "
            "02 04 05 02 00 00 "
            "03 12 6f 72 61 69 6d 6f 20 53 70 61 63 65 42 75 64 73 20 5a "
            "08 01 00 "
            "0c 01 00 "
            "fe 02 0d 00"
        )
        parser = FrameStreamParser()
        frames = parser.feed(raw)
        self.assertEqual(len(frames), 1)
        self.assertEqual(frames[0].cmd, Cmd.DEVICE_INFO)
        self.assertEqual(frames[0].frame_type, FrameType.RESPONSE)

        state = DeviceState()
        apply_tlvs_to_state(state, parse_tlvs(frames[0].payload))
        self.assertEqual(state.left.percent, 40)
        self.assertEqual(state.right.percent, 90)
        self.assertIsNone(state.case.percent)
        self.assertEqual(state.firmware, "v0.2.5")
        self.assertEqual(state.name, "oraimo SpaceBuds Z")
        self.assertFalse(state.game_mode)
        self.assertEqual(state.anc_mode, AncMode.OFF)
        self.assertTrue(state.capabilities["multipoint"])
        self.assertTrue(state.capabilities["anc"])

    def test_real_multipoint_two_devices_capture(self) -> None:
        # Real capture with both Faris (Linux laptop) & Redmi Note 10S connected
        raw = bytes.fromhex(
            "01 27 02 00 29 "
            "19 01 01 "
            "1a 24 02 "
            "0c b1 63 fc eb 2b ec 01 46 61 72 69 73 "
            "15 ad ad eb ad ad ac 01 52 65 64 6d 69 20 4e 6f 74 65 20 31 30 53"
        )
        parser = FrameStreamParser()
        # Feed in tiny 3-byte chunks to verify streaming reassembly
        frames = []
        for i in range(0, len(raw), 3):
            frames.extend(parser.feed(raw[i : i + 3]))
        self.assertEqual(len(frames), 1)

        state = DeviceState()
        apply_tlvs_to_state(state, parse_tlvs(frames[0].payload))
        self.assertTrue(state.multipoint_enabled)
        self.assertEqual(len(state.multipoint_devices), 2)
        self.assertEqual(state.multipoint_devices[0].name, "Faris")
        self.assertTrue(state.multipoint_devices[0].connected)
        self.assertEqual(state.multipoint_devices[1].name, "Redmi Note 10S")
        self.assertTrue(state.multipoint_devices[1].connected)

    def test_real_eq_and_keys_capture(self) -> None:
        eq_raw = bytes.fromhex("04 27 02 00 0e 04 0c 0a 02 03 01 00 fe fc fc fe 00 01 02")
        key_raw = bytes.fromhex(
            "05 27 02 00 1a 05 18 "
            "01 01 07 02 01 07 03 01 04 04 01 04 05 01 03 06 01 03 07 01 09 08 01 09"
        )
        parser = FrameStreamParser()
        frames = parser.feed(eq_raw + key_raw)
        self.assertEqual(len(frames), 2)

        state = DeviceState()
        for f in frames:
            apply_tlvs_to_state(state, parse_tlvs(f.payload))

        self.assertEqual(state.eq_mode, 2)
        self.assertEqual(state.eq_gains, [3, 1, 0, -2, -4, -4, -2, 0, 1, 2])
        self.assertEqual(state.keys["left_single"], KeyFunction.PLAY_PAUSE)
        self.assertEqual(state.keys["left_double"], KeyFunction.NEXT)
        self.assertEqual(state.keys["right_long"], KeyFunction.ANC_MODE)

    def test_command_frame_encoding(self) -> None:
        self.assertEqual(
            encode_frame(2, Cmd.MULTIPOINT, build_multipoint_enable_payload(True)),
            bytes.fromhex("02 33 01 00 03 01 01 01"),
        )
        self.assertEqual(
            encode_frame(1, Cmd.ANC_MODE, build_anc_payload(AncMode.ANC)),
            bytes.fromhex("01 2c 01 00 01 01"),
        )
        self.assertEqual(
            encode_frame(0, Cmd.EQ, build_eq_payload(2, [3, 1, 0, -2, -4, -4, -2, 0, 1, 2])),
            bytes.fromhex("00 20 01 00 0c 0a 02 03 01 00 fe fc fc fe 00 01 02"),
        )
        self.assertEqual(
            encode_frame(3, Cmd.KEY, build_key_payload(KeyType.LEFT_LONG, KeyFunction.ANC_MODE)),
            bytes.fromhex("03 22 01 00 03 07 01 09"),
        )
        # XOR 0xAD roundtrip for BLE/Multipoint MAC obfuscation
        raw_mac = bytes.fromhex("78 15 2d 61 55 b0")
        self.assertEqual(xor_mac_bytes(raw_mac), bytes.fromhex("d5 b8 80 cc f8 1d"))
        mp_disc = build_multipoint_action_payload(MultipointTlv.DISCONNECT, "78:15:2D:61:55:B0")
        self.assertEqual(mp_disc, bytes.fromhex("03 06 d5 b8 80 cc f8 1d"))

    def test_stereo_chime_channel_isolation(self) -> None:
        for side, expect_l, expect_r in (("left", True, False), ("right", False, True), ("both", True, True)):
            wav_bytes = generate_chime_wav(side)
            with wave.open(io.BytesIO(wav_bytes), "rb") as wf:
                self.assertEqual(wf.getnchannels(), 2)
                raw = wf.readframes(wf.getnframes())
            samples = struct.unpack(f"<{len(raw) // 2}h", raw)
            max_l = max(abs(x) for x in samples[0::2])
            max_r = max(abs(x) for x in samples[1::2])
            self.assertEqual(max_l > 1000, expect_l, f"Left channel mismatch for {side}")
            self.assertEqual(max_r > 1000, expect_r, f"Right channel mismatch for {side}")

    def test_wpctl_volume_parser(self) -> None:
        self.assertEqual(_parse_wpctl_volume("Volume: 0.24\n"), (0.24, False))
        self.assertEqual(_parse_wpctl_volume("Volume: 0.65 [MUTED]\n"), (0.65, True))
        self.assertIsNone(_parse_wpctl_volume("Error: invalid"))

    def test_earbud_volume_payload(self) -> None:
        self.assertEqual(
            encode_frame(0, Cmd.MUSIC_CONTROL, build_volume_payload(100)),
            bytes.fromhex("00 21 01 00 03 01 01 64"),
        )
        self.assertEqual(build_volume_payload(-5), bytes([0x01, 0x01, 0x00]))
        self.assertEqual(build_volume_payload(150), bytes([0x01, 0x01, 0x64]))
        state = DeviceState()
        apply_tlvs_to_state(state, [(0x06, bytes([80]))])
        self.assertEqual(state.earbud_volume, 80)


if __name__ == "__main__":
    unittest.main()
