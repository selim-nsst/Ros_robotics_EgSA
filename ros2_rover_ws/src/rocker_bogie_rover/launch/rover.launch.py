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

    port = LaunchConfiguration("port")
    mode = LaunchConfiguration("mode")

    return LaunchDescription([
        DeclareLaunchArgument("port", default_value="/dev/ttyACM0"),
        DeclareLaunchArgument("mode", default_value="manual"),
        Node(
            package="rocker_bogie_rover",
            executable="arduino_bridge.py",
            name="arduino_bridge",
            output="screen",
            parameters=[config, {"port": port}],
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
