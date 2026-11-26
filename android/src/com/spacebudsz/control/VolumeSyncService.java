package com.spacebudsz.control;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.content.pm.ServiceInfo;
import android.database.ContentObserver;
import android.media.AudioManager;
import android.os.Build;
import android.os.Handler;
import android.os.IBinder;
import android.os.Looper;
import android.provider.Settings;

import java.io.IOException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/**
 * Foreground service (connectedDevice) that mirrors Android STREAM_MUSIC hardware
 * volume button presses directly into SpaceBuds Z's internal amplifier via CMD 0x21.
 */
public final class VolumeSyncService extends Service {
    public static final String ACTION_START = "com.spacebudsz.control.ACTION_START_SYNC";
    public static final String ACTION_STOP = "com.spacebudsz.control.ACTION_STOP_SYNC";
    public static final String ACTION_BOOST_MAX = "com.spacebudsz.control.ACTION_BOOST_MAX";

    private static final String CHANNEL_ID = "spacebuds_volume_sync";
    private static final int NOTIF_ID = 6251;
    private static final String VOLUME_CHANGED_ACTION = "android.media.VOLUME_CHANGED_ACTION";
    private static final String EXTRA_STREAM_TYPE = "android.media.EXTRA_VOLUME_STREAM_TYPE";

    private final ExecutorService executor = Executors.newSingleThreadExecutor();
    private AudioManager audioManager;
    private SpaceBudsManager manager;
    private volatile int lastSyncedPercent = -1;
    private boolean registered = false;

    private final BroadcastReceiver volumeReceiver = new BroadcastReceiver() {
        @Override
        public void onReceive(Context context, Intent intent) {
            if (intent == null) return;
            if (VOLUME_CHANGED_ACTION.equals(intent.getAction())) {
                int stream = intent.getIntExtra(EXTRA_STREAM_TYPE, -1);
                if (stream == AudioManager.STREAM_MUSIC || stream == -1) {
                    scheduleSync(false);
                }
            }
        }
    };

    private final ContentObserver settingsObserver = new ContentObserver(new Handler(Looper.getMainLooper())) {
        @Override
        public void onChange(boolean selfChange) {
            scheduleSync(false);
        }
    };

    @Override
    public void onCreate() {
        super.onCreate();
        audioManager = (AudioManager) getSystemService(Context.AUDIO_SERVICE);
        manager = SpaceBudsManager.getInstance(this);
        ensureChannel();
    }

    @Override
    public int onStartCommand(Intent intent, int flags, int startId) {
        String action = intent != null ? intent.getAction() : ACTION_START;
        if (ACTION_STOP.equals(action)) {
            manager.setVolumeSyncFlag(false);
            stopForeground(STOP_FOREGROUND_REMOVE);
            stopSelf();
            return START_NOT_STICKY;
        }
        if (ACTION_BOOST_MAX.equals(action)) {
            executor.execute(() -> {
                try {
                    if (!manager.isConnected()) manager.connect(null);
                    manager.setEarbudVolume(100);
                    lastSyncedPercent = 100;
                    updateNotification(100);
                } catch (IOException ignored) {
                }
            });
            return START_STICKY;
        }

        Notification notif = buildNotification(-1);
        if (Build.VERSION.SDK_INT >= 34) {
            startForeground(NOTIF_ID, notif, ServiceInfo.FOREGROUND_SERVICE_TYPE_CONNECTED_DEVICE);
        } else {
            startForeground(NOTIF_ID, notif);
        }

        registerWatchers();
        manager.setVolumeSyncFlag(true);
        scheduleSync(true);
        return START_STICKY;
    }

    private void registerWatchers() {
        if (registered) return;
        IntentFilter filter = new IntentFilter(VOLUME_CHANGED_ACTION);
        if (Build.VERSION.SDK_INT >= 33) {
            registerReceiver(volumeReceiver, filter, Context.RECEIVER_EXPORTED);
        } else {
            registerReceiver(volumeReceiver, filter);
        }
        getContentResolver().registerContentObserver(Settings.System.CONTENT_URI, true, settingsObserver);
        registered = true;
    }

    private void scheduleSync(boolean force) {
        if (audioManager == null) return;
        int cur = audioManager.getStreamVolume(AudioManager.STREAM_MUSIC);
        int max = Math.max(1, audioManager.getStreamMaxVolume(AudioManager.STREAM_MUSIC));
        int pct = Math.max(0, Math.min(100, Math.round(cur * 100f / max)));
        if (!force && pct == lastSyncedPercent) return;

        executor.execute(() -> {
            try {
                if (!manager.isConnected()) {
                    manager.connect(null);
                }
                manager.setEarbudVolume(pct);
                lastSyncedPercent = pct;
                updateNotification(pct);
            } catch (IOException ignored) {
            }
        });
    }

    private void ensureChannel() {
        NotificationManager nm = (NotificationManager) getSystemService(Context.NOTIFICATION_SERVICE);
        if (nm == null) return;
        NotificationChannel ch = new NotificationChannel(
                CHANNEL_ID,
                getString(R.string.sync_channel_name),
                NotificationManager.IMPORTANCE_LOW
        );
        ch.setDescription(getString(R.string.sync_channel_desc));
        ch.setShowBadge(false);
        nm.createNotificationChannel(ch);
    }

    private Notification buildNotification(int pct) {
        Intent openIntent = new Intent(this, MainActivity.class);
        PendingIntent openPi = PendingIntent.getActivity(
                this, 0, openIntent, PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE
        );

        Intent maxIntent = new Intent(this, VolumeSyncService.class);
        maxIntent.setAction(ACTION_BOOST_MAX);
        PendingIntent maxPi = PendingIntent.getService(
                this, 1, maxIntent, PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE
        );

        Intent stopIntent = new Intent(this, VolumeSyncService.class);
        stopIntent.setAction(ACTION_STOP);
        PendingIntent stopPi = PendingIntent.getService(
                this, 2, stopIntent, PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE
        );

        String body = pct >= 0
                ? "Phone volume synced to earbuds (" + pct + "%)"
                : "Watching phone volume buttons for SpaceBuds Z";

        return new Notification.Builder(this, CHANNEL_ID)
                .setSmallIcon(R.drawable.ic_stat_earbuds)
                .setContentTitle("SpaceBuds Z Volume Sync")
                .setContentText(body)
                .setOngoing(true)
                .setContentIntent(openPi)
                .addAction(new Notification.Action.Builder(null, "Max 100%", maxPi).build())
                .addAction(new Notification.Action.Builder(null, "Stop", stopPi).build())
                .build();
    }

    private void updateNotification(int pct) {
        NotificationManager nm = (NotificationManager) getSystemService(Context.NOTIFICATION_SERVICE);
        if (nm != null) {
            nm.notify(NOTIF_ID, buildNotification(pct));
        }
    }

    @Override
    public void onDestroy() {
        if (registered) {
            try {
                unregisterReceiver(volumeReceiver);
            } catch (IllegalArgumentException ignored) {
            }
            try {
                getContentResolver().unregisterContentObserver(settingsObserver);
            } catch (Exception ignored) {
            }
            registered = false;
        }
        manager.setVolumeSyncFlag(false);
        executor.shutdownNow();
        super.onDestroy();
    }

    @Override
    public IBinder onBind(Intent intent) {
        return null;
    }
}
