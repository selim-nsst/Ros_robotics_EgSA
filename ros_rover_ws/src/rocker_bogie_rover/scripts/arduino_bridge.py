#!/usr/bin/env python3
import threading
import time

import rospy
import serial
from geometry_msgs.msg import Twist
from sensor_msgs.msg import BatteryState, Range
from std_msgs.msg import Float32

from rocker_bogie_rover.msg import RoverStatus


class ArduinoBridge:
    def __init__(self):
        ns = "/rover/arduino"
        self.port = rospy.get_param(ns + "/port", "/dev/ttyACM0")
        self.baud = int(rospy.get_param(ns + "/baud", 115200))
        self.timeout_s = float(rospy.get_param(ns + "/timeout_s", 0.2))
        self.command_rate_hz = float(rospy.get_param(ns + "/command_rate_hz", 20.0))
        self.frame_id = rospy.get_param(ns + "/status_frame", "base_link")
        self.servo_deg = float(rospy.get_param(ns + "/servo_default_deg", 90.0))
        self.max_linear = float(rospy.get_param(ns + "/max_linear_mps", 0.25))
        self.max_angular = float(rospy.get_param(ns + "/max_angular_radps", 1.4))

        self.cmd = Twist()
        self.cmd_lock = threading.Lock()
        self.last_cmd_time = rospy.Time(0)

        self.serial = serial.Serial(self.port, self.baud, timeout=self.timeout_s)
        time.sleep(2.0)
        self.serial.reset_input_buffer()

        self.status_pub = rospy.Publisher("/rover/status", RoverStatus, queue_size=10)
        self.range_pub = rospy.Publisher("/rover/ultrasonic", Range, queue_size=10)
        self.battery_pub = rospy.Publisher("/rover/battery", BatteryState, queue_size=10)

        rospy.Subscriber("/rover/cmd_vel", Twist, self.cmd_cb, queue_size=1)
        rospy.Subscriber("/rover/servo_angle", Float32, self.servo_cb, queue_size=1)

        self.reader_thread = threading.Thread(target=self.read_loop, daemon=True)
        self.reader_thread.start()
        self.command_timer = rospy.Timer(rospy.Duration(1.0 / self.command_rate_hz), self.write_command)

    def cmd_cb(self, msg):
        msg.linear.x = max(min(msg.linear.x, self.max_linear), -self.max_linear)
        msg.angular.z = max(min(msg.angular.z, self.max_angular), -self.max_angular)
        with self.cmd_lock:
            self.cmd = msg
            self.last_cmd_time = rospy.Time.now()

    def servo_cb(self, msg):
        self.servo_deg = max(min(float(msg.data), 140.0), 0.0)

    def write_command(self, _event):
        with self.cmd_lock:
            age = (rospy.Time.now() - self.last_cmd_time).to_sec()
            linear = self.cmd.linear.x if age < 0.6 else 0.0
            angular = self.cmd.angular.z if age < 0.6 else 0.0
        packet = "V,{:.3f},{:.3f},{:.1f}\n".format(linear, angular, self.servo_deg)
        try:
            self.serial.write(packet.encode("ascii"))
        except serial.SerialException as exc:
            rospy.logerr_throttle(2.0, "Arduino write failed: %s", exc)

    def read_loop(self):
        while not rospy.is_shutdown():
            try:
                raw = self.serial.readline().decode("ascii", errors="ignore").strip()
            except serial.SerialException as exc:
                rospy.logerr_throttle(2.0, "Arduino read failed: %s", exc)
                time.sleep(0.2)
                continue
            if raw:
                self.handle_line(raw)

    def handle_line(self, line):
        if line.startswith("READY"):
            rospy.loginfo("Arduino: %s", line)
            return
        if not line.startswith("T,"):
            rospy.logdebug("Ignoring Arduino line: %s", line)
            return

        parts = line.split(",")
        if len(parts) != 8:
            rospy.logwarn_throttle(2.0, "Bad telemetry line: %s", line)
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
            rospy.logwarn_throttle(2.0, "Could not parse telemetry line: %s", line)
            return

        self.status_pub.publish(status)
        self.publish_range(status.ultrasonic_cm)
        self.publish_battery(status.battery_voltage)

    def publish_range(self, distance_cm):
        msg = Range()
        msg.header.stamp = rospy.Time.now()
        msg.header.frame_id = self.frame_id
        msg.radiation_type = Range.ULTRASOUND
        msg.field_of_view = 0.35
        msg.min_range = 0.03
        msg.max_range = 3.0
        msg.range = float("inf") if distance_cm < 0 else distance_cm / 100.0
        self.range_pub.publish(msg)

    def publish_battery(self, voltage):
        msg = BatteryState()
        msg.header.stamp = rospy.Time.now()
        msg.voltage = voltage
        msg.present = True
        self.battery_pub.publish(msg)

    def shutdown(self):
        try:
            self.serial.write(b"S\n")
            self.serial.close()
        except serial.SerialException:
            pass


if __name__ == "__main__":
    rospy.init_node("arduino_bridge")
    bridge = ArduinoBridge()
    rospy.on_shutdown(bridge.shutdown)
    rospy.spin()
