# 무한궤도 모빌리티의 Gazebo 및 Adams 시뮬레이션 구현 가이드

## 1. 개요

본 모빌리티는 다음과 같은 특징을 가진다.

- 4륜구동 기반
- 유성기어 메커니즘을 활용한 바퀴/무한궤도 모드 전환
- Fusion 360에서 기구 설계 완료
- 유성기어, 캐리어, 바퀴 등은 URDF joint로 구현
- ROS 2 및 Gazebo에서 기존 주행 테스트 수행
- 현재 무한궤도 체인은 모델에 포함되어 있지 않음

기존 Gazebo 모델에서는 무한궤도 모드에서 ring joint를 회전시켰지만, 실제로 지면과 접촉하며 추진력을 발생시키는 트랙이 없기 때문에 정상적인 무한궤도 주행이 어려웠다.

참고 저장소:

- https://github.com/dhtjdrms6924/Mobility

---

# 2. 결론

Gazebo에서는 무한궤도 체인 링크를 하나씩 revolute joint로 연결하는 방식을 권장하지 않는다.

대신 다음 방식을 추천한다.

- 실제 무한궤도 형상은 visual mesh로 표현
- 좌우 무한궤도는 각각 하나의 연속된 track link로 구성
- collision은 단순한 box, cylinder 또는 convex mesh로 근사
- Gazebo의 `TrackController`와 `TrackedVehicle` 플러그인 사용
- ring 및 sprocket 회전은 시각적 표현용으로 동기화
- 실제 추진력은 트랙 contact surface velocity로 생성

Adams에서는 필요에 따라 실제 체인 링크와 스프로킷 접촉을 구현하여 구조 하중과 체인 장력을 분석한다.

---

# 3. 무한궤도 구현 방법 비교

## 3.1 체인 링크를 하나씩 joint로 연결하는 방식

각 무한궤도 슈를 개별 link로 만들고 revolute joint로 연결하는 방식이다.

```text
track_link_01
└─ revolute_joint_01
   └─ track_link_02
      └─ revolute_joint_02
         └─ track_link_03
            └─ ...
```

### 장점

- 실제 무한궤도 구조와 유사함
- 체인 장력과 체인 이탈을 분석할 수 있음
- 스프로킷과 체인의 실제 맞물림을 표현할 수 있음
- 각 트랙 슈의 충격과 접촉력을 분석할 수 있음

### 단점

- 좌우 각각 수십 개의 link와 joint가 필요함
- 링크 간 constraint 오차가 누적됨
- 스프로킷 접촉과 지면 접촉 계산량이 매우 커짐
- 체인이 늘어나거나 스프로킷에서 이탈할 가능성이 큼
- 작은 simulation timestep이 필요함
- 실시간 시뮬레이션이 어려움
- 이미 유성기어 joint가 많은 현재 모델에서는 불안정성이 더 커짐

### 적합한 용도

- 체인 장력 분석
- 스프로킷 치면 하중 분석
- 체인 이탈 현상 분석
- 국부 충격 및 접촉력 분석
- 구조 동역학 연구

일반적인 ROS 2 주행 및 제어 시뮬레이션에는 적합하지 않다.

---

## 3.2 단일 트랙 링크와 Gazebo TrackController 사용

가장 추천하는 방식이다.

좌우 트랙을 각각 하나의 link로 구성한다.

```text
base_link
├─ left_track_link
└─ right_track_link
```

트랙의 collision은 실제 외형을 단순화하여 다음과 같이 구성할 수 있다.

- 하부 접촉면: 긴 box
- 상부 형상: 긴 box
- 전방 곡면: cylinder 또는 convex mesh
- 후방 곡면: cylinder 또는 convex mesh

트랙 link 자체는 차체에 고정되어 움직이지 않지만, Gazebo가 트랙과 지면 사이 접촉점에 표면 속도를 부여하여 벨트가 움직이는 것처럼 추진력을 생성한다.

### 장점

- 계산량이 적음
- 시뮬레이션이 안정적임
- `/cmd_vel`을 이용한 차동 구동 가능
- 평지, 경사로, 연석, 장애물 주행 검증 가능
- 실제 체인 링크 없이 무한궤도 특성을 근사할 수 있음
- ROS 2 주행 및 제어 검증에 적합함

