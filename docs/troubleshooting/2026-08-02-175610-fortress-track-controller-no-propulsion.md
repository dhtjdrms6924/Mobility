# Gazebo Fortress TrackController 명령 수신 후 추진력 미발생

> 생성 시각: 2026-08-02-175610 KST

## 문제 요약

- 발생 시점: 2026-08-01 ~ 2026-08-02 트랙 물리 링크 및 `TrackController` 적용 시험
- 영향 범위: Gazebo Sim의 무한궤도 모드 전진, 후진, 좌우 회전 및 향후 계단 등판 시험
- 핵심 증상: `/track_cmd_vel`과 좌우 내부 track 속도는 정상이나 Gazebo의 실제 모델 pose가 변하지 않음

현재 환경은 **Gazebo Harmonic이 아니라 Gazebo Fortress 세대**다.

- 실행 명령과 패키지 이름: `ign gazebo`, `libignition-gazebo6`
- Gazebo Sim: Ignition Gazebo 6.18.0
- Gazebo Physics: ignition-physics 5.4.0
- ROS 2: Humble

Fortress는 Gazebo Sim 6 / ignition-physics 5 세대이고, Harmonic은 Gazebo Sim 8 /
gz-physics 7 세대의 후속 LTS다. Harmonic은 실행 명령과 라이브러리 명칭도 `ign` /
`ignition-*`에서 `gz` / `gz-*` 중심으로 바뀐다. 단순 이름 변경만이 아니라 physics,
SDFormat, Transport와 시스템 플러그인 세대가 함께 올라간 별도 배포판이다.

## 재현 조건

1. `ros2 launch URDF_description gazebo.launch.py`로 Fortress `empty.sdf`와 로봇을 실행한다.
2. `drive_controller`에서 `f`를 눌러 캐리어를 `FOLD_POSE`로 전환한다.
3. `i`, `,`, `j`, `l`을 누르거나 `/track_cmd_vel`에 Twist를 직접 발행한다.
4. `/track_cmd_vel` 및 Ignition 내부 좌우 track 토픽을 확인한다.
5. `/world/empty/pose/info`에서 `URDF` 모델의 실제 pose를 명령 전후 비교한다.

직접 명령 재현 예:

```bash
ros2 topic pub -r 20 /track_cmd_vel geometry_msgs/msg/Twist \
  "{linear: {x: 0.3}, angular: {z: 0.0}}"

ign topic -e \
  -t /model/URDF/link/left_track_physics_link/track_cmd_vel

ign topic -e \
  -t /model/URDF/link/right_track_physics_link/track_cmd_vel
```

## 환경 정보

- OS: Ubuntu 22.04 계열, Linux 6.8.0-124-generic, x86_64
- ROS 2 버전: Humble
- Gazebo 버전: `libignition-gazebo6 6.18.0-1~jammy`
- Gazebo Physics: `libignition-physics5 5.4.0-1~jammy`
- DART plugin: `libignition-physics5-dartsim 5.4.0-1~jammy`
- DART: 6.12.1
- ros_gz: `ros-humble-ros-gz 0.244.25`, `ros-humble-ros-gz-sim 0.244.25`
- 패키지: `URDF_description`
- 기본 통합 조작 노드: `drive_controller`

확인 명령:

```bash
dpkg-query -W -f='${Package}\t${Version}\n' \
  libignition-gazebo6 \
  libignition-gazebo6-plugins \
  libignition-physics5 \
  libignition-physics5-dartsim \
  ros-humble-ros-gz \
  ros-humble-ros-gz-sim
```

## 구현 구조

현재 1차 구현은 실제 체인 링크를 joint로 모두 연결하지 않고, 좌우 각각 하나의
physics link로 트랙을 근사한다.

```text
/track_cmd_vel (ROS Twist)
  -> ros_gz_bridge
  -> /model/URDF/cmd_vel (Gazebo Twist)
  -> TrackedVehicle
  -> left/right track_cmd_vel (Gazebo Double)
  -> TrackController 2개
  -> track collision의 contact surface motion
  -> 지면 반력에 의한 차체 추진
```

