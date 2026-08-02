# Mobility

ROS 2와 Gazebo를 이용한 가변형 모빌리티 시뮬레이션입니다. 평상시에는 바퀴로
주행하고, 다리를 접은 뒤 궤도(트랙) 모드로 전환해 주행할 수 있습니다.

## 개발 환경

- Ubuntu 22.04
- ROS 2 Humble
- Gazebo Fortress (`ros_gz`)
- `ros2_control`, `gz_ros2_control`

아래 명령은 ROS 2 Humble이 이미 설치된 Ubuntu 22.04 환경을 기준으로 합니다.

## 설치

```bash
sudo apt update
sudo apt install \
  python3-colcon-common-extensions \
  python3-rosdep \
  ros-humble-ros-gz \
  ros-humble-gz-ros2-control \
  ros-humble-ros2-control \
  ros-humble-ros2-controllers \
  ros-humble-xacro \
  ros-humble-rviz2 \
  ros-humble-joint-state-publisher-gui
```

저장소를 받은 뒤 프로젝트 최상위 디렉터리(`Mobility`)에서 의존성을 확인하고
빌드합니다.

```bash
cd Mobility
source /opt/ros/humble/setup.bash

# rosdep을 처음 사용하는 PC에서만 필요
sudo rosdep init
rosdep update

rosdep install --from-paths src --ignore-src -r -y
colcon build --symlink-install
source install/setup.bash
```

`sudo rosdep init`에서 이미 초기화되었다는 메시지가 나오면 해당 단계는 건너뛰면
됩니다. 새 터미널을 열 때마다 다음 두 줄을 다시 실행해야 합니다.

```bash
source /opt/ros/humble/setup.bash
source <Mobility 경로>/install/setup.bash
```

## Gazebo 시뮬레이션 실행

터미널 1에서 Gazebo와 로봇을 실행합니다.

```bash
cd Mobility
source /opt/ros/humble/setup.bash
source install/setup.bash
ros2 launch URDF_description gazebo.launch.py
```

### Gazebo Harmonic 임시 트랙 기본 시험

Fortress에서 공식 TrackController 예제도 추진되지 않는 환경 문제가 확인되어,
트랙 접촉 물리와 향후 계단 시험은 Docker의 Gazebo Harmonic에서 검증합니다.

```bash
./docker/harmonic/build.sh
./docker/harmonic/run-smoke-test.sh
./docker/harmonic/run-mobility-test.sh
```

마지막 명령은 Mobility 임시 띠 트랙의 직진, 후진, 좌회전, 우회전을 각각 독립된
시뮬레이션에서 자동 판정합니다. 특정 동작만 다시 시험하려면 다음처럼 실행합니다.

```bash
./docker/harmonic/run-mobility-test.sh left_turn
```

세부 구조와 수동 명령은
`docs/reference/2026-08-02-harmonic-docker-track-simulation.md`를 참고하세요.

GUI에서 직접 조작하려면 터미널 1에서 다음을 실행합니다. 실행 스크립트는 호스트의
`/dev/dri`와 video/render 그룹을 컨테이너에 전달해 Intel GPU 가속을 사용합니다.

```bash
xhost +si:localuser:root
./docker/harmonic/run-gui.sh
```

터미널 2에서는 키보드 조작기를 실행합니다.

```bash
./docker/harmonic/run-keyboard-teleop.sh
```

위 두 명령은 트랙 물리만 빠르게 확인하는 단독 시험입니다. `f` 모드 전환을 포함한
기존 `drive_controller` 통합 시험은 다음 명령을 사용합니다.

터미널 1:

```bash
xhost +si:localuser:root
./docker/harmonic/run-integrated-gui.sh
```

터미널 2 (`Configured and activated` 로그가 모두 나온 뒤):

```bash
./docker/harmonic/run-integrated-teleop.sh
```

통합 시험은 바퀴 모드로 시작합니다. `f`로 트랙 모드에 진입하면
`diff_drive_controller`가 비활성화되므로 바퀴는 구동 명령을 받지 않습니다.
이때 보이는 바퀴 회전은 지면 및 주변 형상 접촉에 따른 수동 회전이고, 실제 추진은
ROS `/track_cmd_vel`이 Harmonic `/model/URDF/cmd_vel`로 브리지되어 임시 띠 트랙의
표면 속도를 만드는 방식입니다.

종료 후에는 X11 권한을 복원합니다.

```bash
xhost -si:localuser:root
```

로봇은 Gazebo 시작 약 5초 후 생성되고, 각 제어기는 약 8~10초 후 활성화됩니다.
터미널에 `Configured and activated` 메시지가 표시될 때까지 기다린 뒤 조작 노드를
실행하세요.

터미널 2에서 통합 주행 컨트롤러를 실행합니다.

```bash
cd Mobility
source /opt/ros/humble/setup.bash
source install/setup.bash
ros2 run URDF_description drive_controller
```

키를 누르면 해당 속도로 계속 주행하며, `k`를 눌러야 정지합니다.

