#!/usr/bin/env bash
set -euo pipefail

if [[ "${1:-}" == "shell" ]]; then
  exec bash
fi

echo "[1/4] Gazebo Sim 설치 버전"
gz sim --versions

world_file="$(find /usr/share -type f -name tracked_vehicle_simple.sdf -print -quit)"
if [[ -z "${world_file}" ]]; then
  echo "ERROR: Harmonic 패키지에서 tracked_vehicle_simple.sdf를 찾지 못했습니다." >&2
  exit 2
fi

echo "[2/4] 공식 트랙 예제: ${world_file}"
gz sim --force-version 8 -r -s "${world_file}" > /tmp/gz-track-smoke.log 2>&1 &
server_pid=$!
cleanup() {
  kill "${server_pid}" 2>/dev/null || true
  wait "${server_pid}" 2>/dev/null || true
}
trap cleanup EXIT

for _ in $(seq 1 30); do
  if gz topic -l 2>/dev/null | grep -q '/cmd_vel'; then
    break
  fi
  sleep 1
done

cmd_topic="$(gz topic -l | grep '/cmd_vel$' | head -n 1 || true)"
if [[ -z "${cmd_topic}" ]]; then
  echo "ERROR: cmd_vel 토픽이 생성되지 않았습니다." >&2
  tail -n 80 /tmp/gz-track-smoke.log >&2
  exit 3
fi

echo "[3/4] 명령 토픽 확인: ${cmd_topic}"

model_x() {
  gz model -m simple_tracked -p \
    | awk '/Pose \[ XYZ/{getline; gsub(/[\[\]]/, ""); print $1; exit}'
}

before_x="$(model_x)"
if [[ -z "${before_x}" ]]; then
  echo "ERROR: 명령 전 모델 pose를 읽지 못했습니다." >&2
  exit 4
fi

gz topic \
  -t "${cmd_topic}" \
  -m gz.msgs.Twist \
  -p 'linear: {x: 0.3}'
sleep 5

after_x="$(model_x)"
if [[ -z "${after_x}" ]]; then
  echo "ERROR: 명령 후 모델 pose를 읽지 못했습니다." >&2
  exit 5
fi

delta_x="$(awk -v before="${before_x}" -v after="${after_x}" 'BEGIN {print after - before}')"
echo "[4/4] 실제 추진 판정: x ${before_x} -> ${after_x} m (delta=${delta_x} m)"

if ! awk -v delta="${delta_x}" 'BEGIN {exit !(delta > 0.5)}'; then
  echo "ERROR: 5초 동안 전진 변위가 0.5 m 이하입니다." >&2
  tail -n 80 /tmp/gz-track-smoke.log >&2
  exit 6
fi

echo "PASS: Harmonic 공식 TrackController가 물리적 전진 추진력을 생성했습니다."
