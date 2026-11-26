package com.spacebudsz.control;

import android.annotation.SuppressLint;
import android.bluetooth.BluetoothAdapter;
import android.bluetooth.BluetoothDevice;
import android.bluetooth.BluetoothManager;
import android.bluetooth.BluetoothSocket;
import android.content.Context;
import android.content.SharedPreferences;
import android.os.Build;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.lang.reflect.Method;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.concurrent.TimeUnit;

/**
 * Thread-safe singleton Bluetooth RFCOMM Channel 1 client for SpaceBuds Z.
 * Shared between MainActivity UI and VolumeSyncService.
 */
public final class SpaceBudsManager {
    private static final UUID SPP_UUID = UUID.fromString("00001101-0000-1000-8000-00805F9B34FB");
    private static final String PREFS = "spacebuds_z_prefs";
    private static final String KEY_MAC = "saved_mac";

    public interface StateListener {
        void onStateChanged(JSONObject state);
    }

    private static volatile SpaceBudsManager instance;

    private final Context appContext;
    private final AbMateProtocol.DeviceState state = new AbMateProtocol.DeviceState();
    private final Object stateLock = new Object();
    private final Object cmdLock = new Object();
    private final ConcurrentHashMap<Integer, BlockingQueue<AbMateProtocol.Frame>> pending = new ConcurrentHashMap<>();
    private final CopyOnWriteArrayList<StateListener> listeners = new CopyOnWriteArrayList<>();
    private final AndroidChimePlayer chimePlayer;

    private BluetoothSocket socket;
    private OutputStream outputStream;
    private Thread readerThread;
    private volatile boolean running = false;
    private int seq = 0;
    private Integer savedPreChimeEarbudVol = null;

    private SpaceBudsManager(Context context) {
        this.appContext = context.getApplicationContext();
        this.chimePlayer = new AndroidChimePlayer(this.appContext);
        SharedPreferences prefs = appContext.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
        String saved = prefs.getString(KEY_MAC, "");
        if (saved != null && saved.matches("^([0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}$")) {
            state.mac = saved.toUpperCase(Locale.US);
        } else {
            state.mac = detectDefaultMac();
        }
    }

    public static SpaceBudsManager getInstance(Context context) {
        if (instance == null) {
            synchronized (SpaceBudsManager.class) {
                if (instance == null) {
                    instance = new SpaceBudsManager(context);
                }
            }
        }
        return instance;
    }

    public void addListener(StateListener listener) {
        listeners.addIfAbsent(listener);
    }

    public void removeListener(StateListener listener) {
        listeners.remove(listener);
    }

    public JSONObject getStateJson() {
        synchronized (stateLock) {
            return state.toJson();
        }
    }

    public boolean isConnected() {
        synchronized (stateLock) {
            return socket != null && state.connected;
        }
    }

    public void setVolumeSyncFlag(boolean enabled) {
        synchronized (stateLock) {
            state.volumeSyncEnabled = enabled;
        }
        emitState();
    }

    private void emitState() {
        JSONObject snap = getStateJson();
        for (StateListener l : listeners) {
            try {
                l.onStateChanged(snap);
            } catch (Exception ignored) {
            }
        }
    }

    private BluetoothAdapter getAdapter() {
        BluetoothManager bm = (BluetoothManager) appContext.getSystemService(Context.BLUETOOTH_SERVICE);
        return bm != null ? bm.getAdapter() : BluetoothAdapter.getDefaultAdapter();
    }

    @SuppressLint("MissingPermission")
    public JSONArray getPairedDevicesJson() {
        JSONArray arr = new JSONArray();
        BluetoothAdapter adapter = getAdapter();
        if (adapter == null) return arr;
        List<BluetoothDevice> list = new ArrayList<>();
        try {
            Set<BluetoothDevice> bonded = adapter.getBondedDevices();
            if (bonded != null) {
                for (BluetoothDevice d : bonded) {
                    String n = d.getName();
                    if (n != null && n.endsWith(" BLE")) continue;
                    list.add(d);
                }
            }
        } catch (SecurityException ignored) {
            return arr;
        }
        list.sort(Comparator.comparingInt((BluetoothDevice d) -> {
            String n = d.getName() == null ? "" : d.getName().toLowerCase(Locale.US);
            if (n.contains("spacebuds")) return 0;
            if (n.contains("oraimo")) return 1;
            return 2;
        }).thenComparing(d -> d.getName() == null ? "" : d.getName().toLowerCase(Locale.US)));

        for (BluetoothDevice d : list) {
            try {
                JSONObject o = new JSONObject();
                o.put("mac", d.getAddress().toUpperCase(Locale.US));
                o.put("name", d.getName() != null ? d.getName() : d.getAddress());
                o.put("connected", false);
                arr.put(o);
            } catch (JSONException ignored) {
            }
        }
        return arr;
    }

