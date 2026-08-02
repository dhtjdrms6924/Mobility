# Mobility Gazebo TrackController 적용 가이드

## 1. 문서 목적과 상태

이 문서는 현재 Mobility 모델에 Gazebo Sim의 `TrackController`와
`TrackedVehicle`을 적용하여 무한궤도 추진을 근사하는 구체적인 방법을 정리한다.

기준 모델:

```text
src/URDF_description/urdf/URDF.xacro
```

함께 읽을 문서:

- `docs/reference/2026-08-01-urdf-xacro-structure-guide.md`
- `docs/reference/2026-07-31-205609-infinite-track-gazebo-adams-simulation-guide.md`
- `docs/reference/2026-07-31-205609-infinite-track-gazebo-adams-detailed-guide.md`

이 문서는 **적용 설계와 작업 순서**다. 2026-08-01 기준으로 좌우 physics link,
TrackController, TrackedVehicle, ROS bridge 및 `drive_controller` 명령 경로까지 1차
적용했다. Xacro/URDF/SDF 변환과 Fortress plugin load를 확인했으며, 실제 주행에
필요한 치수, 접촉 위치, 회전 부호 및 마찰 계수는 계속 검증해야 한다.

## 2. 목표 구조

현재 로봇의 네 모서리 기구는 다음 구조다.

```text
base_link
└── ring
    └── carrier
        └── wheel
```

현재 `track_velocity_controller`는 이름과 달리 실제 체인 표면을 움직이는 Gazebo
플러그인이 아니다. 네 ring joint에 각속도를 명령하는 ROS 2 controller다. ring
mesh를 회전시킬 수는 있지만, 연속된 트랙 접촉면이 없으므로 이 동작만으로는
무한궤도 추진력이 만들어지지 않는다.

권장 구조는 실제 추진과 기구 표현을 분리하는 것이다.

```text
                           ┌─ ring joint 회전: 기구/시각 표현
drive_controller ──────────┤
                           └─ Twist 명령: 실제 트랙 추진
                                      │
                                      ▼
                               TrackedVehicle
                                 ├─ left velocity
                                 └─ right velocity
                                      │
                                      ▼
                              TrackController 2개
                                      │
                                      ▼
                        좌우 track physics collision
                                      │
                                      ▼
                                    지면
```

URDF 트리에는 다음 두 link를 추가한다.

```text
base_link
├── 기존 ring-carrier-wheel 체인 4개
├── left_track_physics_joint [fixed]
│   └── left_track_physics_link
└── right_track_physics_joint [fixed]
    └── right_track_physics_link
```

트랙 link 자체는 차체에 고정되어 있다. `TrackController`가 트랙 collision과 지면의
접촉점에 표면 속도를 적용하여 벨트가 움직이는 것과 유사한 추진력을 만든다.

## 3. 파일별 적용 범위

현재 패키지 구조를 유지하면서 다음처럼 나눈다.

| 파일 | 적용 내용 |
|---|---|
| `urdf/URDF.xacro` | 좌우 track physics link와 fixed joint |
| `urdf/URDF.gazebo` | 트랙 마찰, TrackController 2개, TrackedVehicle 1개 |
| `urdf/URDF.ros2control` | 원칙적으로 변경 없음 |
| `config/controllers.yaml` | 원칙적으로 기존 ring/carrier controller 유지 |
| `config/ros_gz_bridge_gazebo.yaml` | ROS Twist를 Gazebo Transport 명령 토픽으로 bridge |
| `URDF_description/drive_controller.py` | 트랙 모드에서 ring 명령과 물리 트랙 Twist를 함께 발행 |
| `launch/gazebo.launch.py` | 기존 bridge config를 사용하므로 초기에는 변경 불필요 |

`URDF.xacro`가 최상위 진입점인 것은 맞지만 Gazebo 플러그인까지 한 파일에 모두
작성하지 않는다. 현재 include 구조를 활용해야 모델 형상, Gazebo 설정 및
ros2_control 설정의 역할이 분명하게 유지된다.

## 4. 사전 확인

### 4.1 모델 기하