### 단점

- 실제 체인 장력은 분석할 수 없음
- 체인 이탈 현상을 표현할 수 없음
- 스프로킷 치면 접촉력을 분석할 수 없음
- 트랙 visual이 실제로 순환하지 않을 수 있음

---

## 3.3 가상 바퀴 여러 개로 트랙을 근사하는 방식

트랙 하부에 작은 바퀴를 여러 개 배치해 diff drive 방식으로 구동한다.

```text
left_virtual_wheel_1
left_virtual_wheel_2
left_virtual_wheel_3
...

right_virtual_wheel_1
right_virtual_wheel_2
right_virtual_wheel_3
...
```

### 장점

- 구현이 단순함
- 기존 diff drive controller를 활용하기 쉬움
- 평지 직진 테스트에 적합함

### 단점

- 연속된 트랙 접촉이 아님
- 바퀴 사이 빈 공간 때문에 턱이나 연석에서 부정확함
- 횡방향 마찰 특성이 실제 무한궤도와 다름
- 계단 및 험지 주행 분석에 적합하지 않음

간단한 평지 주행 테스트에는 사용할 수 있지만, 본 프로젝트에는 단일 track link 방식이 더 적절하다.

---

# 4. 권장 URDF 및 SDF 구조

## 4.1 기본 링크 구조

```text
base_link
├─ front_left_ring_link
│  └─ front_left_carrier_link
│     └─ front_left_wheel_link
├─ front_right_ring_link
│  └─ front_right_carrier_link
│     └─ front_right_wheel_link
├─ rear_left_ring_link
│  └─ rear_left_carrier_link
│     └─ rear_left_wheel_link
├─ rear_right_ring_link
│  └─ rear_right_carrier_link
│     └─ rear_right_wheel_link
├─ left_track_physics_link
└─ right_track_physics_link
```

기존 유성기어 및 바퀴 joint 구조는 그대로 유지하고, 좌우 track physics link를 추가한다.

---

## 4.2 트랙 링크 예시

```xml
<link name="left_track_physics_link">

  <visual name="left_track_visual">
    <geometry>
      <mesh filename="package://URDF_description/meshes/left_track.stl"/>
    </geometry>
  </visual>

  <collision name="left_track_bottom_collision">
    <origin xyz="0 0 -0.05" rpy="0 0 0"/>
    <geometry>
      <box size="0.65 0.10 0.06"/>
    </geometry>
  </collision>

</link>
```

오른쪽 트랙도 동일한 방식으로 추가한다.

트랙 물리 링크는 차체 또는 트랙 프레임에 fixed joint로 연결한다.

```xml
<joint name="left_track_fixed_joint" type="fixed">
  <parent link="base_link"/>
  <child link="left_track_physics_link"/>
</joint>
```

---

# 5. Gazebo TrackController 구성

Gazebo Sim에서는 좌우 track link 각각에 `TrackController`를 적용하고, 전체 차량에는 `TrackedVehicle` 시스템을 적용한다.

## 5.1 좌측 TrackController

```xml
<plugin
  filename="gz-sim-track-controller-system"
  name="gz::sim::systems::TrackController">

  <link>left_track_physics_link</link>
  <velocity_topic>/left_track_cmd</velocity_topic>

  <track_orientation>0 0 0</track_orientation>

  <min_velocity>-1.0</min_velocity>
  <max_velocity>1.0</max_velocity>

</plugin>
```

## 5.2 우측 TrackController

```xml
<plugin
  filename="gz-sim-track-controller-system"
  name="gz::sim::systems::TrackController">

  <link>right_track_physics_link</link>
  <velocity_topic>/right_track_cmd</velocity_topic>

  <track_orientation>0 0 0</track_orientation>

  <min_velocity>-1.0</min_velocity>
  <max_velocity>1.0</max_velocity>

</plugin>
```

## 5.3 TrackedVehicle 시스템

