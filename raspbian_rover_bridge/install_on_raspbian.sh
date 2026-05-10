#!/usr/bin/env bash
set -euo pipefail

sudo apt update
sudo apt install -y python3 python3-pip python3-serial
sudo usermod -a -G dialout "$USER"

mkdir -p "$HOME/rover_bridge"
cp "$(dirname "$0")/pi_serial_tcp_bridge.py" "$HOME/rover_bridge/pi_serial_tcp_bridge.py"
chmod +x "$HOME/rover_bridge/pi_serial_tcp_bridge.py"

cat <<SERVICE | sudo tee /etc/systemd/system/rover-bridge.service >/dev/null
[Unit]
Description=Rover Arduino serial to TCP bridge
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=$USER
ExecStart=/usr/bin/python3 $HOME/rover_bridge/pi_serial_tcp_bridge.py --serial-port /dev/ttyACM0 --tcp-port 8766
Restart=always
RestartSec=2

[Install]
WantedBy=multi-user.target
SERVICE

sudo systemctl daemon-reload
sudo systemctl enable rover-bridge.service

echo "Installed rover bridge. Reboot, then check with:"
echo "  systemctl status rover-bridge.service"
