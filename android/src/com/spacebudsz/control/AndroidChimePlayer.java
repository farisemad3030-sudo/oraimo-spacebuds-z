package com.spacebudsz.control;

import android.content.Context;
import android.media.AudioAttributes;
import android.media.AudioFormat;
import android.media.AudioManager;
import android.media.AudioTrack;

/**
 * Generates a high-clarity stereo locating chime (Left / Right / Both)
 * and boosts media volume to 100% while ringing, then safely restores it.
 */
public final class AndroidChimePlayer {
    private static final int SAMPLE_RATE = 48000;
    private static final double DURATION_SEC = 1.6;

    private final AudioManager audioManager;
    private AudioTrack track;
    private int savedStreamVolume = -1;
    private boolean playing = false;

    public AndroidChimePlayer(Context context) {
        this.audioManager = (AudioManager) context.getApplicationContext().getSystemService(Context.AUDIO_SERVICE);
    }

    public synchronized void start(String side) {
        stop();
        if (audioManager != null) {
            try {
                savedStreamVolume = audioManager.getStreamVolume(AudioManager.STREAM_MUSIC);
                int maxVol = audioManager.getStreamMaxVolume(AudioManager.STREAM_MUSIC);
                audioManager.setStreamVolume(AudioManager.STREAM_MUSIC, maxVol, 0);
            } catch (SecurityException ignored) {
                savedStreamVolume = -1;
            }
        }

        short[] pcm = generateStereoPcm(side);
        int byteCount = pcm.length * 2;
        AudioAttributes attrs = new AudioAttributes.Builder()
                .setUsage(AudioAttributes.USAGE_MEDIA)
                .setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION)
                .build();
        AudioFormat fmt = new AudioFormat.Builder()
                .setSampleRate(SAMPLE_RATE)
                .setEncoding(AudioFormat.ENCODING_PCM_16BIT)
                .setChannelMask(AudioFormat.CHANNEL_OUT_STEREO)
                .build();

        AudioTrack audioTrack = new AudioTrack.Builder()
                .setAudioAttributes(attrs)
                .setAudioFormat(fmt)
                .setBufferSizeInBytes(byteCount)
                .setTransferMode(AudioTrack.MODE_STATIC)
                .build();

        audioTrack.write(pcm, 0, pcm.length);
        int frameCount = pcm.length / 2;
        audioTrack.setLoopPoints(0, frameCount, -1);
        audioTrack.play();

        this.track = audioTrack;
        this.playing = true;
    }

    public synchronized void stop() {
        playing = false;
        if (track != null) {
            try {
                track.stop();
            } catch (IllegalStateException ignored) {
            }
            try {
                track.release();
            } catch (Exception ignored) {
            }
            track = null;
        }
        if (audioManager != null && savedStreamVolume >= 0) {
            try {
                audioManager.setStreamVolume(AudioManager.STREAM_MUSIC, savedStreamVolume, 0);
            } catch (SecurityException ignored) {
            }
            savedStreamVolume = -1;
        }
    }

    public synchronized boolean isPlaying() {
        return playing;
    }

    private static short[] generateStereoPcm(String side) {
        int totalFrames = (int) (SAMPLE_RATE * DURATION_SEC);
        short[] samples = new short[totalFrames * 2];
        double lGain = "right".equalsIgnoreCase(side) ? 0.0 : 1.0;
        double rGain = "left".equalsIgnoreCase(side) ? 0.0 : 1.0;

        double[][] pulses = {
                {0.00, 0.16, 2650.0, 3300.0},
                {0.22, 0.16, 3150.0, 3850.0},
                {0.44, 0.16, 2650.0, 3300.0},
                {0.66, 0.24, 3400.0, 4100.0}
        };

        for (int i = 0; i < totalFrames; i++) {
            double t = (double) i / SAMPLE_RATE;
            double val = 0.0;
            for (double[] p : pulses) {
                double start = p[0];
                double dur = p[1];
                if (t >= start && t < start + dur) {
                    double local = t - start;
                    double env = 1.0;
                    if (local < 0.012) env = local / 0.012;
                    else if (local > dur - 0.025) env = Math.max(0.0, (dur - local) / 0.025);
                    val = (0.65 * Math.sin(2.0 * Math.PI * p[2] * t)
                            + 0.35 * Math.sin(2.0 * Math.PI * p[3] * t)) * env;
                    break;
                }
            }
            int l = (int) Math.max(-32767, Math.min(32767, val * 29000.0 * lGain));
            int r = (int) Math.max(-32767, Math.min(32767, val * 29000.0 * rGain));
            samples[i * 2] = (short) l;
            samples[i * 2 + 1] = (short) r;
        }
        return samples;
    }
}