    @SuppressLint("MissingPermission")
    private String detectDefaultMac() {
        BluetoothAdapter adapter = getAdapter();
        if (adapter == null) return AbMateProtocol.DEFAULT_MAC;
        try {
            Set<BluetoothDevice> bonded = adapter.getBondedDevices();
            if (bonded != null) {
                for (BluetoothDevice d : bonded) {
                    String n = d.getName() == null ? "" : d.getName().toLowerCase(Locale.US);
                    if (n.contains("spacebuds") && !n.endsWith(" ble")) {
                        return d.getAddress().toUpperCase(Locale.US);
                    }
                }
                for (BluetoothDevice d : bonded) {
                    String n = d.getName() == null ? "" : d.getName().toLowerCase(Locale.US);
                    if (n.contains("oraimo") && !n.endsWith(" ble")) {
                        return d.getAddress().toUpperCase(Locale.US);
                    }
                }
            }
        } catch (SecurityException ignored) {
        }
        return AbMateProtocol.DEFAULT_MAC;
    }

    @SuppressLint("MissingPermission")
    public JSONObject connect(String macOverride) throws IOException {
        synchronized (stateLock) {
            if (macOverride != null && !macOverride.trim().isEmpty()) {
                state.mac = macOverride.trim().toUpperCase(Locale.US);
                appContext.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
                        .edit()
                        .putString(KEY_MAC, state.mac)
                        .apply();
            } else if (state.mac == null || state.mac.isEmpty()) {
                state.mac = detectDefaultMac();
            }
        }

        BluetoothAdapter adapter = getAdapter();
        if (adapter == null || !adapter.isEnabled()) {
            throw new IOException("Bluetooth is turned off. Please enable Bluetooth first.");
        }

        disconnect();

        String targetMac;
        synchronized (stateLock) {
            targetMac = state.mac;
        }
        BluetoothDevice device;
        try {
            device = adapter.getRemoteDevice(targetMac);
        } catch (IllegalArgumentException e) {
            throw new IOException("Invalid Bluetooth MAC address: " + targetMac);
        }

        BluetoothSocket sock = null;
        IOException lastErr = null;
        try {
            sock = device.createRfcommSocketToServiceRecord(SPP_UUID);
            sock.connect();
        } catch (IOException | SecurityException e) {
            lastErr = (e instanceof IOException) ? (IOException) e : new IOException("Bluetooth permission denied: " + e.getMessage());
            closeQuietly(sock);
            sock = null;
            // Fallback directly to RFCOMM channel 1
            if (!(e instanceof SecurityException)) {
                try {
                    Method m = device.getClass().getMethod("createRfcommSocket", int.class);
                    sock = (BluetoothSocket) m.invoke(device, 1);
                    if (sock != null) {
                        sock.connect();
                        lastErr = null;
                    }
                } catch (Exception ex) {
                    closeQuietly(sock);
                    sock = null;
                    lastErr = new IOException(
                            "Could not connect to SpaceBuds Z (" + targetMac + "). "
                                    + "Make sure the earbuds are connected to your phone and close 'oraimo sound' (SPP allows 1 app at a time)."
                    );
                }
            }
        }

        if (sock == null) {
            throw lastErr != null ? lastErr : new IOException("Failed to open Bluetooth SPP channel.");
        }

        InputStream in = sock.getInputStream();
        OutputStream out = sock.getOutputStream();

        synchronized (stateLock) {
            this.socket = sock;
            this.outputStream = out;
            this.seq = 0;
            this.running = true;
            this.state.connected = true;
        }

        final BluetoothSocket connectedSock = sock;
        Thread t = new Thread(() -> readerLoop(in, connectedSock), "spacebuds-spp-reader");
        t.setDaemon(true);
        this.readerThread = t;
        t.start();

        sleepQuietly(250);
        try {
            refreshAll();
        } catch (IOException ignored) {
        }
        emitState();
        return getStateJson();
    }

