#!/usr/bin/env bash
# Generate 500 images/class (1,500 total) into road_infra_text2image_n500/.
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
exec bash "$ROOT/scripts/run_infra.sh" --count 500 "$@"
