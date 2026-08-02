# Mobility `URDF.xacro` 구조 해설

## 1. 문서 목적

이 문서는 다음 파일을 처음 읽는 사람을 위한 구조 해설이다.

```text
src/URDF_description/urdf/URDF.xacro
```

분석 대상은 현재 파일에 기록된 링크, 조인트, 좌표 및 물성이다. 이 문서는 모델을
수정하지 않으며, 코드에서 확인되는 사실과 해석 또는 권장 사항을 구분한다.

트랙을 추가할 때도 이 파일이 로봇 모델의 최상위 진입점이다. 다만 기존 구성 방식에
따라 로봇의 기구 구조는 `URDF.xacro`, Gazebo 전용 설정은 `URDF.gazebo`, 관절의
`ros2_control` 인터페이스는 `URDF.ros2control`에서 다루는 것이 적절하다.

## 2. URDF를 읽기 위한 최소 개념

URDF 로봇은 기본적으로 `link`와 `joint`로 이루어진 트리다.

- `link`: 질량과 형상을 가지는 강체
- `joint`: parent link와 child link를 연결하는 관계
- `parent`: 관절의 기준이 되는 위쪽 링크
- `child`: 관절을 통해 parent에 연결되는 아래쪽 링크
- `origin`: parent 좌표계에서 본 child 관절 좌표계의 위치와 방향
- `axis`: 관절 좌표계에서 회전하거나 이동하는 축

이 모델의 한 모서리를 단순화하면 다음과 같다.

```text
base_link
└── ring joint (continuous)
    └── ring link
        └── carrier joint (continuous)
            └── carrier link
                └── wheel joint (continuous)
                    └── wheel link
```

URDF는 닫힌 기구학 루프를 직접 표현하는 형식이 아니다. 현재 모델도 각 모서리가
독립된 직렬 체인이며, 실제 유성기어의 기어 맞물림이나 ring-carrier-wheel 속도
관계가 URDF joint만으로 강제되지는 않는다. 해당 관계는 제어 코드가 명령으로
구현한다.

## 3. 이 파일이 Xacro인 이유

파일 확장자는 `.xacro`지만, 본문 대부분은 일반 URDF XML이다. 현재 파일 자체에는
매크로나 조건문이 없고 다음 세 파일을 포함하는 용도로 Xacro를 사용한다.

```xml
<xacro:include filename="$(find URDF_description)/urdf/materials.xacro" />
<xacro:include filename="$(find URDF_description)/urdf/URDF.ros2control" />
<xacro:include filename="$(find URDF_description)/urdf/URDF.gazebo" />
```

각 파일의 역할은 다음과 같다.

| 파일 | 현재 역할 |
|---|---|
| `materials.xacro` | `silver`와 같은 RViz/URDF 재질 정의 |
| `URDF.ros2control` | 12개 가동 관절의 command/state interface 정의 |
| `URDF.gazebo` | Gazebo 재질, 마찰, self-collision, `gz_ros2_control` 플러그인 정의 |

`gazebo.launch.py`는 `URDF.xacro`를 Xacro로 변환한 최종 XML을
`robot_state_publisher`와 Gazebo spawn 과정에 전달한다. 따라서 시뮬레이션에서
사용되는 최종 모델은 네 파일이 합쳐진 결과다.

## 4. 전체 구조 요약

현재 `URDF.xacro` 본문에는 다음 요소가 있다.

| 구분 | 개수 | 설명 |
|---|---:|---|
| link | 18 | `base_footprint`, `base_link`, cover 4개, ring 4개, carrier 4개, wheel 4개 |
| fixed joint | 5 | footprint 연결 1개, cover 연결 4개 |
| continuous joint | 12 | ring 4개, carrier 4개, wheel 4개 |
| 전체 joint | 17 | 링크 18개를 하나의 트리로 연결 |

전체 트리는 다음과 같다.

