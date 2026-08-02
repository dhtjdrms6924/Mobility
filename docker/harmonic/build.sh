#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
exec docker build \
  --tag mobility-gz-harmonic:smoke \
  --file "${repo_root}/docker/harmonic/Dockerfile" \
  "${repo_root}"
