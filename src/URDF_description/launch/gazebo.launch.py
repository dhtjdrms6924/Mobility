import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription, TimerAction
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch_ros.actions import Node
import xacro
from os.path import join

def generate_launch_description():

    pkg_ros_gz_sim = get_package_share_directory('ros_gz_sim')
    pkg_ros_gz_rbot = get_package_share_directory('URDF_description')


    robot_description_file = os.path.join(pkg_ros_gz_rbot, 'urdf', 'URDF.xacro')
    ros_gz_bridge_config = os.path.join(pkg_ros_gz_rbot, 'config', 'ros_gz_bridge_gazebo.yaml')

    robot_description_config = xacro.process_file(
        robot_description_file,
        mappings={
            'gazebo_version': os.environ.get('MOBILITY_GAZEBO_VERSION', 'fortress'),
            'use_ros2_control': 'true',
        },
    )
    robot_description = {'robot_description': robot_description_config.toxml()}


    robot_state_publisher = Node(
        package='robot_state_publisher',
        executable='robot_state_publisher',
        name='robot_state_publisher',
        output='screen',
        parameters=[robot_description],
    )


    gazebo = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(join(pkg_ros_gz_sim, "launch", "gz_sim.launch.py")),
        launch_arguments={
            "gz_args": os.environ.get('MOBILITY_GZ_ARGS', '-r -v 4 empty.sdf')
        }.items()
    )

    spawn_robot = TimerAction(
        period=5.0,
        actions=[Node(
            package='ros_gz_sim',
            executable='create',
            arguments=[
                "-topic", "/robot_description",
                "-name", "URDF",
                "-allow_renaming", "false",  # prevents "_1" duplicate
                "-x", "0.0",
                "-y", "0.0",
                "-z", "0.32",
                "-Y", "0.0"
            ],
            output='screen'
        )]
    )

    ros_gz_bridge = Node(
        package='ros_gz_bridge',
        executable='parameter_bridge',
        parameters=[{'config_file': ros_gz_bridge_config}],
        output='screen'
    )

    # --- 여기부터 추가된 부분 ---
    # controller_manager 서비스는 gz_ros2_control 플러그인이 로드된 뒤 (즉 로봇이
    # 스폰된 뒤) 생겨나므로, spawn_robot(5초)보다 늦게 뜨도록 딜레이를 더 줌
    joint_state_broadcaster_spawner = TimerAction(
        period=8.0,
        actions=[Node(
            package='controller_manager',
            executable='spawner',
            arguments=['joint_state_broadcaster'],
            output='screen',
        )]
    )

    diff_drive_spawner = TimerAction(
        period=9.0,
        actions=[Node(
            package='controller_manager',
            executable='spawner',
            arguments=['diff_drive_controller'],
            output='screen',
        )]
    )

    leg_position_spawner = TimerAction(
        period=10.0,
        actions=[Node(
            package='controller_manager',
            executable='spawner',
            arguments=['leg_position_controller'],
            output='screen',
        )]
    )

    track_position_spawner = TimerAction(
    period=10.0,
    actions=[Node(
        package='controller_manager',
        executable='spawner',
        arguments=['track_position_controller'],   # --inactive 제거, active로 복구
        output='screen',
        )]
    )

    track_velocity_spawner = TimerAction(
    period=10.0,
    actions=[Node(
        package='controller_manager',
        executable='spawner',
        arguments=['track_velocity_controller', '--inactive'],   # 이쪽에 --inactive
        output='screen',
        )]
    )

    leg_velocity_spawner = TimerAction(
    period=10.0,
    actions=[Node(
        package='controller_manager',
        executable='spawner',
        arguments=['leg_velocity_controller', '--inactive'],
        output='screen',
        )]
    )
    # --- 추가된 부분 끝 ---

    return LaunchDescription([
        gazebo,
        spawn_robot,
        ros_gz_bridge,
        robot_state_publisher,
        joint_state_broadcaster_spawner,
        diff_drive_spawner,
        leg_position_spawner,
        track_position_spawner,
        track_velocity_spawner,
        leg_velocity_spawner,
    ])
