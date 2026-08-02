FROM ubuntu:22.04

ARG DEBIAN_FRONTEND=noninteractive

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
       ca-certificates \
       curl \
       git \
       gnupg \
       lsb-release \
    && curl -fsSL https://packages.osrfoundation.org/gazebo.gpg \
       -o /usr/share/keyrings/pkgs-osrf-archive-keyring.gpg \
    && echo "deb [arch=$(dpkg --print-architecture) signed-by=/usr/share/keyrings/pkgs-osrf-archive-keyring.gpg] https://packages.osrfoundation.org/gazebo/ubuntu-stable jammy main" \
       > /etc/apt/sources.list.d/gazebo-stable.list \
    && apt-get update \
    && apt-get install -y --no-install-recommends gz-harmonic \
    && rm -rf /var/lib/apt/lists/*

# ROS 2 Humble + Gazebo Harmonic 비기본 조합. ros_gzharmonic 패키지는 OSRF
# 저장소에서 제공되며, gz_ros2_control은 공식 지침대로 소스 빌드한다.
RUN curl -fsSL https://raw.githubusercontent.com/ros/rosdistro/master/ros.key \
       -o /usr/share/keyrings/ros-archive-keyring.gpg \
    && echo "deb [arch=$(dpkg --print-architecture) signed-by=/usr/share/keyrings/ros-archive-keyring.gpg] http://packages.ros.org/ros2/ubuntu jammy main" \
       > /etc/apt/sources.list.d/ros2.list \
    && apt-get update \
    && apt-get install -y --no-install-recommends \
       python3-colcon-common-extensions \
       python3-rosdep \
       ros-humble-controller-manager \
       ros-humble-geometry-msgs \
       ros-humble-joint-state-broadcaster \
       ros-humble-robot-state-publisher \
       ros-humble-ros-base \
       ros-humble-ros-gzharmonic \
       ros-humble-ros-gzharmonic-bridge \
       ros-humble-ros2-controllers \
       ros-humble-xacro \
    && rm -rf /var/lib/apt/lists/*

RUN apt-get update \
    && apt-get install -y --no-install-recommends build-essential cmake \
    && rm -rf /var/lib/apt/lists/*

RUN mkdir -p /opt/gz_ros2_control_ws/src \
    && git clone --depth 1 --branch humble \
       https://github.com/ros-controls/gz_ros2_control.git \
       /opt/gz_ros2_control_ws/src/gz_ros2_control \
    && rosdep init \
    && rosdep update --rosdistro humble \
    && . /opt/ros/humble/setup.sh \
    && cd /opt/gz_ros2_control_ws \
    && GZ_VERSION=harmonic rosdep install \
       --from-paths src/gz_ros2_control/gz_ros2_control \
       --ignore-src --rosdistro humble -r -y \
       --skip-keys="gz-plugin2 gz-sim8 ros_gz_bridge ros_gz_sim" \
    && GZ_VERSION=harmonic colcon build --merge-install \
       --packages-select gz_ros2_control \
       --cmake-args -DBUILD_TESTING=OFF

COPY docker/harmonic/smoke-test.sh /usr/local/bin/mobility-harmonic-smoke-test
COPY docker/harmonic/mobility-test.sh /usr/local/bin/mobility-harmonic-model-test
COPY docker/harmonic/mobility-command-sequence.py /usr/local/bin/mobility-harmonic-command-sequence
COPY docker/harmonic/gui-launch.sh /usr/local/bin/mobility-harmonic-gui
COPY docker/harmonic/ros-gui-launch.sh /usr/local/bin/mobility-harmonic-ros-gui
COPY docker/harmonic/keyboard-teleop.py /usr/local/bin/mobility-harmonic-keyboard-teleop

ENTRYPOINT ["/usr/local/bin/mobility-harmonic-smoke-test"]
