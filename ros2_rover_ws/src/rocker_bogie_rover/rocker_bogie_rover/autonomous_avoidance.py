#!/usr/bin/env python3
import rclpy
from geometry_msgs.msg import Twist
from rclpy.duration import Duration
from rclpy.node import Node

from rocker_bogie_rover.msg import RoverStatus


class AutonomousAvoidance(Node):
    FORWARD = "forward"
    REVERSE = "reverse"
    TURN = "turn"

    def __init__(self):
        super().__init__("autonomous_avoidance")
        self.declare_parameter("forward_speed_mps", 0.12)
        self.declare_parameter("turn_speed_radps", 0.8)
        self.declare_parameter("stop_distance_cm", 22.0)
        self.declare_parameter("reverse_time_s", 0.5)
        self.declare_parameter("turn_time_s", 0.9)

        self.forward_speed = float(self.get_parameter("forward_speed_mps").value)
        self.turn_speed = float(self.get_parameter("turn_speed_radps").value)
        self.stop_cm = float(self.get_parameter("stop_distance_cm").value)
        self.reverse_time = float(self.get_parameter("reverse_time_s").value)
        self.turn_time = float(self.get_parameter("turn_time_s").value)

        self.status = None
        self.state = self.FORWARD
        self.state_until = self.get_clock().now()
        self.turn_direction = 1.0

        self.pub = self.create_publisher(Twist, "/rover/autonomous/cmd_vel", 1)
        self.create_subscription(RoverStatus, "/rover/status", self.status_cb, 1)
        self.create_timer(0.1, self.tick)

    def status_cb(self, msg):
        self.status = msg

    def blocked_ahead(self):
        if self.status is None:
            return True
        sonar_blocked = 0 < self.status.ultrasonic_cm < self.stop_cm
        return sonar_blocked or self.status.left_obstacle or self.status.right_obstacle

    def choose_turn_direction(self):
        if self.status is None:
            return 1.0
        if self.status.left_obstacle and not self.status.right_obstacle:
            return -1.0
        if self.status.right_obstacle and not self.status.left_obstacle:
            return 1.0
        return self.turn_direction * -1.0

    def tick(self):
        now = self.get_clock().now()
        cmd = Twist()

        if self.state == self.FORWARD:
            if self.blocked_ahead():
                self.state = self.REVERSE
                self.state_until = now + Duration(seconds=self.reverse_time)
                self.turn_direction = self.choose_turn_direction()
                cmd.linear.x = -self.forward_speed * 0.7
            else:
                cmd.linear.x = self.forward_speed

        elif self.state == self.REVERSE:
            if now < self.state_until:
                cmd.linear.x = -self.forward_speed * 0.7
            else:
                self.state = self.TURN
                self.state_until = now + Duration(seconds=self.turn_time)
                cmd.angular.z = self.turn_direction * self.turn_speed

        elif self.state == self.TURN:
            if now < self.state_until:
                cmd.angular.z = self.turn_direction * self.turn_speed
            else:
                self.state = self.FORWARD

        self.pub.publish(cmd)


def main():
    rclpy.init()
    node = AutonomousAvoidance()
    try:
        rclpy.spin(node)
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
