#!/usr/bin/env bash
set -euo pipefail

exec docker exec -it mobility-gz-harmonic-integrated bash -lc \
  'source /opt/ros/humble/setup.bash && source /opt/gz_ros2_control_ws/install/setup.bash && source /harmonic_ws/install/setup.bash && ros2 run URDF_description drive_controller'
