# Mobility

ROS 2와 Gazebo를 기반으로 바퀴 주행과 궤도(트랙) 주행을 전환하는 가변형
모빌리티 시뮬레이션 프로젝트입니다.

이 문서는 현재 코드의 구조와 동작 원리를 설명합니다. 설치, 빌드, 실행, 키 조작,
문제 해결 방법은 [README_RUN.md](README_RUN.md)를 참고하세요.

## 시스템 개요

로봇은 차체와 네 모서리의 `ring → carrier → wheel` 직렬 관절 구조로 이루어져
있습니다. 평상시에는 네 바퀴를 차동 구동하고, 궤도 모드에서는 carrier를 약
120도 접은 다음 ring을 구동합니다.

두 주행 모드가 같은 관절 자원을 동시에 사용하지 않도록 `ros2_control`
컨트롤러를 position/velocity 쌍으로 구성하고, 모드 전환 시 controller manager의
`switch_controller` 서비스로 활성 컨트롤러를 교체합니다.

| 구분 | 바퀴 모드 | 궤도 모드 |
|---|---|---|
| 주행 관절/접촉 | 4개 wheel | ring 4개 + track physics link 2개 |
| 주행 제어기 | `diff_drive_controller` | ring controller + Gazebo TrackController |
| 자세 제어 | carrier position, ring position | carrier velocity 보정 |
| 주행 입력 | `Twist` | `Float64MultiArray` + `/track_cmd_vel` Twist |
| 초기 상태 | 활성 | 비활성 |

## 전체 동작 흐름

```text
키보드 입력
    │
    ▼
drive_controller
    ├─ 바퀴 모드 ── Twist ──> diff_drive_controller ──> 4개 wheel
    │
    ├─ 모드 전환 ── switch_controller 서비스 ──> controller_manager
    │
    └─ 궤도 모드 ── 속도 배열 ──> track_velocity_controller ──> 4개 ring
                    ├─ Twist ──> TrackedVehicle ──> TrackController 2개
                    │                              └─> 좌우 트랙 접촉 추진
                    └─ /joint_states 기반 반대 속도
                       ──> leg_velocity_controller ──> 4개 carrier
```

`drive_controller`가 통합 진입점입니다.

1. 시작 시 바퀴 모드이며 `/diff_drive_controller/cmd_vel_unstamped`에 속도 명령을
   보냅니다.
2. 궤도 모드 진입 시 바퀴를 정지하고 carrier 목표 자세를
   `[-2.0944, 2.0944, 2.0944, -2.0944]` rad로 보냅니다.
3. 2초 후 carrier/ring의 position 제어기를 내리고 velocity 제어기를 활성화합니다.
4. ring 속도를 좌우로 배분하고 `/track_cmd_vel` Twist를 함께 보내 실제 트랙
   접촉으로 직진·후진·제자리 회전을 수행합니다.
5. ring이 회전하는 동안 `/joint_states`의 실제 ring 속도에 반대되는 carrier
   속도를 50 Hz로 명령해 다리 자세를 유지합니다.
6. 바퀴 모드 복귀 시 ring을 먼저 정지하고 position 제어기로 되돌린 다음 carrier를
   0 rad 자세로 폅니다.

## 로봇 모델

### 링크와 관절

모델의 기준 프레임은 `base_footprint`이며, 고정 관절을 통해 `base_link`와
연결됩니다. 각 모서리는 다음 계층을 가집니다.

```text
base_link
├─ cover (fixed)
├─ ring (continuous)
│  └─ carrier (continuous)
│     └─ wheel (continuous)
└─ track physics link (fixed, 좌우 각 1개; front/rear ring을 감싸는 임시 capsule)
```

가동 관절은 wheel 4개, ring 4개, carrier 4개로 총 12개입니다. 좌측 관절 축은
주로 `+Z`, 우측 관절 축은 `-Z`로 정의되어 있으므로 같은 물리 방향을 만들 때
좌우 명령 부호가 달라집니다. 이 차이는 바퀴 모드에서는
`right_wheel_radius_multiplier: -1.0`, 통합 컨트롤러의 궤도 모드에서는
`RING_SIGN`으로 보정합니다.

### Xacro 구성

- `URDF.xacro`: 링크, 관절, STL visual/collision, 질량과 관성 정의
- `URDF.ros2control`: Gazebo 하드웨어 플러그인과 12개 관절의 command/state
  interface 정의
- `URDF.gazebo`: 재질, 마찰, `gz_ros2_control`, TrackController 및
  TrackedVehicle 플러그인 설정
- `materials.xacro`: RViz용 silver 재질 정의

모든 형상은 `meshes/`의 STL을 0.001 배율로 불러옵니다. collision에도 동일한
상세 메시를 사용합니다.

## 제어기 구성

`config/controllers.yaml`의 controller manager 갱신 주기는 100 Hz입니다.

| 제어기 | 대상 | 인터페이스 | 역할 |
|---|---|---|---|
| `joint_state_broadcaster` | 전체 관절 | state | `/joint_states` 발행 |
| `diff_drive_controller` | wheel 4개 | velocity | 4륜 스키드 스티어 주행 및 odometry/TF |
| `leg_position_controller` | carrier 4개 | position | 서기/접기 자세 명령 |
| `leg_velocity_controller` | carrier 4개 | velocity | 궤도 주행 중 carrier 자세 보정 |
| `track_position_controller` | ring 4개 | position | 바퀴 모드에서 ring 고정 |
| `track_velocity_controller` | ring 4개 | velocity | 궤도 기구 및 시각 회전 |

