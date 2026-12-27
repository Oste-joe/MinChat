#!/usr/bin/env bash
# One-time install for Linux (Debian/Ubuntu/Mint, Fedora, Arch).
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"

if [ "$(id -u)" = 0 ]; then
    echo "Run this as your normal user, not with sudo. It asks for sudo when needed."
    exit 1
fi

if command -v apt-get >/dev/null; then
    sudo apt-get update
    sudo apt-get install -y python3-venv python3-tk python3-dev tesseract-ocr \
        tesseract-ocr-eng tesseract-ocr-dan xclip x11-xserver-utils \
        "linux-headers-$(uname -r)" v4l2loopback-dkms
elif command -v dnf >/dev/null; then
    # v4l2loopback comes from RPM Fusion: https://rpmfusion.org/Configuration
    sudo dnf install -y python3 python3-tkinter python3-devel tesseract \
        tesseract-langpack-eng tesseract-langpack-dan xclip xset \
        kernel-devel akmod-v4l2loopback
    sudo akmods --force
elif command -v pacman >/dev/null; then
    echo "If your kernel is not the standard 'linux' one, install its headers package first."
    sudo pacman -S --needed python tk tesseract tesseract-data-eng tesseract-data-dan \
        xclip xorg-xset linux-headers v4l2loopback-dkms
else
    echo "Unknown distro. Install: Python 3.10+ with venv and tkinter, Tesseract (eng+dan), xclip, v4l2loopback."
    exit 1
fi

python3 -m venv .venv
.venv/bin/pip install -r requirements.txt

# virtual camera: load it now and on every boot
echo 'options v4l2loopback exclusive_caps=1 card_label=SnapBridge' |
    sudo tee /etc/modprobe.d/snapbridge.conf >/dev/null
echo v4l2loopback | sudo tee /etc/modules-load.d/snapbridge.conf >/dev/null
if [ -d /sys/module/v4l2loopback ]; then
    echo "v4l2loopback was already loaded. Reboot so the new settings apply."
elif ! sudo modprobe v4l2loopback; then
    echo "Could not load v4l2loopback. Reboot; if it still fails, check Secure Boot."
    exit 1
fi

echo "Done. Next: ./run.sh"