트랙 collision은 같은 쪽 전후 ring 중심을 연결하는 중앙 box와 양 끝 cylinder로
구성한다. 트랙은 carrier와 wheel까지 감싸지 않고 4개 ring을 끝점으로 삼는 임시
형상이다. 향후 CAD 형상이 확정되면 visual mesh를 교체하되 collision은 단순 형상을
유지하는 방향이다.

## 증상

### 기대 동작

- FOLD 자세에서 좌우 임시 트랙이 지면 하중을 지지한다.
- 양쪽 속도가 같으면 전진 또는 후진한다.
- 좌우 속도가 다르면 skid steering으로 회전한다.
- 계단 모서리와 트랙 collision의 접촉력으로 차체가 피치 방향으로 올라간다.

### 실제 동작

- ROS `/track_cmd_vel` 값은 정상 출력된다.
- Gazebo `/model/URDF/cmd_vel` 토픽이 생성된다.
- 좌우 내부 track 속도 토픽이 생성되고, 직접 시험에서 양쪽 모두 `0.3`을 수신했다.
- `TrackedVehicle` 디버그에서도 `cmd v=0.3`, `left v=0.3`, `right v=0.3`을 확인했다.
- 여섯 track collision 모두 `Enabling contact surface customization` 로그가 출력됐다.
- 그럼에도 정착 상태에서 실제 모델 pose는 측정 오차 범위 외의 이동을 보이지 않았다.

`TrackedVehicle`이 발행하는 odometry는 명령을 적분한 결과일 수 있으므로 실제 이동의
증거로 사용하지 않았다. 실제 판단에는 `/world/empty/pose/info`의 모델 pose를 사용했다.

## 조사 과정과 확인 결과

### 1. 빌드 및 install 반영 여부

수행 명령:

```bash
colcon build --symlink-install --packages-select URDF_description
source install/setup.bash
xacro src/URDF_description/urdf/URDF.xacro > /tmp/mobility.urdf
check_urdf /tmp/mobility.urdf
sha256sum \
  src/URDF_description/urdf/URDF.xacro \
  install/URDF_description/share/URDF_description/urdf/URDF.xacro \
  src/URDF_description/urdf/URDF.gazebo \
  install/URDF_description/share/URDF_description/urdf/URDF.gazebo
```

확인 결과:

- 패키지 빌드 성공
- Xacro 생성과 `check_urdf` 성공
- source와 install의 Xacro 및 Gazebo 설정 SHA256 일치
- symlink install이 source 파일을 올바르게 가리킴

판정: **빌드 누락이나 오래된 install 파일이 원인은 아니다.** 다만 실행 중인 Gazebo
모델은 빌드만으로 갱신되지 않으므로 변경 후 전체 launch 재시작은 반드시 필요하다.

### 2. URDF에서 생성된 SDF 확인

수행 명령:

```bash
ign sdf -p /tmp/mobility.urdf > /tmp/mobility.sdf
```

확인 결과:

- `left_track_physics_link`, `right_track_physics_link` 존재
- 좌우 각각 box 1개, cylinder 2개의 collision 존재
- `mu=0.7`, `mu2=150`, `fdir1` 존재
- 두 fixed joint가 `preserveFixedJoint`로 유지됨
- 좌우 `TrackController` 및 `TrackedVehicle` 존재
- `tracks_separation=0.532` 반영

판정: **URDF→SDF 변환 중 트랙 collision이나 플러그인이 누락되지 않았다.**

### 3. ROS/Gazebo 명령 경로

직접 0.3 m/s 명령을 발행하고 좌우 내부 토픽을 동시에 캡처했다.

확인 결과:

```text
left_track_physics_link/track_cmd_vel  = 0.3
right_track_physics_link/track_cmd_vel = 0.3
```

초기 조사에서 오른쪽 속도 토픽이 `ign topic -l`에 일시적으로 보이지 않았지만,
명령을 발행하면서 다시 측정했을 때 좌우 모두 정상 생성 및 수신됐다. 초기 관찰은
토픽 discovery/조회 시점 문제였고 우측 설정 누락이 아니었다.

