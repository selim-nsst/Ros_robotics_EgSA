#!/usr/bin/env python3
import rospy
from geometry_msgs.msg import Twist
from std_msgs.msg import String


class CommandMux:
    def __init__(self):
        self.mode = rospy.get_param("/rover/mux/default_mode", "manual")
        self.timeout_s = float(rospy.get_param("/rover/mux/command_timeout_s", 0.6))
        self.manual = Twist()
        self.auto = Twist()
        self.last_manual = rospy.Time(0)
        self.last_auto = rospy.Time(0)

        self.pub = rospy.Publisher("/rover/cmd_vel", Twist, queue_size=1)
        rospy.Subscriber("/rover/mode", String, self.mode_cb, queue_size=1)
        rospy.Subscriber("/rover/manual/cmd_vel", Twist, self.manual_cb, queue_size=1)
        rospy.Subscriber("/rover/autonomous/cmd_vel", Twist, self.auto_cb, queue_size=1)
        rospy.Timer(rospy.Duration(0.05), self.publish)
        rospy.loginfo("Rover command mode: %s", self.mode)

    def mode_cb(self, msg):
        requested = msg.data.strip().lower()
        if requested not in ("manual", "autonomous", "stop"):
            rospy.logwarn("Unknown rover mode '%s'. Use manual, autonomous, or stop.", requested)
            return
        if requested != self.mode:
            rospy.loginfo("Rover command mode: %s", requested)
        self.mode = requested

    def manual_cb(self, msg):
        self.manual = msg
        self.last_manual = rospy.Time.now()

    def auto_cb(self, msg):
        self.auto = msg
        self.last_auto = rospy.Time.now()

    def publish(self, _event):
        now = rospy.Time.now()
        out = Twist()
        if self.mode == "manual" and (now - self.last_manual).to_sec() < self.timeout_s:
            out = self.manual
        elif self.mode == "autonomous" and (now - self.last_auto).to_sec() < self.timeout_s:
            out = self.auto
        self.pub.publish(out)


if __name__ == "__main__":
    rospy.init_node("cmd_mux")
    CommandMux()
    rospy.spin()
