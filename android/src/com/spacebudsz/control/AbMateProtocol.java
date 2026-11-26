package com.spacebudsz.control;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;

/**
 * Bluetrum AB Mate binary protocol codec for oraimo SpaceBuds Z (OTW-625).
 * Wire format: [seq & 0x0F][cmd][type][frag][len][payload...]
 * type: 1=REQUEST, 2=RESPONSE, 3=NOTIFY.
 */
public final class AbMateProtocol {
    public static final int XOR_KEY = 0xAD;
    public static final String DEFAULT_MAC = "78:15:2D:61:55:B0";

    public static final int TYPE_REQUEST = 1;
    public static final int TYPE_RESPONSE = 2;
    public static final int TYPE_NOTIFY = 3;

    public static final int CMD_EQ = 0x20;
    public static final int CMD_MUSIC_CONTROL = 0x21;
    public static final int CMD_KEY = 0x22;
    public static final int CMD_WORK_MODE = 0x25;
    public static final int CMD_DEVICE_INFO = 0x27;
    public static final int CMD_NOTIFY = 0x28;
    public static final int CMD_ANC_MODE = 0x2C;
    public static final int CMD_BT_NAME = 0x2D;
    public static final int CMD_MULTIPOINT = 0x33;

    public static final int INFO_POWER = 0x01;
    public static final int INFO_FIRMWARE = 0x02;
    public static final int INFO_BT_NAME = 0x03;
    public static final int INFO_EQ = 0x04;
    public static final int INFO_KEY = 0x05;
    public static final int INFO_VOLUME = 0x06;
    public static final int INFO_WORK_MODE = 0x08;
    public static final int INFO_ANC_MODE = 0x0C;
    public static final int INFO_TWS_CONNECTED = 0x0E;
    public static final int INFO_MAIN_SIDE = 0x16;
    public static final int INFO_MULTIPOINT_STATUS = 0x19;
    public static final int INFO_MULTIPOINT_INFO = 0x1A;
    public static final int INFO_CAPABILITIES = 0xFE;
    public static final int INFO_MAX_PACKET_SIZE = 0xFF;

    public static final int MP_STATUS = 0x01;
    public static final int MP_CONNECT = 0x02;
    public static final int MP_DISCONNECT = 0x03;
    public static final int MP_UNPAIR = 0x04;

    public static final String[] EQ_BAND_LABELS = {
            "31Hz", "62Hz", "125Hz", "250Hz", "500Hz", "1kHz", "2kHz", "4kHz", "8kHz", "16kHz"
    };

    public static final Map<String, EqPreset> EQ_PRESETS;
    public static final Map<Integer, String> EQ_MODE_NAMES;
    public static final Map<String, Integer> KEY_TYPE_BY_NAME;
    public static final Map<Integer, String> KEY_NAME_BY_TYPE;

    static {
        Map<String, EqPreset> presets = new LinkedHashMap<>();
        presets.put("flat", new EqPreset(0, new int[]{0, 0, 0, 0, 0, 0, 0, 0, 0, 0}));
        presets.put("standard", new EqPreset(1, new int[]{-2, 0, 5, 4, -2, -2, 0, 0, 4, 4}));
        presets.put("havybass", new EqPreset(2, new int[]{3, 1, 0, -2, -4, -4, -2, 0, 1, 2}));
        presets.put("rock", new EqPreset(3, new int[]{0, 8, 8, 4, 0, 0, 0, 0, 5, 5}));
        presets.put("jazz", new EqPreset(4, new int[]{0, 0, 0, 4, 4, 4, 0, 5, 3, 4}));
        presets.put("vocal", new EqPreset(5, new int[]{-2, 0, 0, 2, 2, 0, 0, 0, 4, 4}));
        presets.put("custom", new EqPreset(6, new int[]{0, 0, 0, 0, 0, 0, 0, 0, 0, 0}));
        EQ_PRESETS = Collections.unmodifiableMap(presets);

        Map<Integer, String> modeNames = new HashMap<>();
        for (Map.Entry<String, EqPreset> entry : presets.entrySet()) {
            modeNames.put(entry.getValue().mode, entry.getKey());
        }
        EQ_MODE_NAMES = Collections.unmodifiableMap(modeNames);

        Map<String, Integer> keyByName = new LinkedHashMap<>();
        keyByName.put("left_single", 0x01);
        keyByName.put("right_single", 0x02);
        keyByName.put("left_double", 0x03);
        keyByName.put("right_double", 0x04);
        keyByName.put("left_triple", 0x05);
        keyByName.put("right_triple", 0x06);
        keyByName.put("left_long", 0x07);
        keyByName.put("right_long", 0x08);
        KEY_TYPE_BY_NAME = Collections.unmodifiableMap(keyByName);

        Map<Integer, String> keyById = new HashMap<>();
        for (Map.Entry<String, Integer> entry : keyByName.entrySet()) {
            keyById.put(entry.getValue(), entry.getKey());
        }
        KEY_NAME_BY_TYPE = Collections.unmodifiableMap(keyById);
    }