현재 URDF에서 확인되는 주요 값은 다음과 같다.

```text
front ring X: -0.60209 m
rear ring X:   0.00331 m
front-rear ring 축간 거리: 0.60540 m

left ring Z:   0.026 m
right ring Z: -0.426 m
left-right ring 축간 거리: 0.452 m

네 ring 축의 중심:
X = -0.29939 m
Z = -0.20000 m
```

또한 `base_link`는 `base_footprint`에 대해 X축으로 약 90도 회전되어 있다. 현재
`base_link` 기준으로는 X가 전후, Y가 높이, Z가 좌우 방향으로 사용된다. 코드의
front 방향은 X 음의 방향이다.

트랙 origin을 차체 기준 `(0, 0, ±값)`으로 바로 놓으면 기하 중심에서 벗어날 수
있다. 초기 X 중심은 `-0.29939 m`, 좌우 Z 중심은 실제 wheel과 track 폭을 측정해
정하는 것이 적절하다.

### 4.2 플러그인 설치 여부

현재 Ubuntu 22.04 / Gazebo Fortress 설치에서 다음 라이브러리의 존재를 확인할 수
있다.

```text
libignition-gazebo6-track-controller-system.so
libignition-gazebo6-tracked-vehicle-system.so
```

다른 PC에서 실행할 경우 다음과 같이 다시 확인한다.

```bash
find /usr/lib/x86_64-linux-gnu/ign-gazebo-6/plugins \
  -maxdepth 1 -type f | grep -E 'track-controller|tracked-vehicle'
```

## 5. 1단계: `URDF.xacro`에 track physics link 추가

초기 검증에서는 실제 체인 STL 대신 중앙 box와 앞뒤 cylinder를 합친 캡슐 형상을
사용한다. 캡슐의 두 원 중심은 같은 측면의 front/rear ring 축과 일치한다. 상세
mesh는 추후 visual로 추가할 수 있지만 collision은 단순 형상을 유지한다.

다음 구조를 `URDF.xacro`의 마지막 `</robot>` 앞에 추가하는 방식으로 시작할 수
있다.

```xml
<!-- Gazebo 접촉과 추진을 담당하는 왼쪽 단순 트랙 -->
<link name="left_track_physics_link">
  <inertial>
    <origin xyz="0 0 0" rpy="0 0 0"/>
    <mass value="1.0"/>
    <inertia
      ixx="0.002"
      iyy="0.030"
      izz="0.030"
      ixy="0"
      ixz="0"
      iyz="0"/>
  </inertial>

  <visual>
    <geometry>
      <!-- base_link 좌표: 길이 X, 높이 Y, 폭 Z -->
      <box size="0.6054 0.20 0.07"/>
    </geometry>
    <material name="track_black">
      <color rgba="0.08 0.08 0.08 1"/>
    </material>
  </visual>

  <collision>
    <geometry>
      <box size="0.6054 0.20 0.07"/>
    </geometry>
  </collision>
</link>

<joint name="left_track_physics_joint" type="fixed">
  <!-- 예시 초기값: 반드시 RViz/Gazebo에서 조정 -->
  <origin xyz="-0.29939 0.019776 0.066" rpy="0 0 0"/>
  <parent link="base_link"/>
  <child link="left_track_physics_link"/>
</joint>

<!-- Gazebo 접촉과 추진을 담당하는 오른쪽 단순 트랙 -->
<link name="right_track_physics_link">
  <inertial>
    <origin xyz="0 0 0" rpy="0 0 0"/>
    <mass value="1.0"/>
    <inertia
      ixx="0.002"
      iyy="0.030"
      izz="0.030"
      ixy="0"
      ixz="0"
      iyz="0"/>
  </inertial>

  <visual>
    <geometry>
      <box size="0.6054 0.20 0.07"/>
    </geometry>
    <material name="track_black">
      <color rgba="0.08 0.08 0.08 1"/>
    </material>
  </visual>

  <collision>
    <geometry>
      <box size="0.6054 0.20 0.07"/>
    </geometry>
  </collision>
</link>

<joint name="right_track_physics_joint" type="fixed">
  <!-- 예시 초기값: 반드시 RViz/Gazebo에서 조정 -->
  <origin xyz="-0.29939 0.019776 -0.466" rpy="0 0 0"/>
  <parent link="base_link"/>
  <child link="right_track_physics_link"/>
</joint>
```