판정: **ROS publisher, bridge, TrackedVehicle, 좌우 TrackController 입력 경로는 정상이다.**

### 4. drive_controller executor 문제

기존에는 한 node를 background `rclpy.spin()`으로 돌리면서 main thread에서 다시
`spin_once` 또는 `spin_until_future_complete`할 가능성이 있었다. controller 전환 future는
background executor가 처리하도록 두고 `future.done()`을 polling하도록 변경했다.

판정: controller 전환 안정성에는 필요한 수정이지만, 직접 `/track_cmd_vel`을 발행해도
같은 정지 증상이므로 **현재 추진력 미발생의 최종 원인은 아니다.**

### 5. 트랙 높이 및 FOLD 자세

STAND 자세에서 모델 pose의 Z는 약 `0.2552 m`였고 임시 트랙은 지면에서 떠 있었다.
이때는 아래쪽 wheel 계열 collision이 지면을 지지했다.

FOLD 명령 적용 후 모델 pose의 Z가 약 `0.08022 m`까지 내려가 임시 트랙 바닥과 지면이
거의 일치하는 것을 확인했다. 따라서 STAND 상태의 직접 명령 시험만으로 TrackController를
평가하면 안 되며, FOLD 후 정착 상태에서 평가해야 한다.

트랙을 추가로 10 mm 낮춰 하중을 확실히 받게 하는 시험도 수행했지만 추진은 발생하지
않았다. 효과가 입증되지 않아 해당 실험 변경은 되돌렸다.

### 6. fdir1 및 트랙 link 축 시험

현재 CAD 좌표계는 `base_footprint_joint`에서 X축으로 약 90도 회전한다. 다음 두 구성을
각각 시험했다.

1. 기존 CAD 축 유지: 로컬 X=진행, Y=위, Z=폭, `fdir1=0 0 1`
2. 트랙 link만 표준 축으로 보정: X=진행, Y=폭, Z=위, `fdir1=0 1 0`

표준 축 시험에서는 box 치수와 cylinder 방향도 공식 예제 구조에 맞게 함께 변경했다.
두 구성 모두 실제 추진이 발생하지 않았다. 효과가 입증되지 않은 축 변경은 되돌렸다.

### 7. contact surface customization

TrackController 디버그를 활성화하여 다음 로그를 확인했다.

```text
Enabling contact surface customization for collision
  left_track_physics_link_collision
  left_track_physics_link_collision_1
  left_track_physics_link_collision_2
  right_track_physics_link_collision
  right_track_physics_link_collision_1
  right_track_physics_link_collision_2
```

판정: **TrackController가 link와 collision을 찾지 못한 상태는 아니다.**

### 8. Fortress 공식 tracked vehicle 예제 비교

프로젝트 모델만의 문제인지 분리하기 위해 다음 공식 예제를 동일 PC에서 실행했다.

```bash
ign gazebo -s -r -v 3 \
  /usr/share/ignition/ignition-gazebo6/worlds/tracked_vehicle_simple.sdf
```

공식 모델 `simple_tracked`에 대해 다음을 확인했다.

- 시뮬레이션 시간과 iteration 정상 증가
- TrackController 및 TrackedVehicle 정상 로드
- 공식 track collision들의 contact surface customization 활성화
- bridge를 통한 `/model/simple_tracked/cmd_vel` 수신
- TrackedVehicle을 우회하여 좌우 TrackController에 직접 `0.3`을 넣은 시험 수행
- 내부 `left_track/track_cmd_vel=0.3` 확인
- 실제 `/world/default/pose/info`의 X 좌표는 약 `2.99999988`에서 변하지 않음

판정: **현재 프로젝트 URDF만의 문제가 아니다. 설치된 Fortress/physics 환경에서 공식
예제도 동일하게 정지한다.**

### 9. 중복 Gazebo 프로세스

호스트 프로세스를 다시 조사해 이전 진단 중 생성한 다음 서버가 남아 있음을 발견했다.

```text
PID 221957: ign gazebo -s -r -v 2 /tmp/mobility-track-world.sdf
```

