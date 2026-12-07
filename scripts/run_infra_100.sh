#!/usr/bin/env bash
# Generate 100 images/class (300 total) into road_infra_text2image_n100/.
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
exec bash "$ROOT/scripts/run_infra.sh" --count 100 "$@"