```text
base_footprint
└── base_footprint_joint [fixed]
    └── base_link
        ├── Rigid 1 [fixed] ── cover_left_front_v2_1
        ├── Rigid 2 [fixed] ── cover_left_rear_v2_1
        ├── Rigid 3 [fixed] ── cover_right_front_v1_1
        ├── Rigid 4 [fixed] ── cover_right_rear_v1_1
        │
        ├── left_front_ring [continuous]
        │   └── ring_left_front_v1_1
        │       └── left_front_carrier [continuous]
        │           └── carrier_left_front_v2_1
        │               └── left_front_wheel [continuous]
        │                   └── wheel_left_front_v1_1
        │
        ├── left_rear_ring [continuous]
        │   └── ring_left_rear_v1_1
        │       └── left_rear_carrier [continuous]
        │           └── carrier_left_rear_v2_1
        │               └── left_rear_wheel [continuous]
        │                   └── wheel_left_rear_v1_1
        │
        ├── right_front_ring [continuous]
        │   └── ring_right_front_v1_1
        │       └── right_front_carrier [continuous]
        │           └── carrier_right_front_v2_1
        │               └── right_front_wheel [continuous]
        │                   └── wheel_right_front_v1_1
        │
        └── right_rear_ring [continuous]
            └── ring_right_rear_v1_1
                └── right_rear_carrier [continuous]
                    └── carrier_right_rear_v2_1
                        └── right_rear_wheel [continuous]
                            └── wheel_right_rear_v1_1
```

## 5. `base_footprint`와 좌표계

### 5.1 루트 링크

```xml
<link name="base_footprint"/>

<joint name="base_footprint_joint" type="fixed">
  <origin xyz="0 0 0" rpy="1.5708 0 0"/>
  <parent link="base_footprint"/>
  <child link="base_link"/>
</joint>
```

확인된 사실:

- `base_footprint`가 URDF 트리의 루트다.
- 자체 visual, collision, inertial이 없는 빈 좌표계용 링크다.
- `base_link`는 같은 위치에서 X축 기준 약 90도 회전되어 연결된다.
- `1.5708 rad`는 약 90도다.

이 회전 때문에 `base_link`의 CAD 좌표와 ROS에서 기대하는 로봇 좌표를 혼동하기
쉽다. 회전 관계를 식으로 쓰면 대략 다음과 같다.

```text
base_link의 +X → base_footprint의 +X
base_link의 +Y → base_footprint의 +Z
base_link의 +Z → base_footprint의 -Y
```

따라서 현재 `base_link` 좌표에서는 다음처럼 읽을 수 있다.

```text
+X: 한쪽 전후 방향
+Y: 위쪽 방향
+Z: 좌우 중 한쪽 방향
```

정확히 어느 쪽을 사용자가 '전방', '좌측'이라고 부를지는 mesh 형상과 Gazebo에서
축을 함께 표시해 확인해야 한다. 코드 이름상 front 쪽 joint의 X가 `-0.60209`, rear
쪽이 `0.00331`이므로 이 모델에서는 전방이 `base_link`의 -X 방향으로 정의되어
있다.

### 5.2 네 모서리 기준 위치

ring joint를 기준으로 한 네 모서리 위치는 다음과 같다.

| 위치 | `base_link` 기준 joint origin `(x, y, z)` m |
|---|---|
| left front | `(-0.60209, 0.019776, 0.026)` |
| left rear | `(0.00331, 0.019776, 0.026)` |
| right front | `(-0.60209, 0.019776, -0.426)` |
| right rear | `(0.00331, 0.019776, -0.426)` |

여기서 계산되는 기하 치수는 다음과 같다.

```text
front-rear 축간 거리 = 0.00331 - (-0.60209) = 0.60540 m
left-right ring 축간 거리 = 0.026 - (-0.426) = 0.45200 m
네 ring 축의 중심 X = (-0.60209 + 0.00331) / 2 = -0.29939 m
네 ring 축의 중심 Z = (0.026 - 0.426) / 2 = -0.20000 m
```

`base_link` inertial origin의 X와 Z도 각각 약 `-0.29939`, `-0.2`이므로 네 모서리
중심과 일치한다. 즉 CAD exporter가 `base_link` 원점을 차체 중심에 두지 않고 한쪽
기준점에 두었으며, 질량중심은 네 코너 가운데에 가깝게 기록한 구조로 해석할 수
있다.

