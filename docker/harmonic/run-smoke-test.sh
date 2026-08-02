#!/usr/bin/env bash
set -euo pipefail

exec docker run --rm \
  --name mobility-gz-harmonic-smoke \
  mobility-gz-harmonic:smoke
