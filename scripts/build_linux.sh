#!/usr/bin/env bash
# Package standalone Linux executable (single-file zipapp) + native Ubuntu/Debian .deb installer
set -Eeuo pipefail

ROOT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)"
DIST_DIR="$ROOT_DIR/dist/linux"
STAGE_ZIP="$(mktemp -d)"
STAGE_DEB="$(mktemp -d)"
trap 'rm -rf "$STAGE_ZIP" "$STAGE_DEB"' EXIT

mkdir -p "$DIST_DIR"

# 1. Build single-file standalone Linux executable (oraimo-spacebuds-z)
cp -r "$ROOT_DIR/src/spacebuds_z" "$STAGE_ZIP/spacebuds_z"
find "$STAGE_ZIP" -name "__pycache__" -type d -exec rm -rf {} +
cat > "$STAGE_ZIP/__main__.py" <<'EOF'
import sys
from spacebuds_z.cli import main

raise SystemExit(main())
EOF

python3 -m zipapp "$STAGE_ZIP" \
  -o "$DIST_DIR/oraimo-spacebuds-z" \
  -p "/usr/bin/env python3" \
  -c
chmod +x "$DIST_DIR/oraimo-spacebuds-z"

# 2. Build Ubuntu/Debian .deb package (installs binary + icon set + GNOME desktop entry)
mkdir -p \
  "$STAGE_DEB/DEBIAN" \
  "$STAGE_DEB/usr/bin" \
  "$STAGE_DEB/usr/share/applications"

cp "$DIST_DIR/oraimo-spacebuds-z" "$STAGE_DEB/usr/bin/oraimo-spacebuds-z"
chmod 755 "$STAGE_DEB/usr/bin/oraimo-spacebuds-z"

for sz in 48 64 128 256 512; do
  mkdir -p "$STAGE_DEB/usr/share/icons/hicolor/${sz}x${sz}/apps"
  cp "$ROOT_DIR/assets/icons/icon-${sz}.png" \
     "$STAGE_DEB/usr/share/icons/hicolor/${sz}x${sz}/apps/oraimo-spacebuds-z.png"
done

cat > "$STAGE_DEB/usr/share/applications/oraimo-spacebuds-z.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Name=oraimo SpaceBuds Z
Comment=Control ANC, Internal Volume, EQ, Multipoint, Touch & Battery for oraimo SpaceBuds Z
Exec=/usr/bin/oraimo-spacebuds-z
Icon=oraimo-spacebuds-z
Terminal=false
Categories=AudioVideo;Audio;Utility;
StartupWMClass=spacebuds-z
EOF

cat > "$STAGE_DEB/DEBIAN/control" <<'EOF'
Package: oraimo-spacebuds-z
Version: 1.2.0
Section: sound
Priority: optional
Architecture: all
Depends: python3 (>= 3.10), gir1.2-gtk-3.0, python3-gi
Maintainer: SpaceBuds Z Companion <local@spacebudsz>
Description: 100% offline native desktop companion app for oraimo SpaceBuds Z (OTW-625)
 Pure-Python native GTK3 OLED GUI (zero browser / zero local web server).
 Controls ANC, internal hardware volume, 10-band EQ, Dual-Device Multipoint,
 touch gestures, stereo Find My Earbuds chime, and battery telemetry over RFCOMM.
EOF

rm -f "$DIST_DIR"/*.deb
chmod 755 "$STAGE_DEB"
find "$STAGE_DEB/usr" -type d -exec chmod 755 {} +
find "$STAGE_DEB/usr/share" -type f -exec chmod 644 {} +
dpkg-deb --build --root-owner-group "$STAGE_DEB" "$DIST_DIR/oraimo-spacebuds-z_1.2.0_all.deb"

# 3. Also refresh local user icons & desktop launcher on this machine
for sz in 48 64 128 256 512; do
  mkdir -p "$HOME/.local/share/icons/hicolor/${sz}x${sz}/apps"
  cp "$ROOT_DIR/assets/icons/icon-${sz}.png" \
     "$HOME/.local/share/icons/hicolor/${sz}x${sz}/apps/oraimo-spacebuds-z.png"
done
"$ROOT_DIR/launch-linux.sh" --install-desktop
if command -v gtk-update-icon-cache >/dev/null 2>&1; then
  gtk-update-icon-cache -f -t "$HOME/.local/share/icons/hicolor" >/dev/null 2>&1 || true
fi

ls -lh "$DIST_DIR"
