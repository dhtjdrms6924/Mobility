#!/usr/bin/env bash
set -euo pipefail

urdf_file="${1:-/work/mobility-harmonic.urdf}"
case_label="${2:-forward}"
linear_x="${3:-0.3}"
angular_z="${4:-0.0}"
if [[ ! -f "${urdf_file}" ]]; then
  echo "ERROR: Harmonic용 URDF가 없습니다: ${urdf_file}" >&2
  exit 2
fi

gz sdf -p "${urdf_file}" > /tmp/mobility-harmonic.sdf

gz sim --force-version 8 -r -s empty.sdf > /tmp/gz-mobility-test.log 2>&1 &
server_pid=$!
cleanup() {
  kill "${server_pid}" 2>/dev/null || true
  for _ in $(seq 1 30); do
    if ! kill -0 "${server_pid}" 2>/dev/null; then
      wait "${server_pid}" 2>/dev/null || true
      return
    fi
    sleep 0.1
  done
  kill -KILL "${server_pid}" 2>/dev/null || true
  wait "${server_pid}" 2>/dev/null || true
}
trap cleanup EXIT

for _ in $(seq 1 30); do
  if gz service -l 2>/dev/null | grep -q '/world/empty/create'; then
    break
  fi
  sleep 1
done

gz service \
  -s /world/empty/create \
  --reqtype gz.msgs.EntityFactory \
  --reptype gz.msgs.Boolean \
  --timeout 5000 \
  --req 'sdf_filename: "/tmp/mobility-harmonic.sdf", name: "URDF", pose: {position: {z: 0.32}}'

cmd_topic=/model/URDF/cmd_vel
for _ in $(seq 1 30); do
  if gz topic -l 2>/dev/null | grep -qx "${cmd_topic}"; then
    break
  fi
  sleep 1
done

if ! gz topic -l | grep -qx "${cmd_topic}"; then
  echo "ERROR: Mobility 트랙 명령 토픽이 생성되지 않았습니다." >&2
  tail -n 120 /tmp/gz-mobility-test.log >&2
  exit 3
fi

echo "트랙 접힘 자세와 지면 접촉이 안정될 때까지 대기합니다."
sleep 6
python3 /usr/local/bin/mobility-harmonic-command-sequence \
  "${case_label}" "${linear_x}" "${angular_z}"