    private AbMateProtocol() {}

    public static final class EqPreset {
        public final int mode;
        public final int[] gains;

        public EqPreset(int mode, int[] gains) {
            this.mode = mode;
            this.gains = gains;
        }
    }

    public static final class Tlv {
        public final int id;
        public final byte[] value;

        public Tlv(int id, byte[] value) {
            this.id = id;
            this.value = value;
        }
    }

    public static final class Frame {
        public final int seq;
        public final int cmd;
        public final int frameType;
        public final int frag;
        public final byte[] payload;

        public Frame(int seq, int cmd, int frameType, int frag, byte[] payload) {
            this.seq = seq;
            this.cmd = cmd;
            this.frameType = frameType;
            this.frag = frag;
            this.payload = payload;
        }

        public int totalFragments() {
            return ((frag >> 4) & 0x0F) + 1;
        }

        public int fragmentIndex() {
            return frag & 0x0F;
        }
    }

    public static final class BatteryInfo {
        public Integer percent;
        public boolean charging;

        public JSONObject toJson() throws JSONException {
            JSONObject obj = new JSONObject();
            obj.put("percent", percent == null ? JSONObject.NULL : percent);
            obj.put("charging", charging);
            return obj;
        }
    }

    public static final class MultipointEndpoint {
        public final String mac;
        public final String name;
        public final boolean connected;

        public MultipointEndpoint(String mac, String name, boolean connected) {
            this.mac = mac;
            this.name = name;
            this.connected = connected;
        }

        public JSONObject toJson() throws JSONException {
            JSONObject obj = new JSONObject();
            obj.put("mac", mac);
            obj.put("name", name);
            obj.put("connected", connected);
            return obj;
        }
    }

    public static final class DeviceState {
        public String mac = DEFAULT_MAC;
        public boolean connected = false;
        public String name = "oraimo SpaceBuds Z";
        public String firmware = "";
        public int maxPacketSize = 255;
        public BatteryInfo left = new BatteryInfo();
        public BatteryInfo right = new BatteryInfo();
        public BatteryInfo caseBat = new BatteryInfo();
        public int ancMode = 0;
        public boolean gameMode = false;
        public boolean multipointEnabled = false;
        public List<MultipointEndpoint> multipointDevices = new ArrayList<>();
        public int eqMode = 2;
        public int[] eqGains = new int[]{3, 1, 0, -2, -4, -4, -2, 0, 1, 2};
        public Map<String, Integer> keys = new LinkedHashMap<>();
        public boolean twsConnected = true;
        public String mainSide = "right";
        public boolean findActive = false;
        public String findSide = null;
        public Integer earbudVolume = null;
        public boolean volumeSyncEnabled = false;