### 5.1 예제 치수의 의미

| 값 | 의미 | 상태 |
|---|---|---|
| center distance `0.6054 m` | front/rear ring 축간 거리 | URDF 계산값 |
| outer height `0.20 m` | ring 외경 0.18 m보다 0.02 m 큰 임시 외형 | STL 측정 기반 초기값 |
| width `0.07 m` | ring 폭 0.06 m보다 0.01 m 넓은 임시 폭 | STL 측정 기반 초기값 |
| center X `-0.29939 m` | front/rear ring 축의 중간 | URDF 계산값 |
| center Y `0.019776 m` | 네 ring 회전축의 높이 | URDF 계산값 |
| center Z `0.066/-0.466 m` | 좌우 ring STL 폭의 중심 | STL 측정값 |

실제 구현은 위 중앙 box에 반지름 `0.10 m`, 길이 `0.07 m` cylinder 두 개를
`X=±0.3027 m`에 추가한다. 이로써 cylinder 중심이 front/rear ring 축과 일치한다.

### 5.2 첫 검증

```bash
source install/setup.bash
xacro src/URDF_description/urdf/URDF.xacro > /tmp/mobility.urdf
check_urdf /tmp/mobility.urdf
ros2 launch URDF_description display.launch.py
```

RViz에서 다음을 확인한다.

- 좌우 box가 의도한 쪽에 있는가
- box 길이가 front/rear wheel 영역을 덮는가
- box가 wheel hub 또는 차체를 관통하지 않는가
- box 하부가 예상 지면 위치에 있는가

## 6. 2단계: `URDF.gazebo`에 트랙 설정 추가

### 6.1 Gazebo contact 설정

좌우 트랙의 마찰과 self-collision 설정을 추가한다.

```xml
<gazebo reference="left_track_physics_link">
  <material>Gazebo/Black</material>
  <mu1>1.0</mu1>
  <mu2>0.5</mu2>
  <self_collide>false</self_collide>
  <gravity>true</gravity>
</gazebo>

<gazebo reference="right_track_physics_link">
  <material>Gazebo/Black</material>
  <mu1>1.0</mu1>
  <mu2>0.5</mu2>
  <self_collide>false</self_collide>
  <gravity>true</gravity>
</gazebo>
```

`mu1`과 `mu2`는 최종값이 아니다. 직진 미끄러짐, 제자리 회전 저항 및 수치 안정성을
관찰하면서 조정한다.

현재 track link 좌표에서 X는 진행 방향, Z는 폭 방향이다. ODE의 `fdir1`은 폭
방향인 `0 0 1`로 설정해 큰 `mu2`가 진행 방향에 적용되게 한다. `fdir1`을
`1 0 0`으로 두면 TrackController가 명령을 받아도 실제 contact propulsion이
발생하지 않는 것을 world pose 비교로 확인했다.

### 6.2 TrackController 2개

각 track link에는 별도의 TrackController가 필요하다.

```xml
<gazebo>
  <plugin
    filename="libignition-gazebo6-track-controller-system.so"
    name="gz::sim::systems::TrackController">
    <link>left_track_physics_link</link>
    <min_velocity>-1.0</min_velocity>
    <max_velocity>1.0</max_velocity>
  </plugin>

  <plugin
    filename="libignition-gazebo6-track-controller-system.so"
    name="gz::sim::systems::TrackController">
    <link>right_track_physics_link</link>
    <min_velocity>-1.0</min_velocity>
    <max_velocity>1.0</max_velocity>
  </plugin>
</gazebo>
```

TrackController의 기본 속도 토픽은 다음 형식을 사용한다.

```text
/model/<model_name>/link/<link_name>/track_cmd_vel
```

현재 spawn model 이름이 `URDF`이므로 예상 토픽은 다음과 같다.