샌드박스 PID namespace에서는 이 프로세스가 보이지 않아 최초 종료 시도가 실패했다.
호스트 권한으로 PID를 확인한 뒤 해당 진단용 프로세스만 `SIGINT`로 종료했다.

중복 서버 제거 후 공식 예제와 프로젝트를 새로 시작해 다시 시험했지만 추진력 미발생은
동일했다. 따라서 중복 서버는 discovery와 진단을 혼동시킨 문제였지만 **최종 추진 실패의
단독 원인은 아니다.**

### 10. Ignition Transport 인터페이스

Docker 인터페이스 영향 가능성을 배제하기 위해 서버와 bridge에 모두 다음을 적용했다.

```bash
export IGN_IP=127.0.0.1
```

동일한 loopback 환경에서 공식 예제 내부 track 속도 수신을 확인했지만 실제 pose는
변하지 않았다.

판정: **명령 전송 실패가 아니라 physics 단계 문제다.**

### 11. DART collision detector 비교

프로젝트 전용 임시 world를 만들어 다음 조건을 각각 시험했다.

- DART 기본 설정
- DART + Bullet collision detector + PGS solver
- DART + ODE collision detector

Bullet 시험에서는 상세 mesh와 접촉하며 모델 정착이 매우 느려 명령 전후뿐 아니라
무명령 drift도 함께 비교했다. 완전히 정착한 구간에서 무명령 5초 X 변화는 약
`-6.4e-8 m`, 명령 후 추가 변화도 약 `-1.7e-8 m` 수준으로 사실상 0이었다.

ODE 시험에서는 정착 상태에서 X가 약 다음과 같이 변했다.

```text
before: -0.0014072008 m
after : -0.0014209167 m
```

5초간 0.3 m/s 명령에 대해 약 `-1.37e-5 m` 변화로, 기대 이동 1.5 m와 비교하면 추진으로
판정할 수 없다.

판정: **이 설치 조합에서는 detector를 Bullet 또는 ODE로 바꿔도 TrackController의
surface motion이 유효한 추진력으로 나타나지 않았다.** 실험용 world 변경은 되돌렸다.

## 원인 분석

### 확인한 사실

- 빌드, Xacro, SDF 변환 정상
- TrackController와 TrackedVehicle 로드 정상
- 좌우 명령 수신 정상
- track collision customization 활성화 정상
- FOLD 후 트랙과 지면 높이 관계 확인
- 공식 Fortress tracked vehicle 예제도 동일 증상
- DART 기본/Bullet/ODE detector 비교에서도 실질 이동 없음

### 배제된 가설

- 빌드가 갱신되지 않음
- bridge topic 또는 message type 오류
- 우측 TrackController 누락
- `TrackedVehicle`만의 속도 분배 오류
- fixed joint lump로 track link가 사라짐
- 단순히 트랙이 지면에서 떠 있음
- `fdir1` 한 항목만 잘못됨
- Docker 인터페이스 때문에 명령이 전달되지 않음
- 중복 Gazebo 서버만이 원인임

### 최종 원인 판단

확인된 실패 경계는 다음과 같다.

```text
TrackController의 collision customization 요청
  -> ignition-physics5-dartsim / DART 접촉 계산
  -> contact surface motion이 실제 접선 추진력으로 나타나지 않음
```

정확히 어느 라이브러리 내부 함수 또는 ABI가 원인인지는 Fortress와 ignition-physics를
소스 및 디버그 심볼로 빌드하지 않은 상태에서는 확정할 수 없다. 따라서 “특정 코드 줄이
원인”이라고 단정하지 않는다. 다만 공식 예제까지 같은 조건에서 실패했으므로 현재
Mobility URDF 구성만 수정해서 해결할 수 있는 범위를 벗어났다는 것은 확인됐다.

## 수정 내용

현재까지 유지할 가치가 있는 구현:

- `URDF.xacro`: 좌우 임시 track physics link와 fixed joint
- `URDF.gazebo`: 좌우 TrackController, TrackedVehicle, friction 설정
- `ros_gz_bridge_gazebo.yaml`: `/track_cmd_vel` bridge
- `drive_controller.py`: track Twist 발행 및 controller 전환 executor 안정화
- README/README_RUN: 실행 및 구조 설명