        public JSONObject toJson() {
            JSONObject root = new JSONObject();
            try {
                root.put("mac", mac);
                root.put("connected", connected);
                root.put("name", name);
                root.put("firmware", firmware);
                root.put("max_packet_size", maxPacketSize);

                JSONObject bat = new JSONObject();
                bat.put("left", left.toJson());
                bat.put("right", right.toJson());
                bat.put("case", caseBat.toJson());
                root.put("battery", bat);

                String ancStr = ancMode == 1 ? "anc" : (ancMode == 2 ? "transparency" : "off");
                root.put("anc_mode", ancStr);
                root.put("anc_mode_code", ancMode);
                root.put("game_mode", gameMode);
                root.put("multipoint_enabled", multipointEnabled);

                JSONArray mpArr = new JSONArray();
                for (MultipointEndpoint ep : multipointDevices) {
                    mpArr.put(ep.toJson());
                }
                root.put("multipoint_devices", mpArr);

                JSONObject eq = new JSONObject();
                eq.put("mode", eqMode);
                String presetName = EQ_MODE_NAMES.get(eqMode);
                eq.put("preset", presetName != null ? presetName : "custom");
                JSONArray gainsArr = new JSONArray();
                for (int g : eqGains) gainsArr.put(g);
                eq.put("gains", gainsArr);
                JSONArray bandsArr = new JSONArray();
                for (String b : EQ_BAND_LABELS) bandsArr.put(b);
                eq.put("bands", bandsArr);
                root.put("eq", eq);

                JSONObject keysObj = new JSONObject();
                for (Map.Entry<String, Integer> entry : keys.entrySet()) {
                    keysObj.put(entry.getKey(), entry.getValue());
                }
                root.put("keys", keysObj);

                root.put("tws_connected", twsConnected);
                root.put("main_side", mainSide);
                root.put("find_active", findActive);
                root.put("find_side", findSide == null ? JSONObject.NULL : findSide);
                root.put("earbud_volume", earbudVolume == null ? JSONObject.NULL : earbudVolume);
                root.put("volume_sync_enabled", volumeSyncEnabled);
            } catch (JSONException ignored) {
            }
            return root;
        }
    }

    public static byte[] encodeFrame(int seq, int cmd, byte[] payload, int frameType) {
        if (payload == null) payload = new byte[0];
        if (payload.length > 255) {
            throw new IllegalArgumentException("Payload exceeds 255 bytes");
        }
        byte[] out = new byte[5 + payload.length];
        out[0] = (byte) (seq & 0x0F);
        out[1] = (byte) (cmd & 0xFF);
        out[2] = (byte) (frameType & 0xFF);
        out[3] = 0;
        out[4] = (byte) (payload.length & 0xFF);
        System.arraycopy(payload, 0, out, 5, payload.length);
        return out;
    }

    public static byte[] encodeTlv(int id, byte[] value) {
        byte[] out = new byte[2 + value.length];
        out[0] = (byte) (id & 0xFF);
        out[1] = (byte) (value.length & 0xFF);
        System.arraycopy(value, 0, out, 2, value.length);
        return out;
    }

    public static List<Tlv> parseTlvs(byte[] payload) {
        List<Tlv> list = new ArrayList<>();
        if (payload == null) return list;
        int i = 0;
        int n = payload.length;
        while (i + 2 <= n) {
            int tid = payload[i] & 0xFF;
            int tlen = payload[i + 1] & 0xFF;
            if (i + 2 + tlen > n) break;
            byte[] val = Arrays.copyOfRange(payload, i + 2, i + 2 + tlen);
            list.add(new Tlv(tid, val));
            i += 2 + tlen;
        }
        return list;
    }

    public static byte[] buildDeviceInfoQuery(int... infoIds) {
        byte[] out = new byte[infoIds.length * 2];
        for (int i = 0; i < infoIds.length; i++) {
            out[i * 2] = (byte) (infoIds[i] & 0xFF);
            out[i * 2 + 1] = 0x00;
        }
        return out;
    }

    /** Verified 3-byte TLV for SpaceBuds Z v0.2.5 internal amplifier volume (0..100%). */
    public static byte[] buildVolumePayload(int percent) {
        int clamped = Math.max(0, Math.min(100, percent));
        return encodeTlv(0x01, new byte[]{(byte) clamped});
    }

    public static byte[] buildAncPayload(int mode) {
        return new byte[]{(byte) (mode & 0xFF)};
    }

    public static byte[] buildGameModePayload(boolean enabled) {
        return new byte[]{(byte) (enabled ? 1 : 0)};
    }

    public static byte[] buildEqPayload(int mode, int[] gains) {
        if (gains == null || gains.length != 10) {
            throw new IllegalArgumentException("EQ requires 10 band values");
        }
        byte[] out = new byte[12];
        out[0] = 10;
        out[1] = (byte) (mode & 0xFF);
        for (int i = 0; i < 10; i++) {
            int g = Math.max(-12, Math.min(12, gains[i]));
            out[2 + i] = (byte) g;
        }
        return out;
    }