```text
/model/URDF/link/left_track_physics_link/track_cmd_vel
/model/URDF/link/right_track_physics_link/track_cmd_vel
```

실제 토픽은 Gazebo 실행 후 반드시 확인한다.

```bash
gz topic -l | grep track_cmd
```

### 6.3 TrackedVehicle 1개

TrackedVehicle은 Twist 명령을 좌우 트랙 선속도로 변환한다. 각 트랙에
TrackController가 먼저 구성되어 있어야 한다.

```xml
<gazebo>
  <plugin
    filename="libignition-gazebo6-tracked-vehicle-system.so"
    name="gz::sim::systems::TrackedVehicle">

    <left_track>
      <link>left_track_physics_link</link>
    </left_track>

    <right_track>
      <link>right_track_physics_link</link>
    </right_track>

    <!-- 초기값: 실제 track 중심 간격을 측정하여 확정 -->
    <tracks_separation>0.532</tracks_separation>
    <steering_efficiency>0.5</steering_efficiency>

    <linear_velocity>
      <min_velocity>-0.6</min_velocity>
      <max_velocity>0.6</max_velocity>
    </linear_velocity>

    <debug>true</debug>
  </plugin>
</gazebo>
```

매개변수 의미:

| 항목 | 의미 |
|---|---|
| `left_track`, `right_track` | TrackController가 연결된 좌우 track link |
| `tracks_separation` | 좌우 track 중심 간 거리, m |
| `steering_efficiency` | 명령 회전과 실제 skid-steer 회전의 효율 보정 |
| `linear_velocity` | 차량 선속도 제한 |
| `debug` | 트랙 관련 디버그 출력/표시 활성화 |

현재 설치된 Gazebo Fortress 6.18 binary에서는 `<track_height>`와
`<tracks_height>`를 각각 시험했지만 둘 다 반영되지 않았고 odometry용 track
height 기본값 `0.2 m`가 사용되었다. 따라서 현재 구현에서는 해당 태그를 생략한다.
추후 Gazebo 버전을 변경할 때 그 버전의 API와 실행 로그를 기준으로 다시 설정한다.

`tracks_separation`은 좌우 track 중심 `0.066 m`와 `-0.466 m`의 차이인 `0.532 m`를
사용한다. wheel controller의 separation `0.612 m`와 혼동하지 않는다.

### 6.4 플러그인 로드 검증

Gazebo를 실행한다.

```bash
source install/setup.bash
ros2 launch URDF_description gazebo.launch.py
```

다른 터미널에서:

```bash
gz topic -l | grep -E 'cmd_vel|track_cmd|odom'
```

Gazebo 출력에서 다음 오류도 확인한다.

- shared library를 찾을 수 없음
- track link를 찾을 수 없음
- `tracks_separation` 누락
- physics collision을 찾을 수 없음

플러그인 filename은 설치 버전과 SDF 변환 방식에 따라 짧은 alias가 요구될 수도 있다.
현재 설치 파일명은 위의 `libignition-gazebo6-...so` 형식이지만, 로드 오류가 발생하면
설치된 Fortress 예제의 filename 형식과 Gazebo 로그를 기준으로 수정한다.

## 7. 3단계: TrackController 단독 추진 시험

TrackedVehicle과 ROS bridge를 연결하기 전에 각 트랙이 단독으로 추진력을 만드는지
확인하는 것이 원인 분리에 유리하다.

먼저 토픽 형식과 메시지 타입을 확인한다.

```bash
gz topic -l | grep track_cmd_vel
gz topic -i -t /model/URDF/link/left_track_physics_link/track_cmd_vel
```

일반적으로 track velocity 명령은 `gz.msgs.Double` 선속도다. 실제 조회 결과가 이를
확인한 경우 다음처럼 시험한다.

```bash
gz topic -t /model/URDF/link/left_track_physics_link/track_cmd_vel \
  -m gz.msgs.Double -p 'data: 0.2'

gz topic -t /model/URDF/link/right_track_physics_link/track_cmd_vel \
  -m gz.msgs.Double -p 'data: 0.2'
```

