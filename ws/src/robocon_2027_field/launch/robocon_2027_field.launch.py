"""Launch the ABU Robocon 2027 game field in Gazebo Harmonic."""

import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import (
    DeclareLaunchArgument,
    ExecuteProcess,
    LogInfo,
    SetEnvironmentVariable,
    TimerAction,
)
from launch.conditions import IfCondition, UnlessCondition
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    pkg_share = get_package_share_directory("robocon_2027_field")
    world_path = os.path.join(pkg_share, "world", "robocon_2027_field.sdf")
    model_path = os.path.join(pkg_share, "models")
    existing_resource_path = os.environ.get("GZ_SIM_RESOURCE_PATH", "")
    resource_path = model_path
    if existing_resource_path:
        resource_path = resource_path + os.pathsep + existing_resource_path

    gui_arg = DeclareLaunchArgument(
        "gui", default_value="true", description="Start the Gazebo GUI"
    )
    world_arg = DeclareLaunchArgument(
        "world", default_value="robocon_2027_field", description="Gazebo world name"
    )
    spawn_delay_arg = DeclareLaunchArgument(
        "spawn_delay",
        default_value="2.0",
        description="Seconds to wait before spawning dynamic objects",
    )

    set_resource_path = SetEnvironmentVariable(
        name="GZ_SIM_RESOURCE_PATH", value=resource_path
    )

    # The GUI process starts both server and GUI.  gui:=false starts only the
    # server, which is what CI and headless checks use.
    gz_sim_gui = ExecuteProcess(
        cmd=["gz", "sim", "-r", "-v", "4", world_path],
        output="screen",
        condition=IfCondition(LaunchConfiguration("gui")),
    )
    gz_sim_headless = ExecuteProcess(
        cmd=["gz", "sim", "-s", "-r", "-v", "4", world_path],
        output="screen",
        condition=UnlessCondition(LaunchConfiguration("gui")),
    )

    clock_bridge = Node(
        package="ros_gz_bridge",
        executable="parameter_bridge",
        name="clock_bridge",
        arguments=[
            "/clock@rosgraph_msgs/msg/Clock[gz.msgs.Clock",
            [
                "/world/",
                LaunchConfiguration("world"),
                "/create@ros_gz_interfaces/srv/SpawnEntity",
            ],
        ],
        output="screen",
    )

    spawn_objects = Node(
        package="robocon_2027_field",
        executable="spawn_game_objects.py",
        name="spawn_game_objects",
        parameters=[
            {"world": LaunchConfiguration("world")},
            {"spawn_delay": LaunchConfiguration("spawn_delay")},
        ],
        output="screen",
    )

    delayed_spawn = TimerAction(period=3.0, actions=[spawn_objects])

    return LaunchDescription(
        [
            gui_arg,
            world_arg,
            spawn_delay_arg,
            set_resource_path,
            LogInfo(msg=["Loading world: ", world_path]),
            gz_sim_gui,
            gz_sim_headless,
            clock_bridge,
            delayed_spawn,
        ]
    )