```xml
<plugin
  filename="gz-sim-tracked-vehicle-system"
  name="gz::sim::systems::TrackedVehicle">

  <left_track>
    <link>left_track_physics_link</link>
    <velocity_topic>/left_track_cmd</velocity_topic>
  </left_track>

  <right_track>
    <link>right_track_physics_link</link>
    <velocity_topic>/right_track_cmd</velocity_topic>
  </right_track>

  <tracks_separation>0.60</tracks_separation>
  <track_height>0.08</track_height>

  <topic>/cmd_vel</topic>

  <steering_efficiency>0.5</steering_efficiency>

</plugin>
```

플러그인의 정확한 filename과 XML 태그는 Gazebo Sim 버전에 따라 다를 수 있으므로, 사용 중인 Gazebo 버전의 공식 문서를 확인해야 한다.

---

# 6. 바퀴 모드와 무한궤도 모드 전환

현재 모빌리티는 바퀴와 트랙을 동시에 사용하는 것이 아니라, 유성기어 carrier를 회전하여 주행 모드를 변경하는 구조이다.

따라서 Gazebo에서도 모드별로 구동기와 collision을 전환해야 한다.

## 6.1 바퀴 모드

```text
wheel mode

- wheel controller 활성
- left/right track command = 0
- track collision 비활성
- wheel collision 활성
- ring 및 carrier를 바퀴 모드 위치로 이동
```

## 6.2 무한궤도 모드

```text
track mode

- wheel controller 비활성
- TrackController 활성
- track collision 활성
- 필요한 wheel collision은 비활성 또는 유지
- ring 및 carrier를 무한궤도 모드 위치로 이동
```

## 6.3 collision 전환 문제

일반 URDF만으로는 런타임 중 collision을 활성화하거나 비활성화하기 어렵다.

따라서 다음 방법 중 하나가 필요하다.

### 방법 A. Gazebo plugin 작성

모드 변경 서비스 또는 topic을 받아 다음을 수행한다.

```text
/wheel_mode
/track_mode
```

- collision bitmask 변경
- track velocity command 차단
- wheel controller 활성/비활성
- ring 및 carrier 위치 제어

### 방법 B. 두 개의 별도 모델 사용

- wheel mode 전용 URDF
- track mode 전용 URDF

개발 초기에는 두 모델을 분리하는 것이 구현이 더 쉬울 수 있다.

### 방법 C. 트랙 collision 위치 이동

트랙 collision link를 prismatic joint로 위아래 이동시킨다.

```text
wheel mode:
  트랙 collision을 지면에서 위로 올림

track mode:
  트랙 collision을 아래로 내려 지면에 접촉
```

실제 메커니즘의 움직임과 일치한다면 이 방식도 활용할 수 있다.

---

# 7. ring 회전속도와 트랙 선속도 관계

기존 모델에서는 무한궤도 모드에서 ring joint에 각속도를 명령한다.

TrackController는 일반적으로 트랙 선속도를 사용하므로 다음 관계로 변환한다.

\[
v_{track} = \omega_{ring} r_{effective}
\]

- \(v_{track}\): 트랙 선속도, m/s
- \(\omega_{ring}\): ring 또는 sprocket 각속도, rad/s
- \(r_{effective}\): 유효 피치 반지름, m

예를 들어 유효 반지름이 0.10 m이고 ring 속도가 3 rad/s라면:

\[
v_{track} = 3 \times 0.10 = 0.30\text{ m/s}
\]

## 권장 제어 구조

```text
track command
├─ TrackController에 선속도 명령
└─ ring joint에 대응되는 각속도 명령
```

```python
track_velocity = ring_angular_velocity * effective_radius
```

Gazebo에서는 실제 추진력을 TrackController가 생성하고, ring 회전은 시각적 동기화를 위해 사용하는 것이 안정적이다.

---

# 8. 트랙 visual 애니메이션 방법

TrackController는 지면 접촉에 추진력을 만들지만, visual mesh가 자동으로 순환하지 않을 수 있다.

## 방법 1. 트랙 visual 고정

- 검은색 연속 벨트 mesh를 고정
- 주행 및 동역학 검증에 집중
- 가장 단순하고 안정적

