#!/usr/bin/env python3
import rclpy
from geometry_msgs.msg import Twist
from rclpy.node import Node
from std_msgs.msg import String


class CommandMux(Node):
    def __init__(self):
        super().__init__("cmd_mux")
        self.declare_parameter("default_mode", "manual")
        self.declare_parameter("command_timeout_s", 0.6)

        self.mode = self.get_parameter("default_mode").value
        self.timeout_s = float(self.get_parameter("command_timeout_s").value)
        self.manual = Twist()
        self.auto = Twist()
        self.last_manual = self.get_clock().now()
        self.last_auto = self.get_clock().now()

        self.pub = self.create_publisher(Twist, "/rover/cmd_vel", 1)
        self.create_subscription(String, "/rover/mode", self.mode_cb, 1)
        self.create_subscription(Twist, "/rover/manual/cmd_vel", self.manual_cb, 1)
        self.create_subscription(Twist, "/rover/autonomous/cmd_vel", self.auto_cb, 1)
        self.create_timer(0.05, self.publish)
        self.get_logger().info(f"Rover command mode: {self.mode}")

    def mode_cb(self, msg):
        requested = msg.data.strip().lower()
        if requested not in ("manual", "autonomous", "stop"):
            self.get_logger().warning(f"Unknown mode '{requested}'. Use manual, autonomous, or stop.")
            return
        if requested != self.mode:
            self.get_logger().info(f"Rover command mode: {requested}")
        self.mode = requested

    def manual_cb(self, msg):
        self.manual = msg
        self.last_manual = self.get_clock().now()

    def auto_cb(self, msg):
        self.auto = msg
        self.last_auto = self.get_clock().now()

    def publish(self):
        now = self.get_clock().now()
        out = Twist()
        if self.mode == "manual":
            age = (now - self.last_manual).nanoseconds / 1e9
            if age < self.timeout_s:
                out = self.manual
        elif self.mode == "autonomous":
            age = (now - self.last_auto).nanoseconds / 1e9
            if age < self.timeout_s:
                out = self.auto
        self.pub.publish(out)


def main():
    rclpy.init()
    node = CommandMux()
    try:
        rclpy.spin(node)
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