    public static byte[] buildKeyPayload(int keyType, int keyFunc) {
        return encodeTlv(keyType, new byte[]{(byte) (keyFunc & 0xFF)});
    }

    public static byte[] buildMultipointEnablePayload(boolean enabled) {
        return encodeTlv(MP_STATUS, new byte[]{(byte) (enabled ? 1 : 0)});
    }

    public static byte[] buildMultipointActionPayload(int actionTlv, String mac) {
        return encodeTlv(actionTlv, xorMacBytes(macStrToBytes(mac)));
    }

    public static byte[] buildRenamePayload(String name) {
        byte[] raw = name.trim().getBytes(StandardCharsets.UTF_8);
        if (raw.length == 0 || raw.length > 31) {
            throw new IllegalArgumentException("Bluetooth name must be 1..31 UTF-8 bytes");
        }
        return raw;
    }

    public static byte[] xorMacBytes(byte[] raw) {
        if (raw == null || raw.length != 6) {
            throw new IllegalArgumentException("Expected 6 MAC bytes");
        }
        byte[] out = new byte[6];
        for (int i = 0; i < 6; i++) {
            out[i] = (byte) ((raw[i] & 0xFF) ^ XOR_KEY);
        }
        return out;
    }

    public static byte[] macStrToBytes(String mac) {
        String clean = mac.replace(":", "").replace("-", "").trim();
        if (clean.length() != 12) {
            throw new IllegalArgumentException("Invalid MAC: " + mac);
        }
        byte[] out = new byte[6];
        for (int i = 0; i < 6; i++) {
            out[i] = (byte) Integer.parseInt(clean.substring(i * 2, i * 2 + 2), 16);
        }
        return out;
    }

    public static String macBytesToStr(byte[] raw) {
        return String.format(
                Locale.US,
                "%02X:%02X:%02X:%02X:%02X:%02X",
                raw[0] & 0xFF, raw[1] & 0xFF, raw[2] & 0xFF,
                raw[3] & 0xFF, raw[4] & 0xFF, raw[5] & 0xFF
        );
    }

    public static BatteryInfo decodeBatteryByte(int b) {
        int u = b & 0xFF;
        int pct = u & 0x7F;
        boolean charging = (u & 0x80) != 0;
        BatteryInfo info = new BatteryInfo();
        info.charging = charging;
        if (pct == 0 || pct > 100) {
            info.percent = (pct == 0 && charging) ? 0 : null;
        } else {
            info.percent = pct;
        }
        return info;
    }

    public static List<MultipointEndpoint> parseMultipointEndpoints(byte[] val) {
        List<MultipointEndpoint> list = new ArrayList<>();
        if (val == null || val.length < 2) return list;
        int i = 1;
        int n = val.length;
        while (i < n) {
            int entryLen = val[i] & 0xFF;
            i++;
            if (entryLen < 7 || i + entryLen > n) break;
            byte[] obfMac = Arrays.copyOfRange(val, i, i + 6);
            boolean connected = val[i + 6] != 0;
            byte[] nameBytes = Arrays.copyOfRange(val, i + 7, i + entryLen);
            i += entryLen;
            String mac = macBytesToStr(xorMacBytes(obfMac));
            String name = new String(nameBytes, StandardCharsets.UTF_8).trim();
            if (name.isEmpty()) name = mac;
            list.add(new MultipointEndpoint(mac, name, connected));
        }
        return list;
    }

