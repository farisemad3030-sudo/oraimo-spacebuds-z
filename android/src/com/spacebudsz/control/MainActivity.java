package com.spacebudsz.control;

import android.Manifest;
import android.annotation.SuppressLint;
import android.app.Activity;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.graphics.Color;
import android.os.Build;
import android.os.Bundle;
import android.view.HapticFeedbackConstants;
import android.view.View;
import android.view.Window;
import android.view.WindowInsets;
import android.webkit.JavascriptInterface;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.io.IOException;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/**
 * Main native Android Activity hosting the OLED SpaceBuds Z WebView UI
 * and bridging all controls to SpaceBudsManager + VolumeSyncService.
 */
public final class MainActivity extends Activity implements SpaceBudsManager.StateListener {
    private static final int REQ_BT_PERMS = 6250;

    private WebView webView;
    private SpaceBudsManager manager;
    private final ExecutorService executor = Executors.newCachedThreadPool();
    private volatile boolean pageLoaded = false;

    @SuppressLint("SetJavaScriptEnabled")
    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);

        Window win = getWindow();
        win.setStatusBarColor(Color.parseColor("#0A0C0F"));
        win.setNavigationBarColor(Color.parseColor("#0A0C0F"));

        manager = SpaceBudsManager.getInstance(this);

        webView = new WebView(this);
        webView.setBackgroundColor(Color.parseColor("#0A0C0F"));
        webView.setOverScrollMode(View.OVER_SCROLL_NEVER);

        // Edge-to-edge safe insets for Android 15 (API 35)
        webView.setOnApplyWindowInsetsListener((v, insets) -> {
            if (Build.VERSION.SDK_INT >= 30) {
                android.graphics.Insets sys = insets.getInsets(WindowInsets.Type.systemBars());
                v.setPadding(sys.left, sys.top, sys.right, sys.bottom);
            } else {
                v.setPadding(
                        insets.getSystemWindowInsetLeft(),
                        insets.getSystemWindowInsetTop(),
                        insets.getSystemWindowInsetRight(),
                        insets.getSystemWindowInsetBottom()
                );
            }
            return insets;
        });

        WebSettings ws = webView.getSettings();
        ws.setJavaScriptEnabled(true);
        ws.setDomStorageEnabled(true);
        ws.setAllowFileAccess(true);
        ws.setAllowContentAccess(false);
        ws.setBuiltInZoomControls(false);
        ws.setDisplayZoomControls(false);
        ws.setMediaPlaybackRequiresUserGesture(false);

        webView.addJavascriptInterface(new Bridge(), "AndroidBridge");
        webView.setWebViewClient(new WebViewClient() {
            @Override
            public void onPageFinished(WebView view, String url) {
                pageLoaded = true;
                pushStateToJs(manager.getStateJson());
                if (hasBluetoothPermissions() && !manager.isConnected()) {
                    executor.execute(() -> {
                        try {
                            manager.connect(null);
                        } catch (IOException ignored) {
                        }
                    });
                }
            }
        });

        setContentView(webView);
        manager.addListener(this);
        requestMissingPermissions();
        webView.loadUrl("file:///android_asset/www/index.html");
    }

    private boolean hasBluetoothPermissions() {
        if (Build.VERSION.SDK_INT >= 31) {
            return checkSelfPermission(Manifest.permission.BLUETOOTH_CONNECT) == PackageManager.PERMISSION_GRANTED;
        }
        return true;
    }

    private void requestMissingPermissions() {
        List<String> needed = new ArrayList<>();
        if (Build.VERSION.SDK_INT >= 31) {
            if (checkSelfPermission(Manifest.permission.BLUETOOTH_CONNECT) != PackageManager.PERMISSION_GRANTED) {
                needed.add(Manifest.permission.BLUETOOTH_CONNECT);
            }
            if (checkSelfPermission(Manifest.permission.BLUETOOTH_SCAN) != PackageManager.PERMISSION_GRANTED) {
                needed.add(Manifest.permission.BLUETOOTH_SCAN);
            }
        }
        if (Build.VERSION.SDK_INT >= 33) {
            if (checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) {
                needed.add(Manifest.permission.POST_NOTIFICATIONS);
            }
        }
        if (!needed.isEmpty()) {
            requestPermissions(needed.toArray(new String[0]), REQ_BT_PERMS);
        }
    }

    @Override
    public void onRequestPermissionsResult(int requestCode, String[] permissions, int[] grantResults) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults);
        if (requestCode == REQ_BT_PERMS && hasBluetoothPermissions()) {
            executor.execute(() -> {
                try {
                    manager.connect(null);
                } catch (IOException ignored) {
                }
            });
        }
    }

    @Override
    public void onStateChanged(JSONObject state) {
        pushStateToJs(state);
    }

    private void pushStateToJs(JSONObject state) {
        if (!pageLoaded || webView == null) return;
        final String js = "window.__nativeEvent && window.__nativeEvent(" + state.toString() + ");";
        webView.post(() -> {
            if (webView != null) {
                webView.evaluateJavascript(js, null);
            }
        });
    }

    private void resolveJs(int reqId, JSONObject response) {
        if (webView == null) return;
        final String js = "window.__nativeResolve && window.__nativeResolve(" + reqId + "," + response.toString() + ");";
        webView.post(() -> {
            if (webView != null) {
                webView.evaluateJavascript(js, null);
            }
        });
    }

    @Override
    public void onBackPressed() {
        if (webView != null) {
            webView.evaluateJavascript(
                    "(function(){var a=document.querySelector('.tab.active');if(a&&a.dataset.tab!=='overview'){document.querySelector('.tab[data-tab=\"overview\"]').click();return 'tab';}return 'exit';})()",
                    val -> {
                        if (!"\"tab\"".equals(val)) {
                            super.onBackPressed();
                        }
                    }
            );
        } else {
            super.onBackPressed();
        }
    }

    @Override
    protected void onDestroy() {
        manager.removeListener(this);
        executor.shutdownNow();
        if (webView != null) {
            webView.destroy();
            webView = null;
        }
        super.onDestroy();
    }

    private final class Bridge {
        @JavascriptInterface
        public void haptic() {
            if (webView != null) {
                webView.post(() -> webView.performHapticFeedback(HapticFeedbackConstants.KEYBOARD_TAP));
            }
        }

        @JavascriptInterface
        public void call(final int reqId, final String path, final String bodyJson) {
            executor.execute(() -> {
                JSONObject res = new JSONObject();
                try {
                    JSONObject body = (bodyJson == null || bodyJson.isEmpty()) ? new JSONObject() : new JSONObject(bodyJson);

                    if ("/api/state".equals(path)) {
                        res.put("ok", true);
                        res.put("state", manager.getStateJson());
                        resolveJs(reqId, res);
                        return;
                    }
                    if ("/api/devices".equals(path)) {
                        res.put("ok", true);
                        res.put("devices", manager.getPairedDevicesJson());
                        resolveJs(reqId, res);
                        return;
                    }

                    if (!hasBluetoothPermissions()) {
                        runOnUiThread(MainActivity.this::requestMissingPermissions);
                        throw new IOException("Please grant Bluetooth permission and try again.");
                    }

                    JSONObject state;
                    switch (path) {
                        case "/api/connect":
                            state = manager.connect(body.optString("mac", null));
                            break;
                        case "/api/disconnect":
                            state = manager.disconnect();
                            break;
                        case "/api/refresh":
                            state = manager.refreshAll();
                            break;
                        case "/api/anc":
                            state = manager.setAnc(body.optString("mode", "off"));
                            break;
                        case "/api/volume":
                            state = manager.setEarbudVolume(body.optInt("percent", 100));
                            break;
                        case "/api/volume-max-release":
                            state = manager.maxAndRelease();
                            break;
                        case "/api/volume-sync": {
                            boolean enable = body.optBoolean("enabled", false);
                            Intent svc = new Intent(MainActivity.this, VolumeSyncService.class);
                            svc.setAction(enable ? VolumeSyncService.ACTION_START : VolumeSyncService.ACTION_STOP);
                            if (enable) {
                                startForegroundService(svc);
                            } else {
                                startService(svc);
                            }
                            manager.setVolumeSyncFlag(enable);
                            state = manager.getStateJson();
                            break;
                        }
                        case "/api/game-mode":
                            state = manager.setGameMode(body.optBoolean("enabled", false));
                            break;
                        case "/api/multipoint":
                            state = manager.setMultipoint(body.optBoolean("enabled", true));
                            break;
                        case "/api/multipoint/action":
                            state = manager.multipointAction(body.optString("action", ""), body.optString("mac", ""));
                            break;
                        case "/api/eq": {
                            String preset = body.isNull("preset") ? null : body.optString("preset", null);
                            int[] gains = null;
                            JSONArray arr = body.optJSONArray("gains");
                            if (arr != null && arr.length() == 10) {
                                gains = new int[10];
                                for (int i = 0; i < 10; i++) gains[i] = arr.optInt(i, 0);
                            }
                            state = manager.setEq(preset, gains);
                            break;
                        }
                        case "/api/key":
                            state = manager.setKeyMapping(body.optString("gesture", ""), body.optInt("function_id", 0));
                            break;
                        case "/api/find": {
                            String side = body.has("side") ? body.optString("side", "off") : (body.optBoolean("enabled", false) ? "both" : "off");
                            state = manager.setFindDevice(side);
                            break;
                        }
                        case "/api/rename":
                            state = manager.renameDevice(body.optString("name", ""));
                            break;
                        default:
                            throw new IOException("Unknown endpoint: " + path);
                    }
                    res.put("ok", true);
                    res.put("state", state);
                } catch (Exception e) {
                    try {
                        res.put("ok", false);
                        res.put("error", e.getMessage() != null ? e.getMessage() : e.getClass().getSimpleName());
                        res.put("state", manager.getStateJson());
                    } catch (JSONException ignored) {
                    }
                }
                resolveJs(reqId, res);
            });
        }
    }
}