확인할 내용:

- 양쪽 `+0.2 m/s`에서 직진하는가
- 한쪽만 명령하면 회전하는가
- `-0.2 m/s`에서 후진하는가
- 트랙이 지면에 닿고 있는가
- capsule collision이 기존 wheel collision에 걸려 움직임을 막지 않는가
- 좌우 중 한쪽 진행 방향이 반대라면 link orientation 또는 명령 부호가 잘못되지
  않았는가

토픽 타입을 확인하기 전에 예제 명령을 그대로 보내지 않는다.

## 8. 4단계: ROS 2 Twist bridge 추가

TrackedVehicle은 Gazebo Transport의 Twist 명령을 받는다. ROS 2
`geometry_msgs/msg/Twist`를 전달하려면 `ros_gz_bridge` 설정이 필요하다.

현재 `config/ros_gz_bridge_gazebo.yaml`에는 `/clock` bridge만 정의되어 있다. 먼저
TrackedVehicle이 생성한 Gazebo 명령 토픽을 확인한다.

```bash
gz topic -l | grep cmd_vel
```

예를 들어 실제 토픽이 `/model/URDF/cmd_vel`이면 다음 항목을 추가한다.

```yaml
- ros_topic_name: "/track_cmd_vel"
  gz_topic_name: "/model/URDF/cmd_vel"
  ros_type_name: "geometry_msgs/msg/Twist"
  gz_type_name: "gz.msgs.Twist"
  direction: ROS_TO_GZ
```

주의할 점:

- `gz_topic_name`은 예측값이 아니라 `gz topic -l`에서 확인한 실제 값을 사용한다.
- ROS 측 토픽을 `/cmd_vel` 대신 `/track_cmd_vel`로 분리하면 기존 wheel용
  `diff_drive_controller` 명령과 충돌하지 않는다.
- 현재 launch는 같은 YAML bridge config를 이미 읽으므로 YAML 항목 추가만으로
  bridge가 생성될 수 있다.

bridge 확인:

```bash
ros2 topic list | grep track_cmd_vel
ros2 topic info /track_cmd_vel
```

직진 시험:

```bash
ros2 topic pub --rate 10 /track_cmd_vel geometry_msgs/msg/Twist \
  "{linear: {x: 0.2}, angular: {z: 0.0}}"
```

제자리 회전 시험:

```bash
ros2 topic pub --rate 10 /track_cmd_vel geometry_msgs/msg/Twist \
  "{linear: {x: 0.0}, angular: {z: 0.5}}"
```

## 9. 5단계: `drive_controller.py` 통합

기본 통합 조작 노드는 프로젝트 기준에 따라 `drive_controller`를 사용한다.
`track_mode_controller`를 동시에 실행하면 같은 controller와 command topic을
경쟁하므로 함께 실행하지 않는다.

### 9.1 publisher 추가

`DriveController.__init__()`에 물리 트랙용 publisher를 추가한다.

```python
self.track_cmd_vel_pub = self.create_publisher(
    Twist, '/track_cmd_vel', 10
)
```

기존 publisher의 역할은 그대로 둔다.

```text
/track_velocity_controller/commands
    → ring joint 4개 회전

/track_cmd_vel
    → bridge → TrackedVehicle → 좌우 TrackController → 실제 추진
```

### 9.2 트랙 모드 명령

현재 `send_drive_command()`의 track mode 분기에서는 ring 속도 배열만 발행한다.
기존 ring 명령 뒤에 물리 트랙 Twist를 추가한다.

개념 예시:

```python
if self.is_track_mode:
    # 기존 ring joint 명령 생성 및 publish
    left_phys = (
        self.linear * TRACK_SPEED
        - self.angular * TRACK_SPEED * TURN_SCALE
    )
    right_phys = (
        self.linear * TRACK_SPEED
        + self.angular * TRACK_SPEED * TURN_SCALE
    )

    data = []
    for joint_name in RING_JOINTS:
        physical_speed = (
            left_phys if 'left' in joint_name else right_phys
        )
        data.append(physical_speed * RING_SIGN[joint_name])

    ring_msg = Float64MultiArray()
    ring_msg.data = data
    self.track_pub.publish(ring_msg)

    # 실제 TrackController 추진 명령
    track_twist = Twist()
    track_twist.linear.x = self.linear * TRACK_LINEAR_SPEED
    track_twist.angular.z = self.angular * TRACK_ANGULAR_SPEED
    self.track_cmd_vel_pub.publish(track_twist)
```

