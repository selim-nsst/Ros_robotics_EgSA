# Raspbian Pi + Ubuntu 22 Laptop ROS 2 Setup

This is the setup you asked for:

- Raspberry Pi 3 Model B stays on Raspbian.
- Ubuntu 22 laptop runs ROS 2 Humble.
- Arduino Uno runs the new ROS serial firmware.
- ESP-CAM stays as an independent Wi-Fi camera.

ROS 2 Humble officially targets Ubuntu 22.04 Jammy. Raspbian/Debian is not the easy binary install path, so the Pi will run a small Python bridge instead of full ROS. This is much easier and still gives you ROS control from the laptop.

Official reference: [ROS 2 Humble installation](https://docs.ros.org/en/humble/Installation.html)

## 1. Upload Arduino Firmware

Upload this sketch to the Arduino Uno:

```text
D:\ROS\galaxy-rvr-ros-firmware\galaxy-rvr-ros-firmware.ino
```

Install Arduino library:

```text
SoftPWM
```

Connect Arduino Uno to Raspberry Pi by USB.

## 2. Install the Raspbian Bridge on the Pi

Copy this folder to the Raspberry Pi:

```text
D:\ROS\raspbian_rover_bridge
```

On the Pi:

```bash
cd ~/raspbian_rover_bridge
chmod +x install_on_raspbian.sh
./install_on_raspbian.sh
sudo reboot
```

After reboot:

```bash
systemctl status rover-bridge.service
hostname -I
```

Write down the Pi IP address, for example:

```text
192.168.1.50
```

If Arduino is not `/dev/ttyACM0`, check:

```bash
ls /dev/ttyACM* /dev/ttyUSB*
```

Then edit:

```bash
sudo nano /etc/systemd/system/rover-bridge.service
sudo systemctl daemon-reload
sudo systemctl restart rover-bridge.service
```

## 3. Install ROS 2 Humble on Ubuntu 22 Laptop

Install ROS 2 Humble from the official Ubuntu 22.04 instructions:

```text
https://docs.ros.org/en/humble/Installation/Ubuntu-Install-Debs.html
```

Then copy this workspace to the laptop:

```text
D:\ROS\ros2_rover_ws
```

On Ubuntu 22:

```bash
cd ~/ros2_rover_ws
chmod +x setup_laptop_humble.sh
chmod +x src/rocker_bogie_rover/rocker_bogie_rover/*.py
./setup_laptop_humble.sh
```

## 4. Start ROS Control from the Laptop

Replace `192.168.1.50` with your Pi IP:

```bash
source ~/ros2_rover_ws/install/setup.bash
ros2 launch rocker_bogie_rover rover_laptop_raspbian.launch.py pi_host:=192.168.1.50 mode:=manual
```

In another terminal:

```bash
source ~/ros2_rover_ws/install/setup.bash
ros2 topic echo /rover/status
```

If you see battery and ultrasonic data, communication works.

## 5. Manual Laptop Control

In another laptop terminal:

```bash
source /opt/ros/humble/setup.bash
ros2 run teleop_twist_keyboard teleop_twist_keyboard --ros-args -r cmd_vel:=/rover/manual/cmd_vel
```

Switch to manual mode:

```bash
ros2 topic pub --once /rover/mode std_msgs/msg/String "{data: manual}"
```

Emergency software stop:

```bash
ros2 topic pub --once /rover/mode std_msgs/msg/String "{data: stop}"
```

## 6. Autonomous Mode

Switch to autonomous mode:

```bash
ros2 topic pub --once /rover/mode std_msgs/msg/String "{data: autonomous}"
```

Or start directly:

```bash
ros2 launch rocker_bogie_rover rover_laptop_raspbian.launch.py pi_host:=192.168.1.50 mode:=autonomous
```

Tune autonomous speeds and obstacle distance here:

```text
D:\ROS\ros2_rover_ws\src\rocker_bogie_rover\config\rover.yaml
```

## 7. What Runs Where

Raspberry Pi Raspbian:

- `pi_serial_tcp_bridge.py`
- Reads/writes Arduino USB serial
- Opens TCP port `8766`

Ubuntu 22 laptop:

- ROS 2 Humble
- `/rover/status`
- `/rover/cmd_vel`
- manual mode
- autonomous mode
- keyboard control
- later RViz/Nav2

Arduino Uno:

- motor control
- ultrasonic reading
- IR obstacle reading
- battery reading
- watchdog stop if commands stop

## 8. ESP-CAM

Use it as before as a Wi-Fi camera:

```text
http://<ESP_CAM_IP>:9000/mjpg
```

## 9. First Test Order

1. Lift the rover wheels.
2. Start Pi bridge.
3. Start ROS launch on laptop.
4. Confirm `/rover/status`.
5. Test keyboard forward/back/left/right for one second only.
6. Put rover on floor at low speed.
7. Test `stop`.
8. Test autonomous in a clear area with your hand ready near power.

This setup is professional enough for learning and real testing, but still simple enough to debug.
