from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare


def generate_launch_description():
    config = PathJoinSubstitution([
        FindPackageShare("rocker_bogie_rover"),
        "config",
        "rover.yaml",
    ])

    pi_host = LaunchConfiguration("pi_host")
    pi_port = LaunchConfiguration("pi_port")
    mode = LaunchConfiguration("mode")

    return LaunchDescription([
        DeclareLaunchArgument("pi_host", default_value="192.168.1.50"),
        DeclareLaunchArgument("pi_port", default_value="8766"),
        DeclareLaunchArgument("mode", default_value="manual"),
        Node(
            package="rocker_bogie_rover",
            executable="tcp_arduino_bridge.py",
            name="tcp_arduino_bridge",
            output="screen",
            parameters=[config, {"pi_host": pi_host, "pi_port": pi_port}],
        ),
        Node(
            package="rocker_bogie_rover",
            executable="cmd_mux.py",
            name="cmd_mux",
            output="screen",
            parameters=[config, {"default_mode": mode}],
        ),
        Node(
            package="rocker_bogie_rover",
            executable="autonomous_avoidance.py",
            name="autonomous_avoidance",
            output="screen",
            parameters=[config],
        ),
    ])
