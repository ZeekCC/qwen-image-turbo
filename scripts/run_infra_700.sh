#!/usr/bin/env bash
# Generate 700 images/class (2,100 total) into road_infra_text2image_n700/.
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
exec bash "$ROOT/scripts/run_infra.sh" --count 700 "$@"