    public static void applyTlvsToState(DeviceState state, List<Tlv> tlvs) {
        for (Tlv tlv : tlvs) {
            int tid = tlv.id;
            byte[] val = tlv.value;
            if (tid == INFO_POWER && val.length >= 3) {
                state.left = decodeBatteryByte(val[0]);
                state.right = decodeBatteryByte(val[1]);
                state.caseBat = decodeBatteryByte(val[2]);
            } else if (tid == INFO_FIRMWARE && val.length == 4) {
                int v = (val[0] & 0xFF)
                        | ((val[1] & 0xFF) << 8)
                        | ((val[2] & 0xFF) << 16)
                        | ((val[3] & 0xFF) << 24);
                state.firmware = String.format(Locale.US, "v%d.%d.%d", (v >> 16) & 0xFF, (v >> 8) & 0xFF, v & 0xFF);
            } else if (tid == INFO_BT_NAME && val.length > 0) {
                state.name = new String(val, StandardCharsets.UTF_8).trim();
            } else if (tid == INFO_EQ && val.length >= 2) {
                int count = val[0] & 0xFF;
                state.eqMode = val[1] & 0xFF;
                int[] gains = new int[10];
                int lim = Math.min(10, Math.min(count, val.length - 2));
                for (int i = 0; i < lim; i++) {
                    gains[i] = val[2 + i];
                }
                state.eqGains = gains;
            } else if (tid == INFO_KEY && val.length > 0) {
                Map<String, Integer> map = new LinkedHashMap<>();
                for (Tlv k : parseTlvs(val)) {
                    if (k.value.length > 0) {
                        String kname = KEY_NAME_BY_TYPE.get(k.id);
                        if (kname == null) kname = "key_" + k.id;
                        map.put(kname, k.value[0] & 0xFF);
                    }
                }
                if (!map.isEmpty()) {
                    state.keys = map;
                }
            } else if (tid == INFO_VOLUME && val.length >= 1) {
                state.earbudVolume = Math.max(0, Math.min(100, val[0] & 0xFF));
            } else if (tid == INFO_WORK_MODE && val.length >= 1) {
                state.gameMode = val[0] != 0;
            } else if (tid == INFO_ANC_MODE && val.length >= 1) {
                state.ancMode = val[0] & 0xFF;
            } else if (tid == INFO_TWS_CONNECTED && val.length >= 1) {
                state.twsConnected = val[0] != 0;
            } else if (tid == INFO_MAIN_SIDE && val.length >= 1) {
                state.mainSide = (val[0] & 0xFF) == 1 ? "right" : "left";
            } else if (tid == INFO_MULTIPOINT_STATUS && val.length >= 1) {
                state.multipointEnabled = val[0] != 0;
            } else if (tid == INFO_MULTIPOINT_INFO) {
                state.multipointDevices = parseMultipointEndpoints(val);
            } else if (tid == INFO_MAX_PACKET_SIZE && val.length >= 1) {
                state.maxPacketSize = val[0] & 0xFF;
            }
        }
    }

    public static final class FrameStreamParser {
        private final ByteArrayOutputStream buf = new ByteArrayOutputStream();
        private final Map<Integer, Map<Integer, byte[]>> fragBuf = new HashMap<>();

        public List<Frame> feed(byte[] chunk, int offset, int length) {
            buf.write(chunk, offset, length);
            byte[] data = buf.toByteArray();
            int pos = 0;
            List<Frame> out = new ArrayList<>();

            while (data.length - pos >= 5) {
                int seq = data[pos] & 0x0F;
                int cmd = data[pos + 1] & 0xFF;
                int ftype = data[pos + 2] & 0xFF;
                int frag = data[pos + 3] & 0xFF;
                int plen = data[pos + 4] & 0xFF;
                if (ftype != 1 && ftype != 2 && ftype != 3) {
                    pos++;
                    continue;
                }
                if (data.length - pos < 5 + plen) {
                    break;
                }
                byte[] payload = Arrays.copyOfRange(data, pos + 5, pos + 5 + plen);
                pos += 5 + plen;
                Frame f = new Frame(seq, cmd, ftype, frag, payload);
                if (f.totalFragments() == 1) {
                    out.add(f);
                } else {
                    int key = (cmd << 8) | ftype;
                    Map<Integer, byte[]> parts = fragBuf.get(key);
                    if (parts == null) {
                        parts = new HashMap<>();
                        fragBuf.put(key, parts);
                    }
                    parts.put(f.fragmentIndex(), payload);
                    if (parts.size() == f.totalFragments()) {
                        ByteArrayOutputStream merged = new ByteArrayOutputStream();
                        for (int idx = 0; idx < f.totalFragments(); idx++) {
                            byte[] part = parts.get(idx);
                            if (part != null) merged.write(part, 0, part.length);
                        }
                        fragBuf.remove(key);
                        out.add(new Frame(seq, cmd, ftype, 0, merged.toByteArray()));
                    }
                }
            }

            buf.reset();
            if (pos < data.length) {
                buf.write(data, pos, data.length - pos);
            }
            return out;
        }
    }
}
