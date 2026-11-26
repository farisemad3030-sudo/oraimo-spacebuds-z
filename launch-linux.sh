#!/usr/bin/env bash
# Launch oraimo SpaceBuds Z Control on Linux (native GTK3+WebKit2 window or CLI)
set -Eeuo pipefail
shopt -s inherit_errexit 2>/dev/null || true

readonly SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
readonly APP_NAME="oraimo SpaceBuds Z"
readonly DESKTOP_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
readonly DESKTOP_FILE="$DESKTOP_DIR/oraimo-spacebuds-z.desktop"

usage() {
  cat <<'EOF'
Usage: ./launch-linux.sh [OPTIONS | CLI_ARGS...]

Options:
  --install-desktop   Install an Ubuntu/GNOME application menu shortcut
  --uninstall-desktop Remove the installed application menu shortcut
  -h, --help          Show this help message

Examples:
  ./launch-linux.sh                    # Open native desktop window
  ./launch-linux.sh --web              # Open in default web browser
  ./launch-linux.sh status             # Print live earbuds telemetry JSON
  ./launch-linux.sh anc anc            # Turn ANC on
  ./launch-linux.sh multipoint on      # Enable dual-device multipoint
EOF
}

install_desktop_entry() {
  mkdir -p -- "$DESKTOP_DIR"
  cat > "$DESKTOP_FILE" <<EOF
[Desktop Entry]
Type=Application
Name=$APP_NAME
Comment=Control ANC, EQ, Multipoint, Touch and Battery for oraimo SpaceBuds Z
Exec=$SCRIPT_DIR/launch-linux.sh
Icon=$SCRIPT_DIR/assets/icons/icon-256.png
Terminal=false
Categories=AudioVideo;Audio;Utility;
StartupWMClass=spacebuds-z
EOF
  chmod 644 -- "$DESKTOP_FILE"
  if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "$DESKTOP_DIR" >/dev/null 2>&1 || true
  fi
  printf 'Installed desktop launcher: %s\n' "$DESKTOP_FILE"
}

uninstall_desktop_entry() {
  rm -f -- "$DESKTOP_FILE"
  printf 'Removed desktop launcher: %s\n' "$DESKTOP_FILE"
}

main() {
  if ! command -v python3 >/dev/null 2>&1; then
    printf 'Error: python3 is required.\n' >&2
    exit 1
  fi

  case "${1:-}" in
    -h|--help)
      usage
      exit 0
      ;;
    --install-desktop)
      install_desktop_entry
      exit 0
      ;;
    --uninstall-desktop)
      uninstall_desktop_entry
      exit 0
      ;;
  esac

  export PYTHONPATH="$SCRIPT_DIR/src${PYTHONPATH:+:$PYTHONPATH}"
  exec python3 -m spacebuds_z "$@"
}

main "$@"
