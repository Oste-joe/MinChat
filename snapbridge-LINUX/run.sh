#!/usr/bin/env bash
# Start Snap bridge. Extra arguments go to main.py, e.g. ./run.sh --calibrate
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"

fail() { echo "$1" >&2; exit 1; }

[ -x .venv/bin/python ] || fail "Run ./setup.sh first."
[ "${XDG_SESSION_TYPE:-}" != wayland ] ||
    fail "Wayland blocks mouse control and screen reading. Log in with an X11/Xorg session."
[ -n "${DISPLAY:-}" ] || fail "No display. Run this from a terminal on the desktop."
command -v xclip >/dev/null || command -v xsel >/dev/null || fail "Install xclip."
command -v tesseract >/dev/null || fail "Install tesseract."
[ -d /sys/module/v4l2loopback ] || fail "Virtual camera not loaded: sudo modprobe v4l2loopback"

# keep the screen from blanking while the bot runs
if command -v xset >/dev/null; then xset s off -dpms || true; fi

exec .venv/bin/python main.py "$@"
