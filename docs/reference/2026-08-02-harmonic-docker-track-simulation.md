# Gazebo Harmonic 트랙 시뮬레이션 Docker 운영 방안

## 결론

소스는 하나로 통합하되 시뮬레이터 실행 환경은 분리한다.

- 호스트: Ubuntu 22.04, ROS 2 Humble, Gazebo Fortress 기반의 기존 개발 환경
- Docker: Gazebo Harmonic 기반의 트랙 접촉·계단 주행 검증 환경
- 공통 소스: URDF/Xacro, 메시, 제어 노드, 월드와 시험 시나리오

검증이 끝나도 Harmonic을 호스트 Fortress 패키지와 섞어 설치하지 않는다. Docker
이미지와 실행 스크립트는 재현 가능한 공식 시뮬레이션 환경 및 CI 자산으로 유지한다.
검증된 로봇 코드와 설정 변경은 같은 저장소의 주 개발 코드로 합친다.

## 이 구조를 선택한 이유

현재 Fortress 환경에서는 Mobility 모델뿐 아니라 Gazebo가 제공하는
`tracked_vehicle_simple.sdf` 예제도 명령 토픽은 수신하지만 추진되지 않았다. 따라서
로봇 URDF를 계속 변경하기 전에 다른 Gazebo 물리 스택에서 공식 예제부터 확인해야
한다.

Harmonic은 `gz-sim 8`, `gz-physics 7` 조합이며 Ubuntu 22.04 Jammy 바이너리를
지원한다. 그러나 ROS 2 Humble의 기본 Gazebo 조합은 Fortress이므로, 호스트에 두
조합의 패키지를 함께 설치하면 의존성 충돌과 재현성 저하 위험이 있다. Docker는 이
경계를 명확하게 만든다.

## 단계별 적용

### 1단계: Harmonic 자체 스모크 테스트

```bash
./docker/harmonic/build.sh
./docker/harmonic/run-smoke-test.sh
```

이 단계는 ROS를 사용하지 않는다. 이미지 내부의 Gazebo 버전이 8인지, Harmonic에
포함된 공식 tracked vehicle 월드가 서버에서 로드되는지, 트랙 명령 토픽이
생성되는지를 확인한다.

스크립트는 `0.3 m/s` 전진 명령 전후의 모델 pose를 기록한다. 5초 동안 X축 변위가
`0.5 m`보다 크면 실제 추진 성공으로 판정하고, 그렇지 않으면 종료 코드와 Gazebo
로그를 남기며 실패한다.

### 2단계: 공식 예제 실제 추진 판정 (완료)

공식 예제의 모델명은 `simple_tracked`, 명령 토픽은
`/model/simple_tracked/cmd_vel`로 확인했다. 다음 항목을 자동화했다.

1. 서버를 headless 모드로 실행한다.
2. 트랙 속도 명령을 일정 시간 발행한다.
3. 명령 전후 모델 pose를 비교한다.
4. 직진 변위와 제자리 회전 각도가 허용 오차보다 큰지 판정한다.

2026-08-02 실행 결과, 모델 X 위치는 `3.000000 m`에서 `4.550130 m`로 변해 약
`1.55 m` 전진했다. 따라서 이 환경의 Harmonic TrackController는 실제 접촉 추진력을
생성한다. 다음 작업은 Mobility 모델 이식이다.

### 3단계: Mobility 모델 이식 (기본 주행 완료)

Xacro에 `gazebo_version:=fortress|harmonic` 인자를 추가했다. 링크 이름, 임시 트랙
collision 및 제어 인터페이스는 공유하고 플러그인 파일명과 시험용 joint position
controller만 조건 분기한다. 기존 Fortress launch는 회귀 비교를 위해 유지한다.

CAD 모델은 `Y=수직, Z=폭` 좌표계를 사용하지만 TrackController는 트랙 링크의
`X=진행, Y=폭, Z=수직` 프레임을 전제로 한다. 임시 트랙 fixed joint를 X축 기준
-90도로 회전하고 box/cylinder 치수 및 `fdir1`을 새 링크 프레임에 맞췄다. 이 보정
전에는 양·음 선속도가 모두 같은 방향으로 움직이고 선회하지 않았다.