진단용으로만 적용했다가 효과가 없어 되돌린 내용:

- 트랙 10 mm 하향
- 트랙 link 표준 축 회전
- Bullet/ODE 전용 world 및 launch 변경
- TrackedVehicle의 고빈도 debug 출력

TrackController debug는 추가 로그가 필요할 때만 사용하고, 정상 실행 구성에서는 로그
폭주를 피해야 한다.

## 검증 결과

### 성공한 검증

```bash
colcon build --symlink-install --packages-select URDF_description
xacro src/URDF_description/urdf/URDF.xacro > /tmp/mobility.urdf
check_urdf /tmp/mobility.urdf
ign sdf -p /tmp/mobility.urdf
git diff --check
```

- 패키지 빌드 성공
- URDF XML 파싱 성공
- 생성 SDF에 track collision/plugin/friction 반영 확인
- ROS 및 Gazebo 내부 명령 전달 확인

### 실패한 기능 검증

- 전진: 실제 pose 이동 없음
- 후진: 실제 pose 이동 없음
- 좌우 회전: 실제 pose 회전 없음
- 공식 Fortress tracked vehicle 예제: 실제 pose 이동 없음

## Gazebo Fortress와 Harmonic 차이

| 항목 | 현재 환경: Fortress | 제안 환경: Harmonic |
|---|---|---|
| Gazebo Sim 세대 | 6.x | 8.x |
| Physics 세대 | ignition-physics 5.x | gz-physics 7.x |
| 명령 | `ign gazebo` | `gz sim` |
| 라이브러리 이름 | `ignition-*` | `gz-*` |
| 주 ROS 조합 | ROS 2 Humble | 일반적으로 ROS 2 Jazzy와 조합, 별도 구성 가능 |
| 상태 | 구 LTS, 현재 설치에서 공식 트랙 예제 실패 | 더 최신 LTS, tracked vehicle 기능 제공 |

Harmonic은 단순 UI 업그레이드가 아니다. Gazebo Sim, Physics, Transport, SDFormat 등
핵심 라이브러리 세대가 함께 바뀐다. 공식 기능 비교에는 Gazebo Sim에서
`SimpleTrackedVehiclePlugin`, `TrackedVehiclePlugin`, `WheelTrackedVehiclePlugin`을
지원하는 것으로 표시돼 있다.

현재 Ubuntu 22.04 / ROS 2 Humble 작업공간에 Harmonic 패키지를 직접 섞으면 ros_gz와
Gazebo 라이브러리 의존성이 충돌할 가능성이 있다. 따라서 먼저 Docker 또는 별도
워크스페이스에서 Harmonic 공식 tracked vehicle 예제를 검증한 뒤 Mobility 모델을
이식하는 것이 안전하다.

## 계단 등판을 고려한 최종 판단

### 요구되는 물리 현상

계단 등판은 평지에서 X/Y pose만 이동시키는 문제와 다르다.

- 트랙과 계단 모서리의 접촉 위치
- 접촉점별 법선력과 접선 마찰력
- 앞쪽 곡률부가 계단 모서리를 타고 오르는 과정
- 차체 pitch와 무게중심 이동
- 좌우 비대칭 접촉과 yaw
- 미끄러짐, 걸림, 전복 가능성
- 캐리어/휠 자세 변화가 트랙 외곽선에 미치는 영향

이 현상을 보려면 실제 rigid-body contact에서 추진력이 발생해야 한다.

### 방식별 판단

#### 1. pose 또는 kinematic velocity 직접 적용

- 장점: 구현이 가장 단순하고 시각적으로 계단을 이동시킬 수 있음
- 단점: 계단 모서리에 걸려야 할 상황도 강제로 통과할 수 있음
- 판단: UI, navigation, 센서 배치 시험에는 사용 가능하지만 **계단 등판 성능 검증에는 부적합**

#### 2. 차체에 전진 force/torque를 직접 가하는 단순 플러그인

