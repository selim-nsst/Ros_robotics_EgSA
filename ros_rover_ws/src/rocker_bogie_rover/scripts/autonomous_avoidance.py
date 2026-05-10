#!/usr/bin/env python3
import rospy
from geometry_msgs.msg import Twist

from rocker_bogie_rover.msg import RoverStatus


class AutonomousAvoidance:
    FORWARD = "forward"
    REVERSE = "reverse"
    TURN = "turn"

    def __init__(self):
        ns = "/rover/autonomous"
        self.forward_speed = float(rospy.get_param(ns + "/forward_speed_mps", 0.12))
        self.turn_speed = float(rospy.get_param(ns + "/turn_speed_radps", 0.8))
        self.stop_cm = float(rospy.get_param(ns + "/stop_distance_cm", 22.0))
        self.clear_cm = float(rospy.get_param(ns + "/clear_distance_cm", 35.0))
        self.reverse_time = float(rospy.get_param(ns + "/reverse_time_s", 0.5))
        self.turn_time = float(rospy.get_param(ns + "/turn_time_s", 0.9))

        self.status = None
        self.state = self.FORWARD
        self.state_until = rospy.Time(0)
        self.turn_direction = 1.0

        self.pub = rospy.Publisher("/rover/autonomous/cmd_vel", Twist, queue_size=1)
        rospy.Subscriber("/rover/status", RoverStatus, self.status_cb, queue_size=1)
        rospy.Timer(rospy.Duration(0.1), self.tick)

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

    def tick(self, _event):
        now = rospy.Time.now()
        cmd = Twist()

        if self.state == self.FORWARD:
            if self.blocked_ahead():
                self.state = self.REVERSE
                self.state_until = now + rospy.Duration(self.reverse_time)
                self.turn_direction = self.choose_turn_direction()
                cmd.linear.x = -self.forward_speed * 0.7
            else:
                cmd.linear.x = self.forward_speed

        elif self.state == self.REVERSE:
            if now < self.state_until:
                cmd.linear.x = -self.forward_speed * 0.7
            else:
                self.state = self.TURN
                self.state_until = now + rospy.Duration(self.turn_time)
                cmd.angular.z = self.turn_direction * self.turn_speed

        elif self.state == self.TURN:
            if now < self.state_until:
                cmd.angular.z = self.turn_direction * self.turn_speed
            else:
                self.state = self.FORWARD

        self.pub.publish(cmd)


if __name__ == "__main__":
    rospy.init_node("autonomous_avoidance")
    AutonomousAvoidance()
    rospy.spin()