주의: `controllers.yaml`의 `wheel_separation: 0.612`는 위 ring joint의 Z 간격
`0.452 m`와 동일하지 않다. wheel separation은 바퀴 접촉 또는 바퀴 중심 기준의
유효 좌우 간격일 수 있으며, 설정값의 근거는 별도로 측정해야 한다.

## 6. link 내부 요소 읽는 법

일반적인 링크 하나는 다음 세 종류 정보를 가진다.

```xml
<link name="...">
  <inertial>...</inertial>
  <visual>...</visual>
  <collision>...</collision>
</link>
```

### 6.1 `inertial`

```xml
<inertial>
  <origin xyz="..." rpy="..."/>
  <mass value="..."/>
  <inertia ixx="..." iyy="..." izz="..."
           ixy="..." iyz="..." ixz="..."/>
</inertial>
```

- `origin`: 링크 좌표계에서 본 질량중심과 관성 좌표계
- `mass`: 질량, 단위 kg
- `ixx` 등: 관성 텐서, 단위 kg·m²

Gazebo 물리 계산에는 inertial 정보가 중요하다. visual을 옮겼다고 inertial origin이
자동으로 바뀌지는 않는다.

현재 기록된 질량을 단순 합산하면 약 `65.32 kg`이다.

| 부품군 | 개별 질량 | 수량 | 소계 |
|---|---:|---:|---:|
| base | 14.5896 kg | 1 | 14.5896 kg |
| cover | 3.0376 kg | 4 | 12.1506 kg |
| ring | 2.6707 kg | 4 | 10.6827 kg |
| carrier | 1.7779 kg | 4 | 7.1117 kg |
| wheel | 5.1956 kg | 4 | 20.7823 kg |

이 값은 URDF에 입력된 질량의 합이며 실제 제작물의 검증된 총질량이라는 뜻은 아니다.

### 6.2 `visual`

`visual`은 RViz와 Gazebo에 보이는 모양이다.

```xml
<visual>
  <origin xyz="..." rpy="0 0 0"/>
  <geometry>
    <mesh filename="file://$(find URDF_description)/meshes/...stl"
          scale="0.001 0.001 0.001"/>
  </geometry>
  <material name="silver"/>
</visual>
```

모든 STL에 `0.001` scale이 적용되어 있다. 이는 CAD에서 mm 단위로 export한 mesh를
URDF의 m 단위로 변환하는 전형적인 설정이다.

### 6.3 `collision`

`collision`은 물리 엔진이 충돌 판정에 사용하는 형상이다. 현재 모델은 대부분
visual과 같은 상세 STL을 collision에도 사용한다.

확인된 영향:

- 외형과 충돌 형상이 거의 일치한다.
- 상세 삼각형 mesh끼리 접촉하므로 단순 box/cylinder보다 계산 비용이 크다.
- 트랙을 추가할 때까지 모든 기존 상세 STL collision을 유지하면 접촉 불안정이나
  계산량 증가가 발생할 수 있다.

트랙 physics link에는 상세 체인 STL보다 단순 collision을 우선하는 것이 프로젝트
지침과 현재 시뮬레이션 목적에 맞다.

## 7. visual origin과 joint origin을 구분해야 하는 이유

이 파일에서 가장 혼동하기 쉬운 부분이다.

예를 들어 `ring_left_front_v1_1`의 visual origin은 다음과 같다.

```xml
<visual>
  <origin xyz="0.60209 -0.019776 -0.026" .../>
</visual>
```

하지만 이 링크를 연결하는 joint origin은 다음과 같다.

```xml
<joint name="left_front_ring" type="continuous">
  <origin xyz="-0.60209 0.019776 0.026" .../>
```

두 값이 반대처럼 보이는 이유는 서로 기준 좌표계가 다르기 때문이다.

- joint origin: parent인 `base_link`에서 child link 좌표계까지의 변환
- visual origin: child link 좌표계에서 STL mesh 좌표계까지의 변환

현재 CAD export 결과는 여러 mesh가 CAD assembly의 공통 좌표를 유지한 채 저장된
형태에 가깝다. 그래서 child link를 joint 위치로 옮긴 뒤 visual에 큰 반대 offset을
적용해 mesh를 원래 assembly 위치에 되돌려 놓는다.

joint 회전이 0일 때의 단순한 위치 합을 보면:

