#!/usr/bin/env bash
set -euo pipefail

sudo apt update
sudo apt install -y \
  python3-catkin-tools \
  python3-rosdep \
  python3-serial \
  ros-noetic-ros-base \
  ros-noetic-teleop-twist-keyboard

if ! rosdep --version >/dev/null 2>&1; then
  echo "rosdep is not available after install" >&2
  exit 1
fi

if [ ! -f /etc/ros/rosdep/sources.list.d/20-default.list ]; then
  sudo rosdep init
fi
rosdep update

cd "$(dirname "$0")"
source /opt/ros/noetic/setup.bash
rosdep install --from-paths src --ignore-src -r -y
catkin_make

echo "source $(pwd)/devel/setup.bash" >> "$HOME/.bashrc"
echo "Built rover ROS workspace."