    public JSONObject disconnect() {
        chimePlayer.stop();
        running = false;
        BluetoothSocket oldSock;
        synchronized (stateLock) {
            oldSock = this.socket;
            this.socket = null;
            this.outputStream = null;
            this.state.connected = false;
            this.state.findActive = false;
            this.state.findSide = null;
        }
        closeQuietly(oldSock);
        Thread rt = this.readerThread;
        if (rt != null && rt.isAlive() && rt != Thread.currentThread()) {
            try {
                rt.join(600);
            } catch (InterruptedException ignored) {
            }
        }
        emitState();
        return getStateJson();
    }

    private void readerLoop(InputStream in, BluetoothSocket ownedSock) {
        AbMateProtocol.FrameStreamParser parser = new AbMateProtocol.FrameStreamParser();
        byte[] buf = new byte[1024];
        try {
            while (running) {
                int n = in.read(buf);
                if (n <= 0) break;
                for (AbMateProtocol.Frame frame : parser.feed(buf, 0, n)) {
                    handleFrame(frame);
                }
            }
        } catch (IOException ignored) {
        } finally {
            boolean wasConn;
            synchronized (stateLock) {
                wasConn = (this.socket == ownedSock) && this.state.connected;
                if (this.socket == ownedSock) {
                    this.socket = null;
                    this.outputStream = null;
                    this.state.connected = false;
                }
            }
            closeQuietly(ownedSock);
            if (wasConn) {
                emitState();
            }
        }
    }

    private void handleFrame(AbMateProtocol.Frame frame) {
        if (frame.frameType == AbMateProtocol.TYPE_NOTIFY || frame.cmd == AbMateProtocol.CMD_NOTIFY) {
            List<AbMateProtocol.Tlv> tlvs = AbMateProtocol.parseTlvs(frame.payload);
            if (!tlvs.isEmpty()) {
                synchronized (stateLock) {
                    AbMateProtocol.applyTlvsToState(state, tlvs);
                }
                emitState();
            }
            return;
        }
        if (frame.frameType == AbMateProtocol.TYPE_RESPONSE) {
            if (frame.cmd == AbMateProtocol.CMD_DEVICE_INFO && frame.payload.length > 0) {
                List<AbMateProtocol.Tlv> tlvs = AbMateProtocol.parseTlvs(frame.payload);
                if (!tlvs.isEmpty()) {
                    synchronized (stateLock) {
                        AbMateProtocol.applyTlvsToState(state, tlvs);
                    }
                }
            }
            BlockingQueue<AbMateProtocol.Frame> q = pending.get(frame.cmd);
            if (q != null) {
                q.offer(frame);
            }
        }
    }

    private AbMateProtocol.Frame sendCommand(int cmd, byte[] payload, long timeoutMs) throws IOException {
        synchronized (cmdLock) {
            OutputStream out;
            int mySeq;
            synchronized (stateLock) {
                if (socket == null || outputStream == null || !state.connected) {
                    throw new IOException("Not connected to SpaceBuds Z.");
                }
                out = outputStream;
                mySeq = seq;
                seq = (seq + 1) & 0x0F;
            }
            BlockingQueue<AbMateProtocol.Frame> q = new ArrayBlockingQueue<>(4);
            pending.put(cmd, q);
            try {
                byte[] frame = AbMateProtocol.encodeFrame(mySeq, cmd, payload, AbMateProtocol.TYPE_REQUEST);
                out.write(frame);
                out.flush();
                AbMateProtocol.Frame resp = q.poll(timeoutMs, TimeUnit.MILLISECONDS);
                if (resp == null) {
                    throw new IOException(
                            "Earbuds did not reply to cmd 0x" + Integer.toHexString(cmd).toUpperCase(Locale.US)
                                    + ". Close 'oraimo sound' if it is running."
                    );
                }
                return resp;
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                throw new IOException("Command interrupted");
            } catch (IOException e) {
                if (e.getMessage() != null && e.getMessage().contains("Closed")) {
                    disconnect();
                }
                throw e;
            } finally {
                pending.remove(cmd);
            }
        }
    }

    public JSONObject refreshAll() throws IOException {
        sendCommand(AbMateProtocol.CMD_DEVICE_INFO, AbMateProtocol.buildDeviceInfoQuery(AbMateProtocol.INFO_MAX_PACKET_SIZE), 2000);
        int[][] batches = {
                {AbMateProtocol.INFO_POWER, AbMateProtocol.INFO_FIRMWARE, AbMateProtocol.INFO_BT_NAME,
                        AbMateProtocol.INFO_WORK_MODE, AbMateProtocol.INFO_ANC_MODE, AbMateProtocol.INFO_CAPABILITIES},
                {AbMateProtocol.INFO_EQ},
                {AbMateProtocol.INFO_KEY},
                {AbMateProtocol.INFO_TWS_CONNECTED, AbMateProtocol.INFO_MAIN_SIDE,
                        AbMateProtocol.INFO_MULTIPOINT_STATUS, AbMateProtocol.INFO_MULTIPOINT_INFO}
        };
        for (int[] batch : batches) {
            try {
                sendCommand(AbMateProtocol.CMD_DEVICE_INFO, AbMateProtocol.buildDeviceInfoQuery(batch), 1500);
            } catch (IOException ignored) {
            }
        }
        emitState();
        return getStateJson();
    }