| 키 | 동작 |
|---|---|
| `i` | 전진 |
| `,` | 후진 |
| `j` | 좌회전 |
| `l` | 우회전 |
| `k` | 정지 |
| `f` | 바퀴 모드 ↔ 궤도 모드 전환 |
| `q` 또는 `Ctrl+C` | 컨트롤러 종료 |

초기 상태는 바퀴 모드입니다. `f`를 누르면 다리가 약 120도 접힌 뒤 궤도 모드로
전환됩니다. 다시 `f`를 누르면 궤도를 정지하고 다리를 펴 바퀴 모드로 복귀합니다.

> 키보드 노드는 터미널의 표준 입력을 직접 읽으므로 반드시 별도 터미널에서
> 실행하고, 해당 터미널에 입력 포커스를 둔 상태로 조작해야 합니다.

## URDF만 RViz에서 확인

Gazebo 없이 로봇 모델과 관절 움직임만 확인할 때 사용합니다.

```bash
cd Mobility
source /opt/ros/humble/setup.bash
source install/setup.bash
ros2 launch URDF_description display.launch.py
```

`joint_state_publisher_gui` 없이 실행하려면 다음과 같이 지정합니다.

```bash
ros2 launch URDF_description display.launch.py gui:=False
```

## 보조 컨트롤러

통합 주행에는 `drive_controller` 사용을 권장합니다. 아래 노드는 기능을 따로
시험할 때 사용할 수 있습니다.

### 다리 자세만 조작

Gazebo가 실행 중인 다른 터미널에서:

```bash
ros2 run URDF_description leg_pose_teleop
```

| 키 | 동작 |
|---|---|
| `f` | 서기 ↔ 접기 |
| `s` | 강제로 다리 펴기 |
| `d` | 강제로 다리 접기 |
| `q` | 종료 |

### 궤도 모드만 조작

```bash
ros2 run URDF_description track_mode_controller
```

`f`로 궤도 모드에 들어간 뒤 `i`, `,`, `j`, `l`, `k`로 조작합니다. 이 노드는
바퀴 모드 주행 명령을 보내지 않습니다. 동일한 제어기를 사용하는 조작 노드를
동시에 실행하지 마세요.

## 상태 확인 및 문제 해결

### 컨트롤러가 준비되었는지 확인

```bash
ros2 control list_controllers
```

정상 실행 시 다음 제어기가 `active` 상태여야 합니다.

- `joint_state_broadcaster`
- `diff_drive_controller`
- `leg_position_controller`
- `track_position_controller`

`leg_velocity_controller`와 `track_velocity_controller`는 바퀴 모드에서
`inactive`가 정상이며, 궤도 모드로 전환하면 활성 상태가 서로 바뀝니다.

Gazebo 트랙 플러그인은 controller manager 목록에 나타나지 않습니다. 다음 명령으로
별도 확인합니다.

```bash
gz topic -l | grep -E 'cmd_vel|track_cmd_vel'
```

정상 로드 시 적어도 다음 토픽이 존재합니다.

```text
/model/URDF/cmd_vel
/model/URDF/link/left_track_physics_link/track_cmd_vel
/model/URDF/link/right_track_physics_link/track_cmd_vel
```

ROS bridge는 `/track_cmd_vel`을 `/model/URDF/cmd_vel`에 전달합니다.

### `Package 'URDF_description' not found`

프로젝트를 빌드한 뒤 현재 터미널에서 환경을 다시 불러옵니다.

```bash
source /opt/ros/humble/setup.bash
source install/setup.bash
```

### `package 'ros_gz_sim' not found` 또는 Gazebo 플러그인 오류

Gazebo 연동 패키지를 설치하고 다시 실행합니다.

```bash
sudo apt install ros-humble-ros-gz ros-humble-gz-ros2-control
```

### 모드 전환 시 `switch_controller 서비스를 찾을 수 없습니다`

Gazebo 실행 직후 조작 노드를 너무 빨리 실행했거나 `gz_ros2_control`이 로드되지
않은 상태입니다. Gazebo 터미널의 오류를 확인하고, 10초 이상 기다린 뒤
`ros2 control list_controllers`로 제어기 상태를 확인하세요.

## 프로젝트 구조

```text
src/URDF_description/
├── launch/        # Gazebo/RViz 실행 파일
├── urdf/          # 로봇 xacro, Gazebo 및 ros2_control 설정
├── meshes/        # 로봇 3D 메시
├── config/        # 제어기, RViz, ROS-Gazebo 브리지 설정
└── URDF_description/
    ├── drive_controller.py
    ├── leg_pose_teleop.py
    └── track_mode_controller.py
```

## 개발 시 검증

```bash
colcon build --symlink-install
source install/setup.bash
xacro src/URDF_description/urdf/URDF.xacro > /tmp/mobility.urdf
check_urdf /tmp/mobility.urdf
colcon test --packages-select URDF_description
colcon test-result --verbose
```

현재 URDF 파싱과 패키지 빌드는 정상입니다. 기본 린트 테스트는 기존 소스의
저작권 문구 누락 및 Python 스타일 문제로 일부 실패할 수 있습니다.