초기 상수 예시:

```python
TRACK_LINEAR_SPEED = 0.3   # m/s
TRACK_ANGULAR_SPEED = 0.6  # rad/s
```

### 9.3 단위를 분리해야 하는 이유

기존 `TRACK_SPEED = 3.0`은 ring joint의 각속도 `rad/s`다. TrackController가 다루는
트랙 표면 속도와 Twist의 선속도는 `m/s`다. 같은 숫자를 그대로 사용하면 안 된다.

ring을 트랙 이동과 시각적으로 동기화할 경우 다음 관계를 사용할 수 있다.

```text
ring 각속도 [rad/s]
= 트랙 선속도 [m/s] / 유효 sprocket 반지름 [m]
```

예를 들어:

```text
트랙 선속도 = 0.3 m/s
유효 반지름 = 0.075 m
ring 각속도 = 0.3 / 0.075 = 4.0 rad/s
```

유효 반지름은 wheel 반지름이 아니라 실제 체인이 물리는 sprocket pitch radius를
사용해야 한다.

### 9.4 정지와 모드 이탈

트랙 모드 이탈 전에는 두 경로에 모두 0을 보내야 한다.

```python
self.track_pub.publish(Float64MultiArray(data=[0.0] * 4))
self.track_cmd_vel_pub.publish(Twist())
```

노드 종료와 예외 처리에서도 마지막 Twist가 남지 않도록 0 명령을 발행한다. 기존
TrackController 또는 TrackedVehicle 자체의 timeout 동작도 확인해야 한다.

## 10. wheel mode와 track mode collision 충돌

track physics link를 `base_link`에 fixed joint로 추가하면 해당 collision은 wheel
mode에서도 항상 존재한다. ROS controller를 inactive로 바꿔도 collision이 사라지지
않는다.

예상 문제:

- wheel mode에서 고정된 track capsule이 지면에 닿아 wheel을 띄움
- wheel과 track collision이 서로 겹침
- track mode가 아닌데도 track capsule이 턱에 걸림
- self-collision 또는 접촉 진동 증가

초기 개발에서는 다음 전략을 권장한다.

### 10.1 1차 검증: track mode 전용

- track capsule이 지면에 닿는 자세로 로봇을 spawn
- 기존 wheel collision과 겹치면 임시로 트랙 위치 또는 wheel 접촉을 분리
- TrackController 추진과 조향만 먼저 검증

### 10.2 2차 검증: Xacro 모드 인자

예를 들어 모델 생성 시 track collision 포함 여부를 선택할 수 있다.

```xml
<xacro:arg name="enable_track_physics" default="false"/>

<xacro:if value="$(arg enable_track_physics)">
  <!-- left/right track physics links and joints -->
</xacro:if>
```

이 방법은 구조가 단순하지만 실행 중 즉시 collision을 전환할 수 없다. 다른 모드로
바꾸려면 모델을 다시 생성해야 한다.

### 10.3 최종 통합 선택지

- 실제 carrier 자세 변화에 따라 트랙 접촉면이 지면으로 이동하는 기구 모델
- Gazebo collision mask 또는 enable 상태를 바꾸는 사용자 정의 system plugin
- wheel 전용 모델과 track 전용 모델을 분리하여 respawn

최종 방식은 실제 모드 전환 기구를 Gazebo에서 어디까지 재현할 것인지 결정한 뒤
선택해야 한다.

## 11. 단계별 검증 절차

한 번에 모든 파일을 수정하면 추진 실패 원인을 찾기 어렵다. 다음 순서를 사용한다.

### 단계 A: URDF 형상만 추가

