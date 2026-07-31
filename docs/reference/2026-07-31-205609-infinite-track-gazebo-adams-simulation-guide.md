# 무한궤도 모빌리티 Gazebo 및 Adams 시뮬레이션 구현 가이드

> 생성 시각: 2026-07-31-205609

## 문제 요약

- 현재 프로젝트는 무한궤도 모드를 Gazebo에서 실제로 구현하는 방법에 대한 설계적 고민이 있음
- 기존 구조는 ring joint 회전은 가능하지만, 실제 트랙 접촉과 추진력이 부족함
- Gazebo와 Adams를 각각 어떤 역할로 사용할지 결정해야 함

## 재현 조건

- 무한궤도 모빌리티 모델이 존재함
- 바퀴 모드와 ring/track 주행 모드 전환이 이미 구현되어 있음
- 실제 트랙 link 또는 접촉 표면이 없는 상태에서 시뮬레이션을 수행하려 함

## 환경 정보

- 프로젝트: Mobility
- 시뮬레이션 환경: Gazebo
- 추가 분석 도구: Adams
- 소스 기준: 프로젝트 문서 및 토론 결과 정리본
- 참조 문서: 외부 웹 기반 논의 내용, 프로젝트 메모

## 증상

- 기존 Gazebo 모델에서는 무한궤도 모드에서 ring을 회전시키는 것은 가능하지만 실제 지면과 접촉하는 트랙이 없어 주행력이 제대로 구현되지 않음
- 실제 무한궤도 체인 동작을 표현하려면 link와 contact 구조를 어떻게 구성해야 하는지 불명확함
- 주행 모드/기구 구조와 시뮬레이션 목적이 명확히 분리되어 있지 않음

## 원인 분석

- Gazebo에서 실제 체인 링크를 하나씩 revolute joint로 연결하는 방식은 계산량이 커지고 불안정함
- 현재 프로젝트의 모델 구조는 이미 유성기어와 wheel/carrier/ring 조합이 복잡하게 얽혀 있음
- 트랙 주행은 단순히 ring 회전으로 해결되지 않고, ground contact 및 track surface velocity를 고려해야 함
- 따라서 물리 기반 추진력 생성과 시각적 표현을 분리해서 설계하는 것이 더 현실적임

## 수정 내용

- Gazebo에서는 실제 체인 링크를 완전히 연결하기보다, 각 측면에 단일 트랙 물리 링크를 두는 구조를 권장함
- 좌우 트랙 link는 각자 simple collision geometry를 가지도록 구성
- Gazebo의 TrackController/TrackedVehicle를 사용해 `/cmd_vel` 기반의 트랙 구동을 구현하는 방안을 제시함
- ring은 시각적 동기화용으로만 회전시키고, 실제 구동력은 track surface velocity로 발생시키는 구조를 제안함
- Adams는 체인 장력, 스프로킷 접촉, 하중 분석용으로 별도 사용하도록 역할을 분리함

## 검증 결과

- 문서 자체는 구조적 검토 결과를 정리한 메모로서, 프로젝트 코드 변경이나 실제 시뮬레이션 검증을 수행한 상태는 아님
- 그러나 도출된 결론은 다음 기준에 부합함
  - Gazebo는 제어/주행 검증용에 적합
  - Adams는 동역학/장력/하중 분석용에 적합
  - 복잡한 체인 링크 전체 구현은 실시간 시뮬레이션에 비효율적
- 따라서 현재 구조에 가장 적절한 실용적 솔루션으로 정리됨

## 참고 자료

- 프로젝트 개요: `README.md`
- 실행/빌드 가이드: `README_RUN.md`
- 상세 설계 가이드: `docs/reference/2026-07-31-205609-infinite-track-gazebo-adams-detailed-guide.md`
- 관련 주제: 무한궤도, Gazebo, TrackController, TrackedVehicle, Adams

## 후속 조치

- 실제 Gazebo XML/URDF 설계 시 좌우 track physics link 구조로 구현 검토
- collision geometry를 box/cylinder/convex mesh로 단순화
- ROS 2 `/cmd_vel` → track velocity 매핑 로직 설계
- mode 전환 시 wheel collision과 track collision을 적절히 전환하는 로직 추가
- Adams 모델링이 필요한 경우 track tension, sprocket force, carrier load 분석 수행

## 핵심 결론

Gazebo에서는 무한궤도 체인을 실제로 링크로 쭉 연결하는 방식보다, 단일 트랙 물리 링크와 `TrackController`/`TrackedVehicle` 기반의 근사 방식이 더 현실적이다. 실제 체인 동역학은 Adams에서 분석하는 분담 방식이 가장 적합하다.
