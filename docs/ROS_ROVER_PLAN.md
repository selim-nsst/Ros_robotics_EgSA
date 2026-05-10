# Rocker-Bogie Rover ROS 2 Upgrade Plan

This folder now contains a complete starter upgrade path for your rover:

- `galaxy-rvr`: original Arduino/mobile-app firmware, unchanged.
- `ai-camera-firmware`: original ESP-CAM firmware, unchanged.
- `galaxy-rvr-ros-firmware`: new Arduino firmware for Raspberry Pi ROS control.
- `ros2_rover_ws`: recommended ROS 2 Jazzy workspace for the Raspberry Pi and laptop.
- `ros_rover_ws`: optional legacy ROS 1 draft. Do not use this as the main path in 2026.

I checked the current ROS status: ROS 1 Noetic reached end-of-life on May 31, 2025, while ROS 2 Jazzy is the current long-term support path for Ubuntu 24.04. For a professional new build, use ROS 2.

Sources:

- [ROS Noetic EOL announcement](https://www.ros.org/blog/noetic-eol/)
- [ROS 2 Jazzy installation docs](https://docs.ros.org/en/jazzy/Installation.html)
- [ROS 2 on Raspberry Pi guide](https://docs.ros.org/en/jazzy/How-To-Guides/Installing-on-Raspberry-Pi.html)

## 1. Target Architecture

```text
Laptop joystick/keyboard/RViz
        |
        | Wi-Fi, ROS 2 DDS
        v
Raspberry Pi 3 Model B running ROS 2 rover nodes
        |
        | USB serial, 115200 baud
        v
Arduino Uno running galaxy-rvr-ros-firmware
        |
        v
Motors, ultrasonic sensor, IR sensors, battery input, camera servo
```

The ESP-CAM should work as an independent Wi-Fi camera. The Uno has only one hardware serial port, so in ROS mode the Uno should talk to the Pi over USB serial, not to the ESP-CAM/app link.

## 2. Operating System

Recommended:

- Raspberry Pi 3 Model B
- Ubuntu Server 24.04 64-bit
- ROS 2 Jazzy `ros-base`

Raspberry Pi OS/Raspbian can work only with extra source builds or containers. Because you said your ROS knowledge is tiny, Ubuntu 24.04 plus ROS 2 Jazzy is the cleaner route.

## 3. Hardware Checklist

- Arduino Uno connected to Raspberry Pi by USB.
- Existing motor, ultrasonic, IR, battery, and servo wiring stays on the Arduino.
- Raspberry Pi powered from a stable 5 V, 2.5 A or stronger regulator.
- Common ground between Pi/Arduino/motor power. USB usually provides Pi-Arduino ground, but power wiring still matters.
- First tests with wheels lifted off the ground.
- Add a real physical emergency stop before serious outdoor driving.

## 4. Arduino Firmware

Upload this sketch with Arduino IDE:

```text
D:\ROS\galaxy-rvr-ros-firmware\galaxy-rvr-ros-firmware.ino
```

Install Arduino library:

```text
SoftPWM
```

Serial protocol:

- Pi sends `V,<linear_mps>,<angular_radps>,<servo_deg>`
- Pi sends `P,<left_percent>,<right_percent>,<servo_deg>` for direct testing
- Pi sends `S` for stop
- Arduino returns telemetry lines with battery, ultrasonic, IR, mode, and motor power

Tune these firmware values after real testing:

- `MAX_LINEAR_MPS`
- `TRACK_WIDTH_M`
- `MOTOR_DIRECTIONS` in `car_control.h` if a side moves backward

## 5. Raspberry Pi Setup

Copy `D:\ROS\ros2_rover_ws` to the Pi as `~/ros2_rover_ws`.

Install ROS 2 Jazzy first using the official docs, then run:

```bash
cd ~/ros2_rover_ws
chmod +x setup_pi_jazzy.sh
chmod +x src/rocker_bogie_rover/rocker_bogie_rover/*.py
./setup_pi_jazzy.sh
sudo usermod -a -G dialout $USER
sudo reboot
```

After reboot:

```bash
ls /dev/ttyACM*
```

Usually the Arduino is `/dev/ttyACM0`.

## 6. Start the Rover on the Pi

```bash
source ~/ros2_rover_ws/install/setup.bash
ros2 launch rocker_bogie_rover rover.launch.py port:=/dev/ttyACM0 mode:=manual
```

Check telemetry:

```bash
ros2 topic echo /rover/status
ros2 topic echo /rover/battery
ros2 topic echo /rover/ultrasonic
```

## 7. Manual Laptop Control Mode

Install ROS 2 Jazzy on the laptop too, or use another machine on the same Wi-Fi with ROS 2.

On the laptop:

```bash
source /opt/ros/jazzy/setup.bash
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

## 8. Autonomous Mode

Start directly in autonomous mode:

```bash
ros2 launch rocker_bogie_rover rover.launch.py port:=/dev/ttyACM0 mode:=autonomous
```

Or switch while running:

```bash
ros2 topic pub --once /rover/mode std_msgs/msg/String "{data: autonomous}"
```

The starter autonomous behavior is intentionally conservative:

1. Drive forward slowly.
2. Reverse if ultrasonic or IR sensors detect an obstacle.
3. Turn away from the blocked side.
4. Continue forward.

Tune it here:

```text
D:\ROS\ros2_rover_ws\src\rocker_bogie_rover\config\rover.yaml
```

## 9. Important ROS 2 Topics

- `/rover/manual/cmd_vel`: laptop/manual velocity command.
- `/rover/autonomous/cmd_vel`: autonomous node velocity command.
- `/rover/cmd_vel`: selected command sent to Arduino.
- `/rover/mode`: `manual`, `autonomous`, or `stop`.
- `/rover/status`: custom rover telemetry.
- `/rover/ultrasonic`: standard `sensor_msgs/Range`.
- `/rover/battery`: standard `sensor_msgs/BatteryState`.
- `/rover/servo_angle`: camera servo angle as `std_msgs/Float32`.

## 10. ESP-CAM Video

Keep the ESP-CAM firmware as a Wi-Fi camera. Open:

```text
http://<ESP_CAM_IP>:9000/mjpg
```

Later you can add a ROS 2 camera bridge that republishes this stream as `/camera/image_raw`. First get driving, stopping, and obstacle avoidance stable.

## 11. Professional Roadmap

Phase 1: Bring-up

- Upload ROS Arduino firmware.
- Confirm `/rover/status` updates.
- Test manual control with wheels lifted.
- Tune motor directions and speed limits.

Phase 2: Reliable field robot

- Add physical emergency stop.
- Add stable Pi power regulator.
- Add a udev rule for `/dev/rover_arduino`.
- Mount the Pi and wiring so nothing moves during driving.

Phase 3: Real autonomy

- Add wheel encoders.
- Add an IMU.
- Publish odometry and TF.
- Create a URDF model.
- Add lidar or a depth camera.

Phase 4: Navigation

- Use SLAM Toolbox or RTAB-Map.
- Use Nav2 for goal-based navigation.
- Visualize and command the rover from RViz.

Your current ultrasonic and two IR sensors are enough for obstacle avoidance, but not enough for professional mapping/navigation. For true autonomy, odometry plus lidar/depth sensing is the next big upgrade.
