#!/usr/bin/env bash
set -euo pipefail

urdf_file="${1:-/work/mobility-harmonic.urdf}"
mkdir -p "${XDG_RUNTIME_DIR:-/tmp/runtime-root}"
chmod 700 "${XDG_RUNTIME_DIR:-/tmp/runtime-root}"
gz sdf -p "${urdf_file}" > /tmp/mobility-harmonic.sdf

gz sim --force-version 8 -r empty.sdf &
gazebo_pid=$!
trap 'kill "${gazebo_pid}" 2>/dev/null || true' EXIT

for _ in $(seq 1 60); do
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

echo "Mobility가 생성됐습니다. 다른 터미널에서 run-keyboard-teleop.sh를 실행하세요."
wait "${gazebo_pid}"
