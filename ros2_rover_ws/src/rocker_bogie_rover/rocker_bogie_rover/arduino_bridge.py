#!/usr/bin/env python3
import math
import threading
import time

import rclpy
from geometry_msgs.msg import Twist
from rclpy.node import Node
from sensor_msgs.msg import BatteryState, Range
from std_msgs.msg import Float32

try:
    import serial
except ImportError as exc:
    raise SystemExit("Install pyserial: sudo apt install python3-serial") from exc

from rocker_bogie_rover.msg import RoverStatus


class ArduinoBridge(Node):
    def __init__(self):
        super().__init__("arduino_bridge")
        self.declare_parameter("port", "/dev/ttyACM0")
        self.declare_parameter("baud", 115200)
        self.declare_parameter("timeout_s", 0.2)
        self.declare_parameter("command_rate_hz", 20.0)
        self.declare_parameter("status_frame", "base_link")
        self.declare_parameter("servo_default_deg", 90.0)
        self.declare_parameter("max_linear_mps", 0.25)
        self.declare_parameter("max_angular_radps", 1.4)

        self.port = self.get_parameter("port").value
        self.baud = int(self.get_parameter("baud").value)
        self.timeout_s = float(self.get_parameter("timeout_s").value)
        self.frame_id = self.get_parameter("status_frame").value
        self.servo_deg = float(self.get_parameter("servo_default_deg").value)
        self.max_linear = float(self.get_parameter("max_linear_mps").value)
        self.max_angular = float(self.get_parameter("max_angular_radps").value)

        self.cmd = Twist()
        self.cmd_lock = threading.Lock()
        self.last_cmd_time = self.get_clock().now()

        self.serial = serial.Serial(self.port, self.baud, timeout=self.timeout_s)
        time.sleep(2.0)
        self.serial.reset_input_buffer()
        self.get_logger().info(f"Connected to Arduino on {self.port} at {self.baud} baud")

        self.status_pub = self.create_publisher(RoverStatus, "/rover/status", 10)
        self.range_pub = self.create_publisher(Range, "/rover/ultrasonic", 10)
        self.battery_pub = self.create_publisher(BatteryState, "/rover/battery", 10)

        self.create_subscription(Twist, "/rover/cmd_vel", self.cmd_cb, 1)
        self.create_subscription(Float32, "/rover/servo_angle", self.servo_cb, 1)

        self.reader_thread = threading.Thread(target=self.read_loop, daemon=True)
        self.reader_thread.start()
        rate = float(self.get_parameter("command_rate_hz").value)
        self.create_timer(1.0 / rate, self.write_command)

    def cmd_cb(self, msg):
        msg.linear.x = max(min(msg.linear.x, self.max_linear), -self.max_linear)
        msg.angular.z = max(min(msg.angular.z, self.max_angular), -self.max_angular)
        with self.cmd_lock:
            self.cmd = msg
            self.last_cmd_time = self.get_clock().now()

    def servo_cb(self, msg):
        self.servo_deg = max(min(float(msg.data), 140.0), 0.0)

    def write_command(self):
        with self.cmd_lock:
            age = (self.get_clock().now() - self.last_cmd_time).nanoseconds / 1e9
            linear = self.cmd.linear.x if age < 0.6 else 0.0
            angular = self.cmd.angular.z if age < 0.6 else 0.0
        packet = f"V,{linear:.3f},{angular:.3f},{self.servo_deg:.1f}\n"
        try:
            self.serial.write(packet.encode("ascii"))
        except serial.SerialException as exc:
            self.get_logger().error(f"Arduino write failed: {exc}")

    def read_loop(self):
        while rclpy.ok():
            try:
                raw = self.serial.readline().decode("ascii", errors="ignore").strip()
            except serial.SerialException as exc:
                self.get_logger().error(f"Arduino read failed: {exc}")
                time.sleep(0.2)
                continue
            if raw:
                self.handle_line(raw)

    def handle_line(self, line):
        if line.startswith("READY"):
            self.get_logger().info(f"Arduino says: {line}")
            return
        if not line.startswith("T,"):
            self.get_logger().debug(f"Ignoring Arduino line: {line}")
            return

        parts = line.split(",")
        if len(parts) != 8:
            self.get_logger().warning(f"Bad telemetry line: {line}")
            return

        status = RoverStatus()
        try:
            status.battery_voltage = float(parts[1])
            status.ultrasonic_cm = float(parts[2])
            status.left_obstacle = bool(int(parts[3]))
            status.right_obstacle = bool(int(parts[4]))
            status.arduino_mode = int(parts[5])
            status.left_power = int(parts[6])
            status.right_power = int(parts[7])
        except ValueError:
            self.get_logger().warning(f"Could not parse telemetry line: {line}")
            return

        self.status_pub.publish(status)
        self.publish_range(status.ultrasonic_cm)
        self.publish_battery(status.battery_voltage)

    def publish_range(self, distance_cm):
        msg = Range()
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.header.frame_id = self.frame_id
        msg.radiation_type = Range.ULTRASOUND
        msg.field_of_view = 0.35
        msg.min_range = 0.03
        msg.max_range = 3.0
        msg.range = math.inf if distance_cm < 0 else distance_cm / 100.0
        self.range_pub.publish(msg)

    def publish_battery(self, voltage):
        msg = BatteryState()
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.voltage = voltage
        msg.present = True
        self.battery_pub.publish(msg)

    def destroy_node(self):
        try:
            self.serial.write(b"S\n")
            self.serial.close()
        except serial.SerialException:
            pass
        super().destroy_node()


def main():
    rclpy.init()
    node = ArduinoBridge()
    try:
        rclpy.spin(node)
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
