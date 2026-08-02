#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
requested_case="${1:-all}"
generated_urdf="$(mktemp /tmp/mobility-harmonic-XXXXXX.urdf)"
cleanup() {
  rm -f "${generated_urdf}"
}
trap cleanup EXIT

set +u
source /opt/ros/humble/setup.bash
if [[ -f "${repo_root}/install/setup.bash" ]]; then
  source "${repo_root}/install/setup.bash"
fi
set -u

xacro "${repo_root}/src/URDF_description/urdf/URDF.xacro" \
  gazebo_version:=harmonic \
  > "${generated_urdf}"

for case_spec in \
  "forward 0.3 0.0" \
  "backward -0.3 0.0" \
  "left_turn 0.0 0.6" \
  "right_turn 0.0 -0.6"
do
  read -r case_label linear_x angular_z <<< "${case_spec}"
  if [[ "${requested_case}" != "all" && "${requested_case}" != "${case_label}" ]]; then
    continue
  fi
  echo "========== ${case_label} =========="
  docker run --rm \
    --name "mobility-gz-harmonic-${case_label}" \
    --entrypoint /usr/local/bin/mobility-harmonic-model-test \
    --volume "${repo_root}:${repo_root}:ro" \
    --volume "${generated_urdf}:/work/mobility-harmonic.urdf:ro" \
    mobility-gz-harmonic:smoke \
    /work/mobility-harmonic.urdf "${case_label}" "${linear_x}" "${angular_z}"
done