## 방법 2. UV texture 이동

- 트랙 표면에 반복 무늬 texture 적용
- 주행 속도에 따라 texture offset 이동
- 물리 계산량 증가가 거의 없음
- 실제 트랙이 움직이는 것처럼 보임

## 방법 3. 체인 링크를 visual로만 애니메이션

- 실제 physics collision은 단일 track link 사용
- 체인 링크 여러 개는 visual object로만 생성
- 각 링크를 궤도 경로를 따라 이동
- collision과 inertia는 제거
- plugin에서 pose를 운동학적으로 갱신

```text
Physics:
  하나의 연속된 track collision

Visual:
  여러 개의 track shoe
  경로를 따라 순환
```

이 방식은 시각적 현실성과 물리 안정성을 동시에 확보할 수 있다.

---

# 9. Collision mesh 단순화

Fusion 360에서 내보낸 상세 STL을 visual과 collision에 모두 사용할 경우 계산량이 매우 커진다.

따라서 다음과 같이 분리해야 한다.

```text
Visual mesh:
  상세 STL

Collision mesh:
  box
  cylinder
  capsule
  low-poly convex mesh
```

## 트랙 collision 권장 구성

```text
left track collision
├─ bottom box
├─ top box
├─ front curved collision
└─ rear curved collision
```

중요한 요소는 다음과 같다.

- 지면과 접촉하는 하부 면
- 장애물을 타고 오르는 전방 곡면
- 후방 곡면
- 트랙 폭
- 좌우 트랙 간격
- 실제 접촉 높이

트랙 내부 스프로킷과 트랙 collision 사이에는 self-collision을 끄는 것이 안정적이다.

---

# 10. 마찰 설정

무한궤도 주행은 마찰 계수에 민감하다.

초기 설정 예시는 다음과 같다.

```xml
<surface>
  <friction>
    <ode>
      <mu>1.0</mu>
      <mu2>0.4</mu2>
    </ode>
  </friction>
</surface>
```

- `mu`: 주 진행 방향 마찰
- `mu2`: 횡방향 마찰

단, 실제 적용 방향은 물리엔진과 track orientation 설정에 따라 확인해야 한다.

## 튜닝 순서

```text
1. 평지 직진
2. 후진
3. 완만한 선회
4. 제자리 회전
5. 낮은 턱 통과
6. 경사로 등판
7. 저마찰 지면
8. 험지 및 토양
```

마찰값을 지나치게 크게 설정하면 다음 문제가 발생할 수 있다.

- 제자리 회전 불가
- 차체가 튀는 현상
- 접촉력 발산
- constraint 불안정
- simulation timestep 감소 필요

따라서 작은 값부터 점진적으로 증가시키는 것이 좋다.

---

# 11. Gazebo Classic 사용 시

Gazebo Classic 11에서는 `SimpleTrackedVehiclePlugin`을 사용할 수 있다.

```xml
<plugin
  name="tracked_vehicle"
  filename="libSimpleTrackedVehiclePlugin.so">

  <body>base_link</body>
  <left_track>left_track_physics_link</left_track>
  <right_track>right_track_physics_link</right_track>

</plugin>
```

이 방식도 실제 체인을 하나씩 연결하지 않고, contact surface motion으로 무한궤도를 근사한다.

현재 저장소가 Gazebo Fortress 계열 및 `gz_ros2_control`을 사용한다면, Gazebo Classic으로 변경하기보다는 Gazebo Sim의 `TrackController`와 `TrackedVehicle`을 사용하는 것이 적절하다.

---

# 12. Adams에서의 구현

Gazebo는 주행 제어와 ROS 연동에 적합하고, Adams는 실제 체인과 유성기어의 동역학 분석에 적합하다.

## 12.1 Adams Machinery Chain 또는 Belt

Adams Machinery를 이용하면 체인 및 벨트 시스템을 자동으로 생성할 수 있다.

### 구성 과정