- 장점: Fortress를 유지할 수 있고 구현 범위가 비교적 작음
- 단점: 힘이 실제 track contact에 분배되지 않으면 비현실적으로 계단을 밀고 올라감
- 판단: 임시 조작 데모에는 가능하지만 **기구의 계단 등판 가능성 판단에는 신뢰도가 낮음**

#### 3. 접촉점 기반 자체 track force 플러그인

- 장점: 현재 ROS/URDF 구조를 유지하면서 접촉점별 접선력을 구현 가능
- 단점: contact normal, slip, 마찰 한계, 좌우 힘 분배를 직접 구현·튜닝해야 함
- 판단: Harmonic 전환이 불가능할 때의 차선책. 사실상 TrackController 핵심을 재구현하는 작업

#### 4. 최신 Gazebo Harmonic에서 TrackController/TrackedVehicle 재검증

- 장점: Gazebo가 제공하는 tracked vehicle 구조를 사용하면서 실제 contact 기반 추진 가능
- 단점: 별도 런타임, bridge 및 플러그인 이름 이식 필요
- 판단: **현재 단계의 1순위 권장안**

#### 5. 체인 링크 전체를 joint로 연결

- 장점: 체인 장력, 계단 모서리 걸림, sprocket 맞물림까지 표현 가능
- 단점: 많은 joint/contact로 계산 비용과 불안정성이 매우 커짐
- 판단: 실시간 제어 개발용이 아니라 CAD 확정 후 짧은 저속 구간의 최종 기계 검증용

### 권장 개발 단계

```text
1. Harmonic 격리 환경에서 공식 tracked_vehicle 예제 검증
2. Mobility의 단순 좌우 track physics link만 이식
3. 평지 전진/후진/제자리 회전 pose 검증
4. 낮은 단차 -> 표준 계단 순으로 등판 시험
5. 실제 CAD 외곽선에 맞춰 collision 단순 형상 개선
6. CAD 확정 후 Adams 또는 제한된 실제 체인 링크 모델로 최종 검증
```

현재 ROS 2 Humble/Fortress 작업공간은 바퀴, ring, carrier 제어와 상위 알고리즘 개발에
유지한다. 트랙 접촉 물리는 Harmonic Docker/별도 환경에서 먼저 검증하는 이중 환경이
가장 위험이 낮다.

## 참고 자료

- 적용 설계: `docs/reference/2026-08-01-gazebo-track-controller-application-guide.md`
- 모델 이해: `docs/reference/2026-08-01-urdf-xacro-structure-guide.md`
- 초기 조사: `docs/reference/2026-07-31-205609-infinite-track-gazebo-adams-simulation-guide.md`
- Gazebo Harmonic 기능 비교: https://gazebosim.org/docs/harmonic/comparison/
- Gazebo Harmonic 설치/버전 구성: https://gazebosim.org/docs/harmonic/install/
- Gazebo Sim 8 TrackedVehicle API: https://gazebosim.org/api/sim/8/classgz_1_1sim_1_1systems_1_1TrackedVehicle.html
- Gazebo Sim 8 physics engine 설명: https://gazebosim.org/api/sim/8/physics.html
- Fortress/DART friction 관련 공식 이슈: https://github.com/gazebosim/gz-sim/issues/1722

## 후속 조치

### 1순위

- Harmonic Docker 또는 별도 환경 준비
- Harmonic 기본 tracked vehicle 예제의 실제 pose 이동 확인
- 동일 환경에서 계단 world의 단순 tracked vehicle 등판 확인

### 2순위

- Mobility Xacro를 Harmonic용 SDF/URDF로 이식
- 좌우 track link의 표준 축을 X=진행, Y=폭, Z=위로 명시
- STAND/FOLD 모드에서 track collision 활성화 전략 결정
- wheel mode에서 임시 track collision이 간섭하지 않도록 enable/disable 구조 설계

### 장기 과제

- CAD 확정 후 visual mesh 교체
- collision은 convex decomposition 또는 box/cylinder 조합 유지
- 계단 높이, 단 너비, 마찰계수별 반복 시험
- 성공 여부를 pose만이 아니라 slip, pitch, contact force, 전복 여부로 평가
- Adams 결과와 Gazebo의 등판 경향 비교

