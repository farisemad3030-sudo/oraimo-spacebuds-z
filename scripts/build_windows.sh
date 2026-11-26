#!/usr/bin/env bash
# Cross-compile 100% offline native Win32 GDI OLED GUI executable (SpaceBudsZ-Control.exe).
# ZERO Edge, ZERO Chrome, ZERO WebView2, ZERO 127.0.0.1 HTTP server, ZERO Python needed on Windows!
set -Eeuo pipefail

ROOT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)"
WIN_DIR="$ROOT_DIR/windows"
OUT_DIR="$ROOT_DIR/dist/windows"
OUT_EXE="$OUT_DIR/SpaceBudsZ-Control.exe"

GO_BIN="${GO_BIN:-$(command -v go || true)}"
if [ -z "$GO_BIN" ] || [ ! -x "$GO_BIN" ]; then
  echo "Error: Go 1.24+ is required (install Go or set GO_BIN=/path/to/go)." >&2
  exit 1
fi

mkdir -p "$OUT_DIR"

# Ensure embedded circular-corner icon + PerMonitorV2 DPI manifest COFF .syso is fresh
python3 "$ROOT_DIR/scripts/build_icons_and_syso.py"

# Run host unit tests
(cd "$WIN_DIR" && "$GO_BIN" test -v ./...)

# Compile Windows test binary too (verifies Win64 struct test file compiles cleanly!)
(cd "$WIN_DIR" && CGO_ENABLED=0 GOOS=windows GOARCH=amd64 "$GO_BIN" test -c -o /tmp/spacebudsz_win_test.exe . && rm -f /tmp/spacebudsz_win_test.exe)

# Cross-compile standalone 100% offline native Win32 GUI .exe (auto-links rsrc_windows_amd64.syso)
(cd "$WIN_DIR" && CGO_ENABLED=0 GOOS=windows GOARCH=amd64 "$GO_BIN" build -trimpath -ldflags="-s -w -H=windowsgui" -o "$OUT_EXE" .)

ls -lh "$OUT_EXE"
file "$OUT_EXE"