```text
1. Fusion 360 모델을 STEP 또는 Parasolid로 export
2. Adams로 sprocket, idler, road wheel, carrier 가져오기
3. sprocket 축에 revolute joint 설정
4. Chain 또는 Belt 모듈로 트랙 segment 생성
5. sprocket과 체인 간 contact 설정
6. 체인과 지면 간 contact 설정
7. idler 또는 tensioner에 spring-damper 적용
8. sprocket에 torque 또는 motion 입력
```

### 분석 가능한 항목

- 체인 장력
- 스프로킷 치면 하중
- 트랙 슈 접촉력
- 아이들러 반력
- tensioner 변위
- 유성기어 토크
- carrier joint 하중
- 연석 충돌력
- 차체 pitch 및 roll

---

## 12.2 Adams Tracked Vehicle Toolkit

학교 또는 기관 라이선스에 포함되어 있다면 Adams Tracked Vehicle Toolkit을 사용하는 것이 가장 효율적이다.

일반적으로 다음 요소를 자동 구성할 수 있다.

- hull
- sprocket
- idler
- road wheel
- support roller
- tensioner
- track belt
- track-ground contact

### 적합한 분석

- 연석 및 계단 통과
- 트랙 장력 변화
- 스프로킷 토크
- 트랙 이탈 가능성
- 지면 반력
- 차체 진동
- 장애물 충돌
- 모드 전환 시 동역학

Toolkit은 기본 Adams/View에 포함되지 않을 수 있으므로 라이선스 확인이 필요하다.

---

# 13. Gazebo와 Adams의 역할 분담

## Gazebo

### 목적

- ROS 2 controller 검증
- `/cmd_vel` 기반 주행
- wheel/track mode 전환
- odometry
- IMU, LiDAR, camera 센서
- 경로계획
- 자율주행
- 장애물 통과 가능성
- 제어 알고리즘 검증

### 권장 모델링

```text
실제 체인 링크: 사용하지 않음
좌우 단일 track collision: 사용
TrackController: 사용
TrackedVehicle: 사용
ring 회전: 시각적 동기화
```

---

## Adams

### 목적

- 체인과 스프로킷 동역학
- 유성기어 토크
- bearing 및 joint 반력
- 체인 장력
- 트랙 슈 충격
- 연석 충돌
- 구조 하중
- tensioner 설계

### 권장 모델링

```text
실제 체인 segment: 사용
sprocket contact: 사용
ground contact: 사용
tensioner: 사용
유성기어 joint 및 gear relation: 사용
```

---

# 14. 최종 권장 구조

```text
URDF/Xacro

base_link
├─ 기존 유성기어 및 carrier joint
├─ 기존 4개 wheel joint
├─ left_track_physics_link
│  ├─ simple collision
│  └─ detailed visual
└─ right_track_physics_link
   ├─ simple collision
   └─ detailed visual
```

## 바퀴 모드

```text
/cmd_vel
→ diff_drive_controller
→ wheel joints
```

## 무한궤도 모드

```text
/cmd_vel
→ TrackedVehicle
→ left/right TrackController
→ track contact surface velocity
```

## 시각적 동기화

```text
track linear velocity
÷ effective sprocket radius
→ ring angular velocity
```

---

# 15. 최종 정리

Gazebo에서 무한궤도를 실제 체인 링크로 모두 구현하는 방식은 계산량과 불안정성 때문에 추천하지 않는다.

현재 모빌리티에는 다음 방식이 가장 적절하다.

1. 기존 유성기어와 4륜 joint 구조는 유지한다.
2. 좌우 각각 하나의 track physics link를 추가한다.
3. 트랙 collision은 단순한 형상으로 구성한다.
4. Gazebo `TrackController`로 접촉면 속도를 생성한다.
5. `TrackedVehicle`로 `/cmd_vel`을 좌우 트랙 속도로 변환한다.
6. ring은 트랙 속도에 맞춰 시각적으로 회전시킨다.
7. wheel mode와 track mode에서 controller와 collision을 전환한다.
8. 실제 체인 장력과 스프로킷 접촉은 Adams에서 분석한다.

즉, 다음과 같이 역할을 분리하는 것이 가장 현실적이다.

```text
Gazebo:
  ROS 2, 주행, 센서, 제어 검증

Adams:
  체인, 스프로킷, 유성기어, 하중 분석
```