1. track physics link 2개와 fixed joint 2개 추가
2. Xacro 변환
3. `check_urdf`
4. RViz에서 위치와 크기 확인

성공 기준:

- URDF tree 정상
- 좌우 track capsule 위치가 의도와 일치
- capsule이 차체 중심 또는 반대쪽에 잘못 생성되지 않음

### 단계 B: TrackController만 추가

1. Gazebo 마찰 설정 추가
2. TrackController 2개 추가
3. Gazebo 실행
4. `gz topic -l`로 track command 토픽 확인
5. 좌우 `gz.msgs.Double` 직접 명령

성공 기준:

- 플러그인 로드 오류 없음
- 양쪽 같은 부호에서 직진
- 반대 부호에서 제자리 회전
- 지면 접촉이 안정적

### 단계 C: TrackedVehicle 추가

1. TrackedVehicle plugin 추가
2. `tracks_separation`, `steering_efficiency` 초기값 설정
3. Gazebo Transport Twist 토픽 확인
4. Gazebo 명령으로 직진/회전 시험

성공 기준:

- Twist 선속도가 양쪽 트랙 속도로 변환됨
- angular Z에 따라 좌우 속도 차이가 생김

### 단계 D: ROS bridge 추가

1. 실제 Gazebo Twist 토픽 이름 확인
2. bridge YAML에 ROS_TO_GZ 항목 추가
3. ROS `/track_cmd_vel` 수동 publish

성공 기준:

- ROS Twist로 Gazebo 트랙 주행 가능
- 기존 wheel controller 토픽과 충돌하지 않음

### 단계 E: drive controller 통합

1. 물리 트랙 Twist publisher 추가
2. 트랙 모드에서 ring과 Twist 동시 publish
3. 정지, 모드 이탈 및 종료 시 두 경로 모두 0 publish
4. `drive_controller` 단독 실행

성공 기준:

- `f`로 track mode 진입 후 키 주행 가능
- 실제 차체 추진과 ring 회전 방향 일치
- carrier 자세 보정 유지
- wheel mode 복귀 시 잔류 트랙 명령 없음

## 12. 빌드 및 정적 검증

변경 후 다음 명령을 실행한다.

```bash
colcon build --symlink-install
source install/setup.bash

xacro src/URDF_description/urdf/URDF.xacro > /tmp/mobility.urdf
check_urdf /tmp/mobility.urdf

colcon test --packages-select URDF_description
colcon test-result --verbose
```

Python을 수정한 경우 적어도 문법 검사와 패키지 테스트 결과를 확인한다. build,
install, log 결과물은 소스 또는 문서 변경에 포함하지 않는다.

## 13. Gazebo 실행 중 진단 명령

```bash
# Gazebo Transport 토픽
gz topic -l | grep -E 'cmd_vel|track_cmd|odom'

# 특정 토픽의 메시지 타입과 publisher/subscriber 정보
gz topic -i -t <실제_토픽>

# ROS bridge 결과
ros2 topic list | grep -E 'cmd_vel|track'
ros2 topic info /track_cmd_vel

# 기존 ros2_control 상태
ros2 control list_controllers

# 관절 상태
ros2 topic echo /joint_states
```

기대 controller 상태는 모드에 따라 다르다.

wheel mode:

```text
diff_drive_controller: active
leg_position_controller: active
track_position_controller: active
leg_velocity_controller: inactive
track_velocity_controller: inactive
```

track mode에서는 `drive_controller`가 carrier와 ring의 position/velocity controller를
전환한다. Gazebo TrackController는 ros2_control controller manager 목록에 나타나는
controller가 아니라 Gazebo system plugin이라는 점을 구분해야 한다.

## 14. 튜닝 순서

### 14.1 기하 위치

가장 먼저 조정한다.

- track collision이 지면과 충분히 접촉하는가
- 차체 또는 wheel과 겹치지 않는가
- 좌우 중심 간격이 대칭적인가
- front/rear 범위를 충분히 덮는가

### 14.2 명령 부호

