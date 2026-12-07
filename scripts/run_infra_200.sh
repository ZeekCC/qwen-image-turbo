#!/usr/bin/env bash
# Generate 200 images/class (600 total) into road_infra_text2image_n200/.
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
exec bash "$ROOT/scripts/run_infra.sh" --count 200 "$@"