```text
left front ring의 base 기준 mesh 위치
= joint origin + visual origin
= (-0.60209, 0.019776, 0.026)
  + (0.60209, -0.019776, -0.026)
= (0, 0, 0)
```

따라서 visual origin만 보고 해당 부품이 차체 기준 어디에 있는지 판단하면 안 된다.
`base → joint → child visual`의 변환을 순서대로 합성해야 한다.

## 8. joint 종류와 의미

### 8.1 `fixed`

fixed joint는 두 링크의 상대 자세가 변하지 않는다.

- `base_footprint_joint`: 좌표계 변환용
- `Rigid 1`~`Rigid 4`: 네 cover를 `base_link`에 고정

`Rigid 1` 같은 이름은 동작에는 문제가 없지만, 공백과 번호만으로는 유지보수가
어렵다. 향후 수정 시 `left_front_cover_fixed_joint` 같은 의미 있는 이름으로
정리할 수 있다. 다만 controller나 외부 코드가 이 이름을 참조하지 않는지 먼저
검색해야 한다.

### 8.2 `continuous`

continuous joint는 회전 범위의 상한과 하한이 없는 회전 관절이다.

현재 다음 12개가 continuous다.

- ring joint 4개
- carrier joint 4개
- wheel joint 4개

모든 가동 관절에는 다음 dynamics가 들어 있다.

```xml
<dynamics damping="2.0" friction="1.0"/>
```

- `damping`: 속도에 비례하는 저항
- `friction`: 정적 또는 Coulomb 계열 관절 마찰에 사용되는 값

정확한 적용 방식은 Gazebo physics engine에 따라 달라질 수 있다. 현재 값은 모델의
동작 안정성에 직접 영향을 주므로 트랙 실험 중 임의로 제거하기보다 별도 튜닝해야
한다.

## 9. 네 모서리 관절 상세

### 9.1 ring joint

ring은 `base_link`에 직접 연결된다.

| joint | child link | axis |
|---|---|---|
| `left_front_ring` | `ring_left_front_v1_1` | `(0, 0, +1)` |
| `left_rear_ring` | `ring_left_rear_v1_1` | `(0, 0, +1)` |
| `right_front_ring` | `ring_right_front_v1_1` | `(0, 0, -1)` |
| `right_rear_ring` | `ring_right_rear_v1_1` | `(0, 0, -1)` |

좌우 axis 부호가 반대다. 동일한 물리적 전진 회전을 만들려면 제어 명령의 부호도
좌우에서 반대여야 한다. 현재 `drive_controller.py`의 `RING_SIGN`이 이 차이를
보정한다.

### 9.2 carrier joint

carrier는 ring의 child다.

| joint | parent | origin | axis |
|---|---|---|---|
| `left_front_carrier` | left front ring | `(0, 0, +0.07)` | `(0, 0, +1)` |
| `left_rear_carrier` | left rear ring | `(0, 0, +0.07)` | `(0, 0, +1)` |
| `right_front_carrier` | right front ring | `(0, 0, -0.07)` | `(0, 0, -1)` |
| `right_rear_carrier` | right rear ring | `(0, 0, -0.07)` | `(0, 0, -1)` |

front carrier 두 joint 이름은 과거 exporter의 좌우 오기를 수정한 흔적이 주석으로
남아 있다. 현재 parent-child 연결은 이름과 일치한다.

### 9.3 wheel joint

wheel은 carrier의 child다.

| joint | parent | origin | axis |
|---|---|---|---|
| `left_front_wheel` | left front carrier | `(0, -0.2, +0.01)` | `(0, 0, +1)` |
| `left_rear_wheel` | left rear carrier | `(0, -0.2, +0.01)` | `(0, 0, +1)` |
| `right_front_wheel` | right front carrier | `(0, -0.2, -0.01)` | `(0, 0, -1)` |
| `right_rear_wheel` | right rear carrier | `(0, -0.2, -0.01)` | `(0, 0, -1)` |

`-0.2`는 carrier 축에서 wheel hub 쪽으로 떨어진 거리다. 이 벡터가 carrier와 함께
회전하므로 carrier 각도가 변하면 wheel 중심이 ring 주위를 원호로 이동한다. 이것이
다리를 펴고 접는 동작의 기구학적 기반이다.

