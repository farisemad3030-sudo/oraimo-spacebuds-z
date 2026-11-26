<div align="center">

<img src="assets/icons/icon-256.png" alt="oraimo SpaceBuds Z Control Icon" width="112" height="112" />

# oraimo SpaceBuds Z Control

**100% Offline Cross-Platform Companion App for oraimo SpaceBuds Z (`OTW-625`)**  
*Windows (Native Win32 `.exe`) • Linux (Pure-Python GTK3) • Android (`APK`)*

[![Version](https://img.shields.io/badge/version-v1.2.0-C2FF2E?style=for-the-badge&labelColor=12161D)](https://github.com/farisemad3030-sudo/oraimo-spacebuds-z/releases/tag/v1.2.0)
[![Windows](https://img.shields.io/badge/Windows-Native_Win32_.exe-38BDF8?style=for-the-badge&logo=windows&logoColor=white&labelColor=12161D)](dist/windows/SpaceBudsZ-Control-v1.2.0-win64.zip)
[![Linux](https://img.shields.io/badge/Linux-GTK3_%2B_.deb-C2FF2E?style=for-the-badge&logo=linux&logoColor=white&labelColor=12161D)](dist/linux/)
[![Android](https://img.shields.io/badge/Android-APK_(API_26--35)-3DDC84?style=for-the-badge&logo=android&logoColor=white&labelColor=12161D)](dist/android/oraimo-spacebuds-z.apk)
[![License](https://img.shields.io/badge/License-MIT-92A0B5?style=for-the-badge&labelColor=12161D)](LICENSE)

<br />

<img src="docs/images/hero-banner.png" alt="oraimo SpaceBuds Z Control Hero Banner" width="100%" />

</div>

---

## Overview

**oraimo SpaceBuds Z Control** is a fast, privacy-first, **100% offline** desktop and mobile companion built directly on the reverse-engineered **Bluetrum AB Mate** Classic Bluetooth RFCOMM (Channel 1) binary protocol for **oraimo SpaceBuds Z (`OTW-625`)**.

- **Zero browser / zero web server on desktop:** Windows ships as a native `3.3 MB` double-buffered Win32 GDI executable (`user32.dll` / `gdi32.dll` / `ws2_32.dll`), and Linux runs a pure-Python GTK3 app — **no Chrome, no Edge, no WebView, no `127.0.0.1`**.
- **Unlocks full earbuds internal loudness on Android & Desktop:** SpaceBuds Z `v0.2.5` omits AVRCP Category 2 (`0x0002`), causing Android phones to disable Absolute Volume and cap loudness below the earbuds' hardware amplifier max. This app sends the verified 3-byte TLV **`CMD 0x21` (`01 01 <0..100>`)** directly to the earbuds' 16-step internal amplifier — plus an optional **Auto Phone-Button Volume Sync** foreground service on Android.

<div align="center">
  <img src="docs/images/features-bento.png" alt="Key Features Bento Grid" width="100%" />
</div>

---

## Downloads (`v1.2.0`)

| Platform | Package | Details |
| :--- | :--- | :--- |
| **Windows (x64)** | [**`SpaceBudsZ-Control-v1.2.0-win64.zip`**](dist/windows/SpaceBudsZ-Control-v1.2.0-win64.zip) | Standalone offline Win32 GUI `.exe` (`3.3 MB`, zero Python/browser needed) |
| **Linux (Standalone)** | [**`oraimo-spacebuds-z`**](dist/linux/oraimo-spacebuds-z) | Single-file pure-Python GTK3 executable (`414 KB`) |
| **Linux (Ubuntu/Debian)** | [**`oraimo-spacebuds-z_1.2.0_all.deb`**](dist/linux/oraimo-spacebuds-z_1.2.0_all.deb) | Native `.deb` installer with GNOME app icon & menu shortcut |
| **Android (8.0–15)** | [**`oraimo-spacebuds-z.apk`**](dist/android/oraimo-spacebuds-z.apk) | Signed APK with 1-Tap Max & Release + Auto Phone-Button Sync |

> You can also grab all prebuilt packages directly from the [**GitHub Releases (`v1.2.0`)**](https://github.com/farisemad3030-sudo/oraimo-spacebuds-z/releases/tag/v1.2.0) page.

---

## Cross-Platform Showcase

<div align="center">
  <img src="docs/images/platforms-showcase.png" alt="Cross-Platform Desktop and Mobile Showcase" width="100%" />
</div>

### Key Capabilities
- **Live Battery Telemetry:** Left bud, Right bud, charging Case percentage, charging flags, and TWS link state.
- **Earbuds Internal Hardware Volume (`0–100%`):** Direct 16-step amplifier slider + **25% / 50% / 75% / Max 100%** presets.
  - *Android exclusive:* **Boost 100% & Release SPP** button + **Auto Phone-Button Volume Sync** (`connectedDevice` foreground service).
- **Noise Control:** Switch between **ANC**, **Off**, and **Transparency** modes (`CMD 0x2C`).
- **10-Band Equalizer:** Official SpaceBuds Z curves (**HavyBass**, **Standard**, **Rock**, **Jazz**, **Vocal**, **Flat**) + live 10-band custom faders (`31Hz–16kHz`, `-12..+12 dB`) with response curve preview (`CMD 0x20`).
- **Dual-Device Multipoint:** Enable/disable dual connection and connect/disconnect paired PC & smartphone endpoints (`CMD 0x33`, `XOR 0xAD` MAC codec).
- **Touch Controls:** Remap all 8 Left & Right tap/press gestures (`CMD 0x22`).
- **Find My Earbuds:** Isolated stereo `48 kHz` locating chime (**Left / Both / Right**) with automatic 100% volume boost and safe restore on stop.
- **Bilingual UI:** Instant **English / العربية** (`LTR` & `RTL`) toggle.

---

## Architecture & Protocol

```mermaid
flowchart LR
    WIN["Windows App\nNative Win32 GDI + ws2_32.dll\n(Zero Browser / Zero Python)"]
    LNX["Linux App\nPure-Python GTK3 + AF_BLUETOOTH\n(Zero WebKit / Zero 127.0.0.1)"]
    AND["Android APK\nNative Java BluetoothSocket +\nVolumeSync ForegroundService"]

    RFCOMM["Classic Bluetooth RFCOMM Ch. 1\nSPP UUID 00001101-0000-1000-8000-00805F9B34FB\nBluetrum AB Mate Binary Frames"]
    BUDS["oraimo SpaceBuds Z (OTW-625)\nFirmware v0.2.5\nANC • 16-Step Amp • 10-Band DSP EQ • Multipoint"]

    WIN --> RFCOMM
    LNX --> RFCOMM
    AND --> RFCOMM
    RFCOMM <--> BUDS
```

### Verified Bluetrum AB Mate Commands (`OTW-625` / `v0.2.5`)

Frame layout (5-byte header, no checksum): `[seq & 0x0F][cmd][type: 1=REQ 2=RESP 3=NOTIFY][frag][len][payload...]`

| Command | ID | Payload Format | Function |
| :--- | :---: | :--- | :--- |
| `DEVICE_INFO` | `0x27` | `[info_id, 0x00]...` | Query MTU (`0xFF`), Battery (`0x01`), FW (`0x02`), EQ (`0x04`), Keys (`0x05`), ANC (`0x0C`), Multipoint (`0x19`/`0x1A`) |
| `EQ` | `0x20` | `[10, mode, int8×10]` | Set official preset (`0..5`) or Custom 10-band EQ (`6`, `-12..+12 dB`) |
| `MUSIC_CONTROL` | `0x21` | `01 01 <0..100>` | **Set earbuds' 16-step internal hardware volume (`0..100%`)** |
| `KEY` | `0x22` | `[key_id, 0x01, func]` | Remap Left/Right Single, Double, Triple Tap, Long Press (`1..8`) |
| `WORK_MODE` | `0x25` | `[0\|1]` | Toggle low-latency Game Mode |
| `ANC_MODE` | `0x2C` | `[0\|1\|2]` | `0=Off`, `1=ANC`, `2=Transparency` |
| `BT_NAME` | `0x2D` | `UTF-8 (1..31 B)` | Rename Bluetooth broadcast name |
| `MULTIPOINT` | `0x33` | TLV `01 01 <0\|1>` / `02..04` | Enable/disable Dual Device or connect/disconnect/unpair `XOR 0xAD` MAC |

> **Important:** SpaceBuds Z exposes **one** RFCOMM SPP control slot at a time. Click **Release** in the desktop app before opening the mobile app (or vice versa).

---

## Quick Start

### Windows
1. Pair and connect your **oraimo SpaceBuds Z** in Windows Bluetooth settings.
2. Download and unzip [`dist/windows/SpaceBudsZ-Control-v1.2.0-win64.zip`](dist/windows/SpaceBudsZ-Control-v1.2.0-win64.zip).
3. Double-click **`SpaceBudsZ-Control.exe`** — runs 100% offline with zero installs.
   *(Alternative pure-Python runner on Windows: double-click [`launch-windows.bat`](launch-windows.bat), or freeze a Python `.exe` on Windows via `.\build-windows-exe.ps1`.)*

### Linux (Ubuntu / Debian / GNOME)
```bash
# Option 1: Run standalone executable directly
./dist/linux/oraimo-spacebuds-z

# Option 2: Install system-wide .deb (adds app icon & desktop launcher)
sudo apt install ./dist/linux/oraimo-spacebuds-z_1.2.0_all.deb

# Option 3: Run from source or CLI
./launch-linux.sh                  # Pure-Python native GTK3 OLED window
./launch-linux.sh status           # Live JSON telemetry
./launch-linux.sh volume 100       # Set internal hardware volume to 100%
./launch-linux.sh anc anc          # Enable Active Noise Cancellation
./launch-linux.sh multipoint on    # Enable Dual-Device Multipoint
```

### Android
1. Install [`dist/android/oraimo-spacebuds-z.apk`](dist/android/oraimo-spacebuds-z.apk) directly on your phone (or via `adb install -r dist/android/oraimo-spacebuds-z.apk`).
2. Grant **Nearby Devices (Bluetooth)** and **Notifications** permissions when prompted.
3. Use **Boost 100% & Release SPP** for instant max volume, or turn on **Auto Phone-Button Sync** to mirror your phone's physical volume buttons directly to the earbuds' hardware amplifier.

---

## Building from Source & Testing

```bash
# Run Python unit tests (codec, TLV parsing, stereo chime isolation, wpctl parser)
PYTHONPATH=src python3 -m unittest discover -s tests -v

# Regenerate all circular-corner icons (Linux PNGs, Windows .ico + .syso, Web favicons, Android mipmaps)
python3 scripts/build_icons_and_syso.py

# Rebuild Linux standalone executable + .deb package
./scripts/build_linux.sh

# Cross-compile Windows offline native Win32 .exe (requires Go 1.24+)
./scripts/build_windows.sh

# Rebuild signed Android APK (requires Android SDK 35 + JDK 11+)
./android/build-apk.sh
```

---

## Project Structure

```text
oraimo-spacebuds-z/
├── assets/icons/         # Circular-corner PNGs (48..1024px) & multi-size Windows app.ico
├── docs/images/          # GitHub showcase visuals (hero banner, bento features, platforms)
├── src/spacebuds_z/      # Python core protocol, RFCOMM client, CLI, GTK3 GUI & Tkinter GUI
├── windows/              # Native Win32 GDI OLED GUI + Winsock2 RFCOMM (Go, zero cgo)
├── android/              # Native Android APK source (Java, BluetoothSocket, VolumeSyncService)
├── scripts/              # Icon/PE resource generator & Linux/Windows build pipelines
├── tests/                # Protocol capture & audio chime unit tests
├── dist/                 # Ready-to-use release packages (Windows ZIP, Linux bin/.deb, Android APK)
└── .agents/skills/       # Curated agent skills used to design, build, test, and ship the project
```

## License

Released under the [MIT License](LICENSE). *Not affiliated with or endorsed by oraimo / Transsion.*
