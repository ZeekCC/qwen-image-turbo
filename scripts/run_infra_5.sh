#!/usr/bin/env bash
# Generate 5 images/class (15 total) into road_infra_text2image_n5/.
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
exec bash "$ROOT/scripts/run_infra.sh" --count 5 "$@"