    public JSONObject setEarbudVolume(int percent) throws IOException {
        int clamped = Math.max(0, Math.min(100, percent));
        AbMateProtocol.Frame resp = sendCommand(
                AbMateProtocol.CMD_MUSIC_CONTROL,
                AbMateProtocol.buildVolumePayload(clamped),
                2000
        );
        List<AbMateProtocol.Tlv> tlvs = AbMateProtocol.parseTlvs(resp.payload);
        if (!tlvs.isEmpty() && tlvs.get(0).value.length > 0 && tlvs.get(0).value[0] != 0) {
            throw new IOException("Earbuds rejected volume change");
        }
        synchronized (stateLock) {
            state.earbudVolume = clamped;
        }
        emitState();
        return getStateJson();
    }

    /** Connect if needed, boost internal earbuds volume to 100%, then release SPP for other apps. */
    public JSONObject maxAndRelease() throws IOException {
        if (!isConnected()) {
            connect(null);
        }
        setEarbudVolume(100);
        sleepQuietly(180);
        return disconnect();
    }

    public JSONObject setAnc(String mode) throws IOException {
        String key = mode == null ? "off" : mode.trim().toLowerCase(Locale.US);
        int code;
        if ("anc".equals(key) || "on".equals(key)) code = 1;
        else if ("transparency".equals(key)) code = 2;
        else code = 0;
        AbMateProtocol.Frame resp = sendCommand(AbMateProtocol.CMD_ANC_MODE, AbMateProtocol.buildAncPayload(code), 2000);
        if (resp.payload.length > 0 && resp.payload[0] != 0) {
            throw new IOException("Earbuds rejected ANC mode");
        }
        synchronized (stateLock) {
            state.ancMode = code;
        }
        emitState();
        return getStateJson();
    }

    public JSONObject setGameMode(boolean enabled) throws IOException {
        AbMateProtocol.Frame resp = sendCommand(AbMateProtocol.CMD_WORK_MODE, AbMateProtocol.buildGameModePayload(enabled), 2000);
        if (resp.payload.length > 0 && resp.payload[0] != 0) {
            throw new IOException("Earbuds rejected Game Mode");
        }
        synchronized (stateLock) {
            state.gameMode = enabled;
        }
        emitState();
        return getStateJson();
    }

    public JSONObject setMultipoint(boolean enabled) throws IOException {
        AbMateProtocol.Frame resp = sendCommand(AbMateProtocol.CMD_MULTIPOINT, AbMateProtocol.buildMultipointEnablePayload(enabled), 2000);
        List<AbMateProtocol.Tlv> tlvs = AbMateProtocol.parseTlvs(resp.payload);
        if (!tlvs.isEmpty() && tlvs.get(0).value.length > 0 && tlvs.get(0).value[0] != 0) {
            throw new IOException("Earbuds rejected Multipoint change");
        }
        synchronized (stateLock) {
            state.multipointEnabled = enabled;
        }
        try {
            sendCommand(AbMateProtocol.CMD_DEVICE_INFO,
                    AbMateProtocol.buildDeviceInfoQuery(AbMateProtocol.INFO_MULTIPOINT_STATUS, AbMateProtocol.INFO_MULTIPOINT_INFO),
                    1500);
        } catch (IOException ignored) {
        }
        emitState();
        return getStateJson();
    }

    public JSONObject multipointAction(String action, String mac) throws IOException {
        String key = action == null ? "" : action.trim().toLowerCase(Locale.US);
        int tlv;
        if ("connect".equals(key)) tlv = AbMateProtocol.MP_CONNECT;
        else if ("disconnect".equals(key)) tlv = AbMateProtocol.MP_DISCONNECT;
        else if ("unpair".equals(key)) tlv = AbMateProtocol.MP_UNPAIR;
        else throw new IOException("Unknown multipoint action: " + action);
        sendCommand(AbMateProtocol.CMD_MULTIPOINT, AbMateProtocol.buildMultipointActionPayload(tlv, mac), 2000);
        sleepQuietly(400);
        try {
            sendCommand(AbMateProtocol.CMD_DEVICE_INFO, AbMateProtocol.buildDeviceInfoQuery(AbMateProtocol.INFO_MULTIPOINT_INFO), 1500);
        } catch (IOException ignored) {
        }
        emitState();
        return getStateJson();
    }