좌측 front/rear wheel은 과거 joint 축이 wheel hub에서 벗어나는 exporter 문제를
수정한 기록이 있다. 수정은 joint origin과 link 내부 mesh origin을 함께 조정해,
보이는 mesh 위치는 유지하면서 회전축만 hub에 맞춘 방식이다.

## 10. 한 모서리의 좌표 계산 예시

관절 각도가 모두 0이라고 가정하고 left front wheel 중심 계열을 따라가면 다음과
같다.

```text
base_link → left_front_ring
  (-0.60209, +0.019776, +0.026)

ring → left_front_carrier
  (0, 0, +0.07)

carrier → left_front_wheel
  (0, -0.2, +0.01)
```

회전이 모두 0일 때 단순 합산한 wheel link 좌표계 위치는:

```text
(-0.60209, -0.180224, +0.106) m
```

wheel visual origin은 이 값의 반대인
`(0.60209, 0.180224, -0.106)`에 가깝다. 따라서 최종 wheel mesh가 CAD assembly의
공통 원점 근처에 놓인다.

carrier가 회전하면 마지막 `(0, -0.2, ±0.01)` 벡터가 함께 회전하므로 단순 합산이
아니라 회전 행렬을 적용해야 한다. TF와 `robot_state_publisher`가 이 계산을 대신한다.

## 11. 제어 시스템과의 연결

`URDF.xacro`는 기구학과 물리 형상을 정의하지만, 어떤 controller가 joint를
사용할지는 포함된 `URDF.ros2control`과 `controllers.yaml`이 정한다.

현재 대응 관계는 다음과 같다.

| 부품군 | joint 수 | command interface | 주요 controller |
|---|---:|---|---|
| wheel | 4 | velocity | `diff_drive_controller` |
| carrier | 4 | position, velocity | `leg_position_controller`, `leg_velocity_controller` |
| ring | 4 | position, velocity | `track_position_controller`, `track_velocity_controller` |

중요한 해석:

- `track_velocity_controller`라는 이름의 대상은 실제 체인 표면이 아니라 ring joint다.
- 현재 URDF에는 무한궤도 체인 또는 트랙 접촉면 link가 없다.
- ring을 회전시켜도 ring mesh가 지면과 적절히 접촉하지 않으면 트랙 추진력이 생기지
  않는다.
- Gazebo `TrackController` 적용 시 좌우 track physics link를 별도로 추가해야 한다.
- ring 명령은 기구 또는 시각 동기화, TrackController는 지면 추진 역할로 분리할 수
  있다.

## 12. 트랙 physics link를 추가할 위치

기구 트리 관점에서 권장되는 추가 구조는 다음과 같다.

```text
base_link
├── 기존 네 ring-carrier-wheel 체인
├── left_track_physics_fixed_joint [fixed]
│   └── left_track_physics_link
└── right_track_physics_fixed_joint [fixed]
    └── right_track_physics_link
```

새 link와 fixed joint 정의는 `URDF.xacro`의 마지막 `</robot>` 앞에 둘 수 있다.
Gazebo TrackController 플러그인은 `URDF.gazebo`에 두는 편이 현재 파일 분리 원칙과
맞다. fixed track link는 `URDF.ros2control`에 넣을 필요가 없다. 제어 가능한 URDF
joint가 아니라 Gazebo contact surface velocity로 추진하기 때문이다.

초기 위치 산정에 사용할 수 있는 확인값은 다음과 같다.

```text
전후 ring 축간 거리: 0.6054 m
ring 네 개의 중심: base_link 기준 약 (-0.29939, 0.019776, -0.2)
ring 좌우 축간 거리: 0.452 m
wheel hub의 carrier 기준 반경: 주로 0.2 m
```

다만 트랙 collision의 정확한 길이, 폭, 높이와 위치는 STL 형상의 bounding box와
접힌 carrier 자세에서의 wheel 위치를 측정한 뒤 결정해야 한다. 위 값만으로 최종
collision을 확정하면 안 된다.

## 13. 현재 모델에서 주의할 점

### 13.1 상세 STL collision