- 양쪽 `+` 명령에서 직진하는가
- ROS `angular.z > 0`에서 의도한 좌회전을 하는가
- ring mesh가 트랙 진행 방향과 맞는가

### 14.3 속도

- TrackController 표면 선속도 제한
- TrackedVehicle 차량 선속도 제한
- `drive_controller`의 `TRACK_LINEAR_SPEED`
- ring 시각 동기화 각속도

### 14.4 접촉

- 트랙 종방향 마찰
- 횡방향 마찰
- steering efficiency
- physics step size와 solver 설정
- 상세 mesh collision과의 간섭

마찰을 무조건 크게 만드는 것은 해결책이 아니다. 지나치게 큰 마찰은 제자리 회전을
막거나 접촉 진동을 키울 수 있다.

## 15. 흔한 문제와 확인 순서

### 플러그인이 로드되지 않음

1. 설치 library 존재 확인
2. filename 확인
3. `name="gz::sim::systems::..."` 확인
4. Gazebo 로그에서 실제 load 오류 확인

### track 토픽이 없음

1. model spawn 성공 여부 확인
2. track link 이름 오타 확인
3. plugin XML이 최종 URDF/SDF에 남았는지 확인
4. `gz topic -l` 전체 목록 확인

### 명령은 들어가지만 움직이지 않음

1. collision이 지면에 닿는지 확인
2. track link에 collision이 있는지 확인
3. 명령 메시지 타입과 단위 확인
4. 기존 wheel 또는 base collision이 지면에 걸려 있는지 확인
5. 로봇이 static model로 생성되지 않았는지 확인

### 직진 명령에서 회전함

1. 좌우 link 이름과 실제 위치 확인
2. 좌우 TrackController 명령 부호 확인
3. track orientation 확인
4. 좌우 collision과 마찰이 대칭인지 확인

### 제자리 회전이 잘 안 됨

1. `tracks_separation` 확인
2. `steering_efficiency` 조정
3. 횡방향 마찰이 지나치게 큰지 확인
4. 기존 상세 mesh가 지면 또는 차체와 접촉하는지 확인

### wheel mode가 동작하지 않음

1. fixed track collision이 계속 지면에 닿는지 확인
2. controller 전환 문제가 아니라 collision 공존 문제인지 구분
3. track physics 비활성화 모델로 wheel mode 재시험

## 16. 적용 완료 기준

다음 조건을 모두 만족하면 1차 TrackController 적용이 완료된 것으로 볼 수 있다.

- Xacro와 URDF 검사가 성공한다.
- 좌우 track physics link 위치가 모델 형상과 맞는다.
- TrackController 두 개가 Gazebo에서 오류 없이 로드된다.
- 각 track velocity 토픽에 직접 명령하여 추진할 수 있다.
- TrackedVehicle Twist 명령으로 직진, 후진 및 회전할 수 있다.
- ROS `/track_cmd_vel` bridge를 통해 같은 동작이 가능하다.
- `drive_controller`의 track mode에서 실제 추진과 ring 회전이 함께 동작한다.
- 정지, 모드 이탈 및 노드 종료 시 잔류 속도 명령이 없다.
- 기존 wheel mode와 track collision의 공존 전략이 결정되어 있다.
- 실제 수행한 테스트 결과와 아직 검증하지 못한 항목이 구분되어 기록된다.

## 17. 핵심 요약

적용의 핵심은 기존 ring controller를 제거하는 것이 아니라 역할을 분리하는 것이다.

```text
URDF.xacro
  → 좌우 단순 track physics link 추가

URDF.gazebo
  → TrackController 2개
  → TrackedVehicle 1개

ros_gz_bridge_gazebo.yaml
  → ROS Twist를 실제 Gazebo 명령 토픽으로 bridge

drive_controller.py
  → ring 각속도 명령
  → 물리 트랙 Twist 명령
  → 두 경로를 track mode에서 함께 관리
```

초기에는 단순 capsule collision로 실제 추진부터 확인하고, 시각용 체인 mesh, 속도
동기화, 마찰 튜닝 및 wheel/track collision 전환은 이후 단계에서 추가하는 것이
안전하다.
