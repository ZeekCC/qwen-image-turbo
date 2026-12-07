#!/usr/bin/env bash
# Generate 50 images/class (150 total) into road_infra_text2image_n50/.
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
exec bash "$ROOT/scripts/run_infra.sh" --count 50 "$@"
