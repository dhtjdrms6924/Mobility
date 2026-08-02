#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
generated_urdf="$(mktemp /tmp/mobility-harmonic-gui-XXXXXX.urdf)"
trap 'rm -f "${generated_urdf}"' EXIT

render_device=/dev/dri/renderD128
card_device="$(find /dev/dri -maxdepth 1 -type c -name 'card*' -print -quit)"
if [[ ! -c "${render_device}" || -z "${card_device}" ]]; then
  echo "ERROR: Intel GPU DRM 장치(/dev/dri)를 찾지 못했습니다." >&2
  exit 2
fi
render_gid="$(stat -c '%g' "${render_device}")"
video_gid="$(stat -c '%g' "${card_device}")"

set +u
source /opt/ros/humble/setup.bash
source "${repo_root}/install/setup.bash"
set -u
xacro "${repo_root}/src/URDF_description/urdf/URDF.xacro" \
  gazebo_version:=harmonic > "${generated_urdf}"

docker run --rm \
  --name mobility-gz-harmonic-gui \
  --network host \
  --device /dev/dri:/dev/dri \
  --group-add "${video_gid}" \
  --group-add "${render_gid}" \
  --env DISPLAY="${DISPLAY}" \
  --env QT_X11_NO_MITSHM=1 \
  --env XDG_RUNTIME_DIR=/tmp/runtime-root \
  --volume /tmp/.X11-unix:/tmp/.X11-unix:rw \
  --volume "${repo_root}:${repo_root}:ro" \
  --volume "${generated_urdf}:/work/mobility-harmonic.urdf:ro" \
  --entrypoint /usr/local/bin/mobility-harmonic-gui \
  mobility-gz-harmonic:smoke