또한 CAD의 left 이름을 가진 트랙이 월드 기준 오른쪽에 놓이므로 TrackedVehicle의
left/right 매핑은 실제 물리 위치를 기준으로 교환했다. 보정 후 ROS 규약대로
`angular.z > 0`은 좌회전, `angular.z < 0`은 우회전한다.

## Mobility 임시 트랙 기본 시험

### 전체 시험

```bash
./docker/harmonic/build.sh
./docker/harmonic/run-mobility-test.sh
```

각 동작은 플러그인의 이전 명령이 남지 않도록 별도의 새 컨테이너와 새 시뮬레이션에서
수행한다. 자동 판정 기준은 직진·후진 X 변위 `0.1 m`, 좌우 yaw 변화 `0.1 rad`다.
하나라도 기준을 충족하지 않으면 스크립트가 0이 아닌 종료 코드로 끝난다.

### 개별 시험

```bash
./docker/harmonic/run-mobility-test.sh forward
./docker/harmonic/run-mobility-test.sh backward
./docker/harmonic/run-mobility-test.sh left_turn
./docker/harmonic/run-mobility-test.sh right_turn
```

시험 명령은 각각 다음과 같다.

| 시험 | Gazebo Twist | 4초 후 기대 결과 |
|---|---|---|
| 직진 | `linear.x=+0.3` | `delta_x > +0.1 m` |
| 후진 | `linear.x=-0.3` | `delta_x < -0.1 m` |
| 좌회전 | `angular.z=+0.6` | `delta_yaw > +0.1 rad` |
| 우회전 | `angular.z=-0.6` | `delta_yaw < -0.1 rad` |

2026-08-02 실측 결과는 직진 약 `+0.265 m`, 후진 약 `-0.530 m`, 좌회전 약
`+0.629 rad`, 우회전 약 `-0.267 rad`였다. 시험마다 접촉 상태에 따라 수치는 달라질
수 있으므로 방향과 최소 임계값을 판정 기준으로 사용한다.

### Xacro와 SDF 수동 확인

```bash
source /opt/ros/humble/setup.bash
source install/setup.bash
xacro src/URDF_description/urdf/URDF.xacro \
  gazebo_version:=harmonic > /tmp/mobility-harmonic.urdf
check_urdf /tmp/mobility-harmonic.urdf
```

Harmonic 컨테이너 내부에서 사용하는 직접 명령 형식은 다음과 같다.

```bash
gz topic -t /model/URDF/cmd_vel \
  -m gz.msgs.Twist \
  -p 'linear: {x: 0.3}, angular: {z: 0.0}'

gz model -m URDF -p
```

일회성 `gz topic -p`를 연속으로 여러 번 실행하면 publisher discovery 시점 때문에
명령 전환 시험이 오염될 수 있다. 자동 시험은 하나의 지속적인 Python Gazebo
Transport publisher를 사용한다.

### 4단계: 계단 시험

직진, 후진, 좌우 선회가 먼저 통과한 후 계단 월드에서 다음 항목을 계측한다.

- 첫 단 접촉과 등판 시작 여부
- 차체 pitch와 전복 여부
- 좌우 트랙 slip 및 선회 성능
- 계단 모서리에서 임시 띠 collision의 걸림 여부
- 다리 접기와 트랙 모드 전환 시 지상고

최종 CAD 트랙이 준비되면 시각 형상은 교체하되 collision은 계산 비용과 접촉 안정성을
고려해 단순화된 띠 형상을 우선 비교한다.

## 운영 원칙

- Docker 이미지는 Gazebo / ROS 패키지 버전을 고정하는 실행 환경이다.
- 저장소는 호스트와 컨테이너가 공유하는 단일 진실 공급원이다.
- 컨테이너 빌드 산출물은 호스트의 `build/`, `install/`, `log/`와 섞지 않는다.
- 호스트와 컨테이너 사이의 런타임 경계는 표준 ROS 토픽과 서비스로 제한한다.
- 계단 성능 수치와 통과 조건은 `docs/runs/`에 실험별로 기록한다.
