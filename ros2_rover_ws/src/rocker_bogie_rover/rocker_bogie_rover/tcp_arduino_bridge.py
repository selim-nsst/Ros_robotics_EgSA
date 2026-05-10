#!/usr/bin/env python3
import math
import socket
import threading
import time

import rclpy
from geometry_msgs.msg import Twist
from rclpy.node import Node
from sensor_msgs.msg import BatteryState, Range
from std_msgs.msg import Float32

from rocker_bogie_rover.msg import RoverStatus


class TcpArduinoBridge(Node):
    def __init__(self):
        super().__init__("tcp_arduino_bridge")
        self.declare_parameter("pi_host", "192.168.1.50")
        self.declare_parameter("pi_port", 8766)
        self.declare_parameter("command_rate_hz", 20.0)
        self.declare_parameter("status_frame", "base_link")
        self.declare_parameter("servo_default_deg", 90.0)
        self.declare_parameter("max_linear_mps", 0.25)
        self.declare_parameter("max_angular_radps", 1.4)

        self.pi_host = self.get_parameter("pi_host").value
        self.pi_port = int(self.get_parameter("pi_port").value)
        self.frame_id = self.get_parameter("status_frame").value
        self.servo_deg = float(self.get_parameter("servo_default_deg").value)
        self.max_linear = float(self.get_parameter("max_linear_mps").value)
        self.max_angular = float(self.get_parameter("max_angular_radps").value)

        self.cmd = Twist()
        self.cmd_lock = threading.Lock()
        self.socket_lock = threading.Lock()
        self.sock = None
        self.last_cmd_time = self.get_clock().now()

        self.status_pub = self.create_publisher(RoverStatus, "/rover/status", 10)
        self.range_pub = self.create_publisher(Range, "/rover/ultrasonic", 10)
        self.battery_pub = self.create_publisher(BatteryState, "/rover/battery", 10)

        self.create_subscription(Twist, "/rover/cmd_vel", self.cmd_cb, 1)
        self.create_subscription(Float32, "/rover/servo_angle", self.servo_cb, 1)

        threading.Thread(target=self.connection_loop, daemon=True).start()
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

    def connection_loop(self):
        while rclpy.ok():
            try:
                self.get_logger().info(f"Connecting to rover Pi at {self.pi_host}:{self.pi_port}")
                sock = socket.create_connection((self.pi_host, self.pi_port), timeout=5.0)
                sock.settimeout(0.5)
                with self.socket_lock:
                    self.sock = sock
                self.get_logger().info("Connected to rover Pi bridge")
                self.read_loop(sock)
            except OSError as exc:
                self.get_logger().warning(f"Rover Pi bridge unavailable: {exc}")
                time.sleep(2.0)
            finally:
                with self.socket_lock:
                    if self.sock:
                        try:
                            self.sock.close()
                        except OSError:
                            pass
                    self.sock = None

    def read_loop(self, sock):
        buffer = b""
        while rclpy.ok():
            try:
                data = sock.recv(256)
            except socket.timeout:
                continue
            except OSError:
                break
            if not data:
                break
            buffer += data
            while b"\n" in buffer:
                line, buffer = buffer.split(b"\n", 1)
                self.handle_line(line.decode("ascii", errors="ignore").strip())

    def write_command(self):
        with self.cmd_lock:
            age = (self.get_clock().now() - self.last_cmd_time).nanoseconds / 1e9
            linear = self.cmd.linear.x if age < 0.6 else 0.0
            angular = self.cmd.angular.z if age < 0.6 else 0.0
        packet = f"V,{linear:.3f},{angular:.3f},{self.servo_deg:.1f}\n".encode("ascii")

        with self.socket_lock:
            sock = self.sock
        if not sock:
            return
        try:
            sock.sendall(packet)
        except OSError:
            with self.socket_lock:
                self.sock = None

    def handle_line(self, line):
        if line.startswith("READY"):
            self.get_logger().info(f"Arduino says: {line}")
            return
        if not line.startswith("T,"):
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
        with self.socket_lock:
            sock = self.sock
        if sock:
            try:
                sock.sendall(b"S\n")
                sock.close()
            except OSError:
                pass
        super().destroy_node()


def main():
    rclpy.init()
    node = TcpArduinoBridge()
    try:
        rclpy.spin(node)
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
