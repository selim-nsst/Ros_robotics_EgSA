#!/usr/bin/env bash
set -euo pipefail

sudo apt update
sudo apt install -y \
  python3-colcon-common-extensions \
  python3-rosdep \
  python3-serial \
  ros-humble-ros-base \
  ros-humble-teleop-twist-keyboard

if [ ! -f /etc/ros/rosdep/sources.list.d/20-default.list ]; then
  sudo rosdep init
fi
rosdep update

cd "$(dirname "$0")"
source /opt/ros/humble/setup.bash
rosdep install --from-paths src --ignore-src -r -y
colcon build --symlink-install

grep -qxF "source $(pwd)/install/setup.bash" "$HOME/.bashrc" || \
  echo "source $(pwd)/install/setup.bash" >> "$HOME/.bashrc"

echo "Built rover ROS 2 Humble workspace for Ubuntu 22.04 laptop."
