cmake_minimum_required(VERSION 3.8)
project(rocker_bogie_rover)

find_package(ament_cmake REQUIRED)
find_package(geometry_msgs REQUIRED)
find_package(rclpy REQUIRED)
find_package(rosidl_default_generators REQUIRED)
find_package(sensor_msgs REQUIRED)
find_package(std_msgs REQUIRED)

rosidl_generate_interfaces(${PROJECT_NAME}
  "msg/RoverStatus.msg"
)

install(PROGRAMS
  rocker_bogie_rover/arduino_bridge.py
  rocker_bogie_rover/autonomous_avoidance.py
  rocker_bogie_rover/cmd_mux.py
  rocker_bogie_rover/tcp_arduino_bridge.py
  DESTINATION lib/${PROJECT_NAME}
)

install(DIRECTORY
  config
  launch
  DESTINATION share/${PROJECT_NAME}
)

ament_package()
