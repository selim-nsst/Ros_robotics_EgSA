cmake_minimum_required(VERSION 3.0.2)
project(rocker_bogie_rover)

find_package(catkin REQUIRED COMPONENTS
  geometry_msgs
  message_generation
  rospy
  sensor_msgs
  std_msgs
)

add_message_files(
  FILES
  RoverStatus.msg
)

generate_messages(
  DEPENDENCIES
  std_msgs
)

catkin_package(
  CATKIN_DEPENDS geometry_msgs message_runtime rospy sensor_msgs std_msgs
)

catkin_install_python(PROGRAMS
  scripts/arduino_bridge.py
  scripts/autonomous_avoidance.py
  scripts/cmd_mux.py
  DESTINATION ${CATKIN_PACKAGE_BIN_DESTINATION}
)