실제 궤도 추진은 ros2_control controller가 아니라 Gazebo의 좌우
`TrackController`가 담당합니다. `TrackedVehicle`은 `/model/URDF/cmd_vel`을 받아
좌우 트랙 속도로 변환하며, ROS 측 `/track_cmd_vel`은 `ros_gz_bridge`를 통해 해당
Gazebo Transport 토픽에 연결됩니다.

차동 구동 모델은 바퀴 반지름 0.075 m, 좌우 간격 0.612 m를 사용합니다.
`open_loop`는 비활성화되어 실제 joint feedback으로 odometry를 계산하며,
`odom → base_footprint` TF를 발행합니다.

## ROS 노드

### `drive_controller`

바퀴/궤도 주행과 모드 전환을 한 노드에서 담당하는 기본 조작 노드입니다.

- 바퀴 속도: 선속도 0.5 m/s, 각속도 1.0 rad/s
- ring 속도: 3.0 rad/s
- 물리 트랙 속도: 선속도 0.3 m/s, 각속도 0.6 rad/s
- 궤도 회전 배율: 0.6
- carrier 보정 주기: 50 Hz
- controller manager 서비스 대기: 2초, 전환 응답 제한: 3초

키 입력 한 번이 상태를 갱신하고 명령 한 번을 발행하는 구조입니다. 다만
`diff_drive_controller`에는 0.5초의 `cmd_vel_timeout`이 설정되어 있어 바퀴 모드의
지속 주행 동작은 실제 controller timeout 설정의 영향을 받습니다.

### `leg_pose_teleop`

`leg_position_controller`에 서기(0 rad) 또는 접기(±2.0944 rad) 자세만 보내는
독립 시험 노드입니다. 실제 관절 상태를 읽지 않으며 내부 토글 상태만 관리합니다.

### `track_mode_controller`

바퀴 구동을 제외한 궤도 모드 전환과 ring 주행을 시험하는 보조 노드입니다.
통합 노드와 마찬가지로 controller switching과 carrier 속도 보정을 수행하지만,
좌우 ring 명령에 별도 축 방향 부호 보정은 적용하지 않습니다.

동일한 command topic이나 controller manager를 다루는 조작 노드는 동시에
실행하지 않는 것이 안전합니다.

## Launch 구성

### `gazebo.launch.py`

Gazebo Fortress의 빈 월드를 실행하고 다음 순서로 시스템을 준비합니다.

| 시점 | 작업 |
|---:|---|
| 즉시 | Gazebo, robot state publisher, `/clock` 브리지 실행 |
| 5초 | `/robot_description`에서 로봇 생성 (`z=0.32`) |
| 8초 | joint state broadcaster 활성화 |
| 9초 | diff drive controller 활성화 |
| 10초 | leg/track position controller 활성화 |
| 10초 | leg/track velocity controller를 inactive 상태로 로드 |

ROS-Gazebo 브리지는 현재 `/clock`만 Gazebo에서 ROS로 전달합니다.

### `display.launch.py`

Xacro를 펼쳐 robot state publisher와 RViz를 실행합니다. `gui` 인자에 따라
`joint_state_publisher_gui` 또는 일반 `joint_state_publisher`를 선택하므로
Gazebo 없이 관절과 모델을 확인할 수 있습니다.

## 패키지와 디렉터리

```text
mobility_ws/
├── README.md                   # 코드 분석 및 설계 문서
├── README_RUN.md               # 설치·빌드·실행 가이드
└── src/URDF_description/
    ├── URDF_description/       # Python 제어 노드
    ├── launch/                 # Gazebo/RViz launch
    ├── config/                 # controller, bridge, RViz 설정
    ├── urdf/                   # 모델 및 ros2_control/Gazebo 설정
    ├── meshes/                 # STL 모델
    ├── test/                   # ament lint 테스트
    ├── package.xml             # ROS 2 패키지 의존성
    └── setup.py                # 설치 데이터와 console script 등록
```

패키지는 `ament_python` 기반이며 다음 console script를 제공합니다.

- `drive_controller`
- `leg_pose_teleop`
- `track_mode_controller`

## 현재 코드에서 확인되는 주의점

- 패키지명 `URDF_description`은 ROS 패키지 관례의 소문자 이름과 다릅니다.
- `package.xml`과 `setup.py`의 버전, 설명, 관리자, 라이선스가 초기 placeholder
  상태입니다.
- Gazebo의 controller 생성은 서비스 준비 여부가 아니라 고정 지연 시간에
  의존합니다. 환경이 느리면 spawner가 실패할 수 있습니다.
- `track_mode_controller`는 별도 spin thread를 실행하면서 메인 thread에서도
  `spin_once`/`spin_until_future_complete`를 호출하므로 동일 node executor 사용
  방식에 대한 점검이 필요합니다. 기본 `drive_controller`는 future 완료만 기다리도록
  수정되어 중복 spin을 사용하지 않습니다.
- 종료 시 마지막 정지 명령을 항상 보내지는 않으므로 조작 노드 종료 전 정지
  명령을 주는 편이 안전합니다.
- STL 상세 메시를 collision geometry로 그대로 사용해 시뮬레이션 계산 비용이
  커질 수 있습니다.
- 기본 테스트는 copyright, flake8, PEP 257 검사만 포함하며 제어 로직의 unit/
  integration test는 없습니다.
