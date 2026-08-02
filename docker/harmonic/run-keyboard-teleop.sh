#!/usr/bin/env bash
set -euo pipefail

exec docker exec -it mobility-gz-harmonic-gui \
  python3 /usr/local/bin/mobility-harmonic-keyboard-teleop