    public JSONObject setEq(String preset, int[] customGains) throws IOException {
        int mode;
        int[] gains;
        String key = preset == null ? "custom" : preset.trim().toLowerCase(Locale.US);
        AbMateProtocol.EqPreset p = AbMateProtocol.EQ_PRESETS.get(key);
        if (p != null && !"custom".equals(key)) {
            mode = p.mode;
            gains = p.gains.clone();
        } else {
            mode = 6;
            if (customGains == null || customGains.length != 10) {
                throw new IOException("Custom EQ requires 10 band values");
            }
            gains = new int[10];
            for (int i = 0; i < 10; i++) {
                gains[i] = Math.max(-12, Math.min(12, customGains[i]));
            }
        }
        AbMateProtocol.Frame resp = sendCommand(AbMateProtocol.CMD_EQ, AbMateProtocol.buildEqPayload(mode, gains), 2000);
        if (resp.payload.length > 0 && resp.payload[0] != 0) {
            throw new IOException("Earbuds rejected EQ update");
        }
        synchronized (stateLock) {
            state.eqMode = mode;
            state.eqGains = gains;
        }
        try {
            sendCommand(AbMateProtocol.CMD_DEVICE_INFO, AbMateProtocol.buildDeviceInfoQuery(AbMateProtocol.INFO_EQ), 1200);
        } catch (IOException ignored) {
        }
        emitState();
        return getStateJson();
    }

    public JSONObject setKeyMapping(String gesture, int funcId) throws IOException {
        Integer ktype = AbMateProtocol.KEY_TYPE_BY_NAME.get(gesture == null ? "" : gesture.trim().toLowerCase(Locale.US));
        if (ktype == null) throw new IOException("Unknown gesture: " + gesture);
        sendCommand(AbMateProtocol.CMD_KEY, AbMateProtocol.buildKeyPayload(ktype, funcId), 2000);
        synchronized (stateLock) {
            state.keys.put(gesture.trim().toLowerCase(Locale.US), funcId);
        }
        emitState();
        return getStateJson();
    }

    public JSONObject setFindDevice(String sideArg) {
        String side = sideArg == null ? "off" : sideArg.trim().toLowerCase(Locale.US);
        if (side.isEmpty() || "off".equals(side) || "false".equals(side) || "stop".equals(side)) {
            chimePlayer.stop();
            if (savedPreChimeEarbudVol != null && isConnected()) {
                try {
                    setEarbudVolume(savedPreChimeEarbudVol);
                } catch (IOException ignored) {
                }
                savedPreChimeEarbudVol = null;
            }
            synchronized (stateLock) {
                state.findActive = false;
                state.findSide = null;
            }
        } else {
            if (!"left".equals(side) && !"right".equals(side) && !"both".equals(side)) {
                side = "both";
            }
            // Boost earbuds internal volume too if connected
            if (isConnected()) {
                synchronized (stateLock) {
                    savedPreChimeEarbudVol = state.earbudVolume;
                }
                try {
                    setEarbudVolume(100);
                } catch (IOException ignored) {
                }
            }
            chimePlayer.start(side);
            synchronized (stateLock) {
                state.findActive = true;
                state.findSide = side;
            }
        }
        emitState();
        return getStateJson();
    }

    public JSONObject renameDevice(String newName) throws IOException {
        byte[] payload = AbMateProtocol.buildRenamePayload(newName);
        AbMateProtocol.Frame resp = sendCommand(AbMateProtocol.CMD_BT_NAME, payload, 2000);
        if (resp.payload.length > 0 && resp.payload[0] != 0) {
            throw new IOException("Earbuds rejected rename");
        }
        synchronized (stateLock) {
            state.name = newName.trim();
        }
        emitState();
        return getStateJson();
    }

    private static void closeQuietly(BluetoothSocket s) {
        if (s != null) {
            try {
                s.close();
            } catch (IOException ignored) {
            }
        }
    }

    private static void sleepQuietly(long ms) {
        try {
            Thread.sleep(ms);
        } catch (InterruptedException ignored) {
            Thread.currentThread().interrupt();
        }
    }
}
