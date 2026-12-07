#!/usr/bin/env bash
# Generate 300 images/class (900 total) into road_infra_text2image_n300/.
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
exec bash "$ROOT/scripts/run_infra.sh" --count 300 "$@"
