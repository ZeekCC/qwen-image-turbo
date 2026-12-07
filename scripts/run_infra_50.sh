#!/usr/bin/env bash
# Generate 50 images for each of all three road-inspection tasks.
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
exec bash "$ROOT/scripts/run_infra.sh" --count 50 "$@"
