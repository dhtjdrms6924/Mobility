#!/usr/bin/env bash
set -euo pipefail

repo_root="${1:-/workspace}"
mkdir -p /harmonic_ws/build /harmonic_ws/install /harmonic_ws/log "${XDG_RUNTIME_DIR:-/tmp/runtime-root}"
chmod 700 "${XDG_RUNTIME_DIR:-/tmp/runtime-root}"

set +u
source /opt/ros/humble/setup.bash
source /opt/gz_ros2_control_ws/install/setup.bash
set -u

colcon --log-base /harmonic_ws/log build \
  --base-paths "${repo_root}/src" \
  --build-base /harmonic_ws/build \
  --install-base /harmonic_ws/install \
  --packages-select URDF_description

set +u
source /harmonic_ws/install/setup.bash
set -u
export MOBILITY_GAZEBO_VERSION=harmonic
exec ros2 launch URDF_description gazebo.launch.py