base, cover, ring, carrier, wheel 모두 상세 STL을 collision에 사용한다. 트랙
collision까지 추가하면 기존 wheel/ring collision과 겹칠 수 있으므로 self-collision,
접촉 진동 및 계산 비용을 확인해야 한다.

### 13.2 좌우 axis 부호

왼쪽은 `+Z`, 오른쪽은 `-Z` 회전축이다. 같은 숫자의 joint velocity를 네 관절에
넣으면 좌우의 물리적 회전 방향은 서로 반대가 된다. 컨트롤러 코드의 부호 보정을
유지해야 한다.

### 13.3 `base_link` 원점이 기하 중심이 아님

네 코너의 중심은 `(-0.29939, ..., -0.2)` 부근이다. 새 트랙의 origin을 단순히
`0 0 ±값`으로 놓으면 앞뒤와 좌우 모두 치우칠 가능성이 높다.

### 13.4 mesh origin이 직관적인 로컬 좌표가 아님

CAD assembly 좌표를 보존한 exporter 결과라서 visual/collision origin에 큰 offset이
있다. 기존 link의 origin을 수정할 때 joint만 또는 visual만 단독으로 바꾸면 mesh가
이동하거나 회전축이 다시 어긋날 수 있다.

### 13.5 실제 기어 constraint는 없음

ring, carrier, wheel이 직렬 joint로 표현되어 있지만 유성기어의 물리적인 기어비나
폐루프 constraint는 없다. 현재는 controller가 carrier velocity를 ring velocity의
반대로 명령하는 방식으로 자세를 보정한다.

### 13.6 fixed track collision은 항상 존재함

트랙 physics link를 `base_link`에 fixed로 추가하면 wheel mode에서도 collision이
사라지지 않는다. 최종 모드 전환 모델에는 트랙 자세에 따른 실제 접촉 구조,
collision mask 전환 또는 모드별 모델 생성 전략이 필요하다.

## 14. 수정 전후 확인 방법

### 14.1 Xacro 변환

```bash
xacro src/URDF_description/urdf/URDF.xacro > /tmp/mobility.urdf
```

이 명령이 성공하면 include를 포함한 Xacro 문법이 처리된 것이다.

### 14.2 URDF 트리 검사

```bash
check_urdf /tmp/mobility.urdf
```

확인할 내용:

- root link가 하나인지
- 모든 child link에 parent joint가 하나인지
- 존재하지 않는 link를 joint가 참조하지 않는지
- joint 축과 limit 정의가 유효한지

### 14.3 TF와 시각 검사

```bash
ros2 launch URDF_description display.launch.py
```

RViz에서 다음을 확인한다.

- Fixed Frame과 `base_footprint`, `base_link` 방향
- front/rear 및 left/right 명칭과 실제 형상 방향
- ring을 돌렸을 때 회전축이 중심에 있는지
- carrier를 돌렸을 때 wheel hub가 원호를 그리는지
- wheel이 자신의 중심을 기준으로 회전하는지

### 14.4 Gazebo 물리 검사

```bash
ros2 launch URDF_description gazebo.launch.py
```

RViz에서 정상이어도 Gazebo collision이나 inertial이 잘못되면 로봇이 튀거나
가라앉을 수 있다. visual 검사와 물리 검사는 별개로 수행해야 한다.

## 15. 요약

현재 `URDF.xacro`는 다음 구조로 이해하면 된다.

```text
빈 루트 좌표계 base_footprint
    ↓ 90도 fixed 회전
차체 base_link
    ↓ 네 모서리에서 반복
ring → carrier → wheel
```

핵심 사실은 다음과 같다.

- `URDF.xacro`가 최상위 모델 진입점이다.
- 실제 모델은 include된 재질, Gazebo, ros2_control 설정까지 합쳐진 결과다.
- 네 모서리는 각각 3개의 continuous joint를 가진 직렬 체인이다.
- 왼쪽과 오른쪽 관절의 축 부호가 반대다.
- `base_link` 원점은 로봇의 기하 중심이 아니다.
- visual origin과 joint origin은 기준 좌표계가 다르다.
- 현재 `track_velocity_controller`는 chain belt가 아니라 ring joint를 제어한다.
- 실제 TrackController 적용에는 별도의 좌우 track physics link가 필요하다.

