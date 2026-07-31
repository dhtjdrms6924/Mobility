# Mobility Agent Guide

이 파일은 Mobility 저장소에서 작업하는 AI 에이전트의 공통 지침이다.
프로젝트 설명과 실행 방법은 각각 `README.md`, `README_RUN.md`를 우선 참고한다.

## 작업 원칙

- 요청의 목적과 범위를 먼저 확인하고 관련 코드와 문서를 읽는다.
- 기존 코드, 설정, 로그를 근거로 원인을 조사한다. 확인되지 않은 가정을 사실처럼 기록하지 않는다.
- 버그 수정은 재현 또는 관찰 가능한 증거를 확보한 뒤 최소 범위로 수행한다.
- 새 기능은 "root cause"를 요구하지 않는다. 대신 요구사항, 기존 구조, 영향 범위를 확인한다.
- 사용자의 기존 변경과 무관한 파일은 수정하지 않는다.
- 수정 후에는 변경 위험에 비례해 빌드, 테스트, 정적 검사 또는 실행 검증을 수행한다.
- 실행할 수 없는 검증은 성공한 것처럼 기록하지 말고 이유와 남은 확인 사항을 명시한다.

## 프로젝트 기준

- 개발 기준 환경은 Ubuntu 22.04, ROS 2 Humble, Gazebo Fortress다.
- ROS 패키지명은 현재 코드에 정의된 `URDF_description`을 사용한다.
- 기본 통합 조작 노드는 `drive_controller`다.
- 같은 controller 또는 command topic을 다루는 조작 노드를 동시에 실행하지 않는다.
- URDF/Xacro, controller 설정, launch 순서 변경 시 `README.md`와 `README_RUN.md`의 설명도 확인한다.
- 상세 STL을 collision에 추가할 때는 시뮬레이션 비용을 검토하고 단순 collision 형상을 우선 고려한다.

## 기본 워크플로우

1. 요청을 한 문장으로 정리하고 관련 파일을 찾는다.
2. 현재 동작과 기대 동작을 구분한다.
3. 버그라면 재현 조건, 로그, 원인 가설을 조사한다.
4. 가장 작은 유효 변경을 구현한다.
5. 관련 빌드나 테스트를 수행하고 결과를 확인한다.
6. 장기적으로 재사용할 가치가 있는 사실만 `docs/`에 기록한다.

## 검증 명령

변경 범위에 맞는 명령만 선택해서 실행한다.

```bash
colcon build --symlink-install
source install/setup.bash
xacro src/URDF_description/urdf/URDF.xacro > /tmp/mobility.urdf
check_urdf /tmp/mobility.urdf
colcon test --packages-select URDF_description
colcon test-result --verbose
```

빌드 결과물이 작업 트리에 나타나더라도 `build/`, `install/`, `log/`는 문서나 소스 변경에 포함하지 않는다.

## 문서화 기준

모든 작업마다 문서를 강제로 만들지 않는다. 다음과 같이 재사용 가치가 있을 때만 기록한다.

- 재현하기 어려운 장애와 해결 방법: `docs/troubleshooting/`
- 의미 있는 빌드, 실행, 실험 결과: `docs/runs/`
- 구조나 기술 선택의 근거: `docs/decisions/`
- 반복해서 참고할 공통 지식: `docs/reference/`
- 임시 아이디어나 조사 메모: `docs/notes/`

새 트러블슈팅 문서는 `docs/templates/troubleshooting-template.md`를 사용한다.
권장 파일명은 `YYYY-MM-DD-HHMMSS-short-topic.md`다.

문서에는 확인한 사실과 제안 사항을 구분하고, 실제로 수행한 검증 명령과 결과만 기록한다.

